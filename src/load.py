"""
Responsable de la carga de datos en BigQuery.
"""

from google.cloud import bigquery

from src.logger import setup_logger


logger = setup_logger(__name__)


class Loader:

    def __init__(
        self,
        project_id: str,
        dataset_id: str,
        table_id: str,
        load_strategy: str
    ):

        self.client = bigquery.Client(
            project=project_id
        )

        self.table_path = (
            f"{project_id}."
            f"{dataset_id}."
            f"{table_id}"
        )

        self.load_strategy = (
            load_strategy
        )

    def _get_write_disposition(self):
        """
        Traduce la estrategia de carga
        a la configuración de BigQuery.
        """

        strategies = {
            "append": (
                bigquery.WriteDisposition
                .WRITE_APPEND
            ),

            "truncate": (
                bigquery.WriteDisposition
                .WRITE_TRUNCATE
            )
        }

        return strategies[
            self.load_strategy
        ]

    def load(
        self,
        dataframe
    ):
        """
        Realiza la carga en BigQuery.
        """

        total_records = len(dataframe)

        logger.info(
            f"Iniciando carga de "
            f"{total_records} registros"
        )

        job_config = (
            bigquery.LoadJobConfig(
                write_disposition=(
                    self._get_write_disposition()
                )
            )
        )

        job = (
            self.client.load_table_from_dataframe(
                dataframe,
                self.table_path,
                job_config=job_config
            )
        )

        job.result()

        logger.info(
            f"Carga finalizada correctamente. "
            f"{total_records} registros insertados."
        )

        return True