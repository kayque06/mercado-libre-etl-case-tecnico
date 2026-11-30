"""
Responsable de cargar DataFrames transformados en BigQuery.

La carga utiliza un schema explicito, estrategia append y un cliente
inyectable para permitir pruebas sin conexiones externas.
"""

from typing import Any

import pandas as pd
from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

from src.constants import LOAD_STRATEGY_APPEND
from src.exceptions import DataLoadError
from src.logger import setup_logger


logger = setup_logger(__name__)


class Loader:
    """
    Valida y carga snapshots analiticos en BigQuery.
    """

    def __init__(
        self,
        project_id: str,
        dataset_id: str,
        table_id: str,
        load_strategy: str,
        client: Any | None = None,
    ) -> None:
        self.project_id = self._validate_identifier(
            project_id,
            "project_id",
        )
        self.dataset_id = self._validate_identifier(
            dataset_id,
            "dataset_id",
        )
        self.table_id = self._validate_identifier(
            table_id,
            "table_id",
        )

        if load_strategy != LOAD_STRATEGY_APPEND:
            raise DataLoadError(
                "La estrategia de carga no esta habilitada: "
                f"{load_strategy}"
            )

        self.load_strategy = load_strategy
        self.full_table_id = (
            f"{self.project_id}."
            f"{self.dataset_id}."
            f"{self.table_id}"
        )
        self.client = client or bigquery.Client(
            project=self.project_id
        )
        self.schema = self._build_schema()
        self.expected_columns = [
            field.name
            for field in self.schema
        ]

    def load(
        self,
        dataframe: pd.DataFrame,
    ) -> int:
        """
        Carga un DataFrame en BigQuery y retorna las filas cargadas.
        """

        if not isinstance(dataframe, pd.DataFrame):
            raise DataLoadError(
                "El objeto recibido para carga debe ser un DataFrame."
            )

        self._validate_columns(dataframe)

        if dataframe.empty:
            logger.warning(
                "El DataFrame esta vacio. No se ejecutara una carga."
            )
            return 0

        prepared_dataframe = self._prepare_dataframe(dataframe)

        job_config = bigquery.LoadJobConfig(
            schema=self.schema,
            write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        )

        logger.info(
            "Iniciando carga en BigQuery. "
            f"Tabla: {self.full_table_id}. "
            f"Registros: {len(prepared_dataframe)}."
        )

        try:
            load_job = self.client.load_table_from_dataframe(
                prepared_dataframe,
                self.full_table_id,
                job_config=job_config,
            )
            load_job.result()

        except GoogleAPICallError as error:
            raise DataLoadError(
                "BigQuery rechazo la operacion de carga."
            ) from error
        except Exception as error:
            raise DataLoadError(
                "Ocurrio un error inesperado durante la carga en BigQuery."
            ) from error

        output_rows = getattr(
            load_job,
            "output_rows",
            None,
        )
        loaded_rows = (
            int(output_rows)
            if output_rows is not None
            else len(prepared_dataframe)
        )

        logger.info(
            "Carga finalizada. "
            f"Tabla: {self.full_table_id}. "
            f"Registros cargados: {loaded_rows}."
        )

        return loaded_rows

    def _validate_columns(
        self,
        dataframe: pd.DataFrame,
    ) -> None:
        """
        Verifica que el DataFrame coincida exactamente con el schema.
        """

        dataframe_columns = list(dataframe.columns)
        missing_columns = [
            column
            for column in self.expected_columns
            if column not in dataframe_columns
        ]
        extra_columns = [
            column
            for column in dataframe_columns
            if column not in self.expected_columns
        ]

        if missing_columns or extra_columns:
            details = []

            if missing_columns:
                details.append(
                    "faltantes="
                    + ", ".join(missing_columns)
                )

            if extra_columns:
                details.append(
                    "adicionales="
                    + ", ".join(extra_columns)
                )

            raise DataLoadError(
                "Las columnas del DataFrame no coinciden con el schema: "
                + " | ".join(details)
            )

    def _prepare_dataframe(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Ordena columnas y normaliza arreglos repetidos.
        """

        prepared = dataframe.loc[
            :,
            self.expected_columns,
        ].copy()

        repeated_columns = [
            field.name
            for field in self.schema
            if field.mode == "REPEATED"
        ]

        for column in repeated_columns:
            prepared[column] = prepared[column].apply(
                self._normalize_repeated_value
            )

        return prepared

    @staticmethod
    def _normalize_repeated_value(value: Any) -> list[str]:
        """
        Convierte valores nulos o escalares en listas seguras.
        """

        if value is None:
            return []

        if isinstance(value, float) and pd.isna(value):
            return []

        values = value if isinstance(value, list) else [value]

        return [
            str(entry)
            for entry in values
            if entry is not None
            and not (
                isinstance(entry, float)
                and pd.isna(entry)
            )
        ]

    @staticmethod
    def _validate_identifier(
        value: Any,
        field_name: str,
    ) -> str:
        """
        Valida identificadores requeridos de BigQuery.
        """

        if not isinstance(value, str) or not value.strip():
            raise DataLoadError(
                f"La configuracion {field_name} no puede estar vacia."
            )

        return value.strip()

    @staticmethod
    def _field(
        name: str,
        field_type: str,
        mode: str = "NULLABLE",
    ) -> bigquery.SchemaField:
        """
        Crea un campo de schema de BigQuery.
        """

        return bigquery.SchemaField(
            name,
            field_type,
            mode=mode,
        )

    @classmethod
    def _build_schema(
        cls,
    ) -> list[bigquery.SchemaField]:
        """
        Define el schema explicito de la tabla publicaciones.
        """

        field = cls._field

        return [
            field("job_run_id", "STRING", "REQUIRED"),
            field("job_run", "TIMESTAMP", "REQUIRED"),
            field("snapshot_date", "DATE", "REQUIRED"),
            field("load_timestamp", "TIMESTAMP", "REQUIRED"),
            field("site_id", "STRING", "REQUIRED"),
            field("configured_product_id", "STRING"),
            field("configured_product_line", "STRING"),
            field("configured_product_variant", "STRING"),
            field("search_query", "STRING"),
            field("matched_product_ids", "STRING", "REPEATED"),
            field("matched_product_lines", "STRING", "REPEATED"),
            field("matched_product_variants", "STRING", "REPEATED"),
            field("matched_search_queries", "STRING", "REPEATED"),
            field("search_match_count", "INTEGER"),
            field("item_id", "STRING", "REQUIRED"),
            field("parent_item_id", "STRING"),
            field("title", "STRING"),
            field("permalink", "STRING"),
            field("category_id", "STRING"),
            field("domain_id", "STRING"),
            field("listing_type_id", "STRING"),
            field("catalog_product_id", "STRING"),
            field("catalog_match_found", "BOOLEAN"),
            field("catalog_match_method", "STRING"),
            field("catalog_match_count", "INTEGER"),
            field("catalog_search_product_id", "STRING"),
            field("catalog_search_product_name", "STRING"),
            field("catalog_search_status", "STRING"),
            field("catalog_search_domain_id", "STRING"),
            field("catalog_detected_brand", "STRING"),
            field("catalog_detected_line", "STRING"),
            field("catalog_detected_model", "STRING"),
            field("catalog_gtin", "STRING"),
            field("catalog_listing", "BOOLEAN"),
            field("user_product_id", "STRING"),
            field("family_id", "STRING"),
            field("family_name", "STRING"),
            field("item_status", "STRING"),
            field("item_sub_status", "STRING", "REPEATED"),
            field("item_tags", "STRING", "REPEATED"),
            field("variation_count", "INTEGER"),
            field("detected_brand", "STRING"),
            field("detected_line", "STRING"),
            field("detected_model", "STRING"),
            field("item_condition", "STRING"),
            field("grading", "STRING"),
            field("gtin", "STRING"),
            field("mpn", "STRING"),
            field("seller_sku", "STRING"),
            field("internal_memory", "STRING"),
            field("ram_memory", "STRING"),
            field("color", "STRING"),
            field("is_dual_sim", "BOOLEAN"),
            field("seller_id", "INTEGER"),
            field("seller_nickname", "STRING"),
            field("seller_reputation_level", "STRING"),
            field("seller_power_status", "STRING"),
            field("seller_transactions_total", "INTEGER"),
            field("seller_transactions_completed", "INTEGER"),
            field("seller_transactions_canceled", "INTEGER"),
            field("seller_city", "STRING"),
            field("seller_state", "STRING"),
            field("seller_country", "STRING"),
            field("price", "NUMERIC"),
            field("base_price", "NUMERIC"),
            field("original_price", "NUMERIC"),
            field("currency_id", "STRING"),
            field("price_usd", "NUMERIC"),
            field("conversion_rate", "NUMERIC"),
            field("conversion_created_at", "TIMESTAMP"),
            field("warranty_type", "STRING"),
            field("warranty_time", "STRING"),
            field("has_warranty", "BOOLEAN"),
            field("shipping_mode", "STRING"),
            field("logistic_type", "STRING"),
            field("free_shipping", "BOOLEAN"),
            field("local_pick_up", "BOOLEAN"),
            field("store_pick_up", "BOOLEAN"),
            field("shipping_tags", "STRING", "REPEATED"),
            field("sold_quantity", "INTEGER"),
            field("start_time", "TIMESTAMP"),
            field("stop_time", "TIMESTAMP"),
            field("end_time", "TIMESTAMP"),
            field("expiration_time", "TIMESTAMP"),
            field("date_created", "TIMESTAMP"),
            field("last_updated", "TIMESTAMP"),
        ]
