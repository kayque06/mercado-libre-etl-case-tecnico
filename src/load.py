"""Salva o resultado em CSV e, opcionalmente, carrega no BigQuery."""

from pathlib import Path
from google.cloud import bigquery
from src.exceptions import DataLoadError


class Loader:
    def __init__(self, settings, client=None):
        self.settings = settings
        self.storage = settings["storage"]
        self.result = settings["result"]
        self.client = client

    def save_csv(self, dataframe):
        output = Path(self.result["directory"])
        output.mkdir(parents=True, exist_ok=True)
        path = output / self.result["file_name"]
        dataframe.to_csv(path, index=False, encoding="utf-8-sig")
        return path

    def load(self, dataframe):
        self.save_csv(dataframe)
        if not self.storage.get("load_to_bigquery"):
            return 0
        try:
            client = self.client or bigquery.Client(project=self.storage["project_id"])
            table = f"{self.storage['project_id']}.{self.storage['dataset_id']}.{self.storage['table_id']}"
            job = client.load_table_from_dataframe(
                dataframe,
                table,
                job_config=bigquery.LoadJobConfig(
                    write_disposition=bigquery.WriteDisposition.WRITE_APPEND
                ),
            )
            job.result()
            return int(getattr(job, "output_rows", len(dataframe)))
        except Exception as error:
            raise DataLoadError("Falha ao carregar dados no BigQuery") from error
