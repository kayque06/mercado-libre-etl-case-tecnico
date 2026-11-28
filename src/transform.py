"""
Responsable de la transformación y normalización de datos.
"""

from datetime import datetime

import pandas as pd

from src.logger import setup_logger


logger = setup_logger(__name__)


class Transformer:

    def __init__(self):
        self.job_run = datetime.now()
        self.snapshot_date = self.job_run.date()

    def transform(
        self,
        raw_data: list,
        product_id: str,
        product_name: str
    ) -> pd.DataFrame:
        """
        Transforma datos extraídos de la API
        en una estructura analítica.
        """

        logger.info(
            f"Iniciando transformación para {product_name}"
        )

        transformed_data = []

        for item in raw_data:

            transformed_data.append({

                # Información del snapshot

                "job_run": self.job_run,
                "snapshot_date": self.snapshot_date,

                # Producto monitoreado

                "product_id": product_id,
                "product_name": product_name,

                # Publicación

                "item_id": item.get("id"),
                "titulo": item.get("title"),
                "permalink": item.get("permalink"),

                # Vendedor

                "seller_id": (
                    item.get("seller", {})
                    .get("id")
                ),

                "seller_nickname": (
                    item.get("seller", {})
                    .get("nickname")
                ),

                # Precios

                "precio": item.get("price"),
                "moneda": item.get("currency_id"),

                # Conversión monetaria
                # Será calculada en una etapa posterior

                "precio_usd": None,

                # Características del producto

                "condicion": item.get("condition"),
                "garantia": item.get("warranty"),

                # Información de envío

                "shipping_mode": (
                    item.get("shipping", {})
                    .get("mode")
                ),

                # Métricas comerciales

                "sold_quantity": item.get(
                    "sold_quantity"
                ),

                # Auditoría

                "load_timestamp": datetime.now()

            })

        df = pd.DataFrame(transformed_data)

        logger.info(
            f"Transformación finalizada. "
            f"Registros transformados: {len(df)}"
        )

        return df