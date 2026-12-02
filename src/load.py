"""Salva resultados locais e, opcionalmente, carrega no BigQuery."""

import json
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

from src.exceptions import DataLoadError


class Loader:
    """Persiste os resultados do ETL localmente e no BigQuery."""

    def __init__(
        self,
        settings,
        client=None,
    ):
        self.storage = settings["storage"]
        self.result = settings["result"]
        self.client = client

        self.table_id = (
            f"{self.storage['project_id']}."
            f"{self.storage['dataset_id']}."
            f"{self.storage['table_id']}"
        )

    @staticmethod
    def _validate_dataframe(
        dataframe,
    ):
        """Valida se o DataFrame representa uma única execução."""

        if dataframe.empty:
            raise DataLoadError(
                "Não existem registros para salvar"
            )

        required_columns = {
            "JOB_RUN_ID",
            "JOB_RUN",
            "dt_carga",
            "source_origin",
            "is_synthetic",
        }

        missing_columns = (
            required_columns
            - set(dataframe.columns)
        )

        if missing_columns:
            raise DataLoadError(
                "Campos obrigatórios ausentes: "
                f"{sorted(missing_columns)}"
            )

        run_ids = (
            dataframe["JOB_RUN_ID"]
            .dropna()
            .astype(str)
            .unique()
        )

        job_runs = (
            dataframe["JOB_RUN"]
            .dropna()
            .unique()
        )

        load_dates = (
            dataframe["dt_carga"]
            .dropna()
            .unique()
        )

        if (
            len(run_ids) != 1
            or len(job_runs) != 1
            or len(load_dates) != 1
        ):
            raise DataLoadError(
                "O DataFrame deve representar "
                "uma única execução"
            )

    def save_csv(
        self,
        dataframe,
    ):
        """Cria latest, snapshot, histórico e manifesto."""

        self._validate_dataframe(
            dataframe
        )

        run_id = str(
            dataframe[
                "JOB_RUN_ID"
            ].iloc[0]
        )

        job_run = dataframe[
            "JOB_RUN"
        ].iloc[0]

        load_date = dataframe[
            "dt_carga"
        ].iloc[0]

        timestamp = job_run.strftime(
            "%Y%m%dT%H%M%SZ"
        )

        short_run_id = (
            run_id
            .replace("-", "")[:12]
        )

        result_dir = Path(
            self.result["directory"]
        )

        latest_dir = (
            result_dir / "latest"
        )

        snapshots_dir = (
            result_dir / "snapshots"
        )

        history_dir = (
            result_dir / "history"
        )

        runs_dir = (
            result_dir / "runs"
        )

        for directory in (
            latest_dir,
            snapshots_dir,
            history_dir,
            runs_dir,
        ):
            directory.mkdir(
                parents=True,
                exist_ok=True,
            )

        file_name = self.result[
            "file_name"
        ]

        latest_path = (
            latest_dir / file_name
        )

        history_path = (
            history_dir / file_name
        )

        snapshot_path = (
            snapshots_dir
            / (
                "tb_publicaciones_"
                "mercado_libre_"
                f"{timestamp}_"
                f"{short_run_id}.csv"
            )
        )

        manifest_path = (
            runs_dir
            / f"{run_id}.json"
        )

        try:
            # Execução mais recente.
            dataframe.to_csv(
                latest_path,
                index=False,
                encoding="utf-8-sig",
            )

            # Snapshot imutável.
            dataframe.to_csv(
                snapshot_path,
                index=False,
                encoding="utf-8-sig",
            )

            # Histórico consolidado.
            snapshot_files = sorted(
                snapshots_dir.glob(
                    "*.csv"
                )
            )

            history_frames = [
                pd.read_csv(
                    file_path,
                    encoding="utf-8-sig",
                )
                for file_path in snapshot_files
            ]

            history_dataframe = (
                pd.concat(
                    history_frames,
                    ignore_index=True,
                )
            )

            history_dataframe.to_csv(
                history_path,
                index=False,
                encoding="utf-8-sig",
            )

            # Metadados da execução.
            manifest = {
                "job_run_id": run_id,
                "job_run": str(job_run),
                "dt_carga": str(load_date),
                "row_count": len(
                    dataframe
                ),
                "history_row_count": len(
                    history_dataframe
                ),
                "source_origin": (
                    dataframe[
                        "source_origin"
                    ].iloc[0]
                ),
                "is_synthetic": bool(
                    dataframe[
                        "is_synthetic"
                    ].iloc[0]
                ),
                "latest_file": str(
                    latest_path
                ),
                "snapshot_file": str(
                    snapshot_path
                ),
                "history_file": str(
                    history_path
                ),
            }

            manifest_path.write_text(
                json.dumps(
                    manifest,
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        except (
            OSError,
            ValueError,
            pd.errors.ParserError,
        ) as error:
            raise DataLoadError(
                "Falha ao salvar "
                "os arquivos locais"
            ) from error

        return {
            "latest": latest_path,
            "snapshot": snapshot_path,
            "history": history_path,
            "manifest": manifest_path,
        }

    def load(
        self,
        dataframe,
    ):
        """Salva os arquivos e realiza a carga opcional."""

        paths = self.save_csv(
            dataframe
        )

        if not self.storage.get(
            "load_to_bigquery",
            False,
        ):
            return {
                "loaded": 0,
                "paths": paths,
            }

        try:
            client = (
                self.client
                or bigquery.Client(
                    project=self.storage[
                        "project_id"
                    ]
                )
            )

            job_config = (
                bigquery.LoadJobConfig(
                    write_disposition=(
                        bigquery
                        .WriteDisposition
                        .WRITE_APPEND
                    )
                )
            )

            job = (
                client
                .load_table_from_dataframe(
                    dataframe,
                    self.table_id,
                    job_config=job_config,
                )
            )

            job.result()

            loaded = (
                job.output_rows
                if job.output_rows
                is not None
                else len(dataframe)
            )

            return {
                "loaded": int(loaded),
                "paths": paths,
            }

        except Exception as error:
            raise DataLoadError(
                "Os arquivos locais foram criados, "
                "mas a carga no BigQuery falhou"
            ) from error