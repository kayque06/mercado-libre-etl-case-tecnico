"""
Responsable de la extracción de datos desde las APIs de Mercado Libre.
"""

from src.config_loader import ConfigLoader
from src.logger import setup_logger
from src.mercado_libre_api import MercadoLibreAPI


logger = setup_logger(__name__)


class Extractor:

    def __init__(self):

        self.config_loader = ConfigLoader()
        self.api = MercadoLibreAPI()

        self.settings = (
            self.config_loader.load_settings()
        )

        self.products = (
            self.config_loader.get_enabled_products()
        )

        self.api_settings = (
            self.settings["api"]
        )

        self.extraction_settings = (
            self.settings["extraction"]
        )

    def extract(self):
        """
        Ejecuta el proceso de extracción para todos
        los productos habilitados.
        """

        extracted_products = []

        site_id = (
            self.api_settings["site_id"]
        )

        page_size = (
            self.extraction_settings["page_size"]
        )

        max_records = (
            self.extraction_settings["max_records"]
        )

        logger.info(
            "Iniciando proceso de extracción"
        )

        for product in self.products:

            product_id = (
                product["product_id"]
            )

            product_name = (
                product["product_name"]
            )

            logger.info(
                f"Procesando producto: "
                f"{product_name}"
            )

            product_data = []

            offset = 0

            while offset < max_records:

                response = (
                    self.api.search_products(
                        site_id=site_id,
                        product_name=product_name,
                        limit=page_size,
                        offset=offset
                    )
                )

                results = response.get(
                    "results",
                    []
                )

                if not results:
                    break

                logger.info(
                    f"{len(results)} publicaciones encontradas "
                    f"para {product_name}"
                )

                for item in results:

                    item_id = item.get("id")

                    if not item_id:
                        continue

                    try:

                        item_detail = (
                            self.api.get_item_detail(
                                item_id
                            )
                        )

                        product_data.append(
                            item_detail
                        )

                    except Exception as error:

                        logger.error(
                            f"Error obteniendo detalle "
                            f"del ítem {item_id}: "
                            f"{error}"
                        )

                offset += page_size

            extracted_products.append(
                {
                    "product_id": product_id,
                    "product_name": product_name,
                    "data": product_data
                }
            )

            logger.info(
                f"Total registros extraídos para "
                f"{product_name}: "
                f"{len(product_data)}"
            )

        logger.info(
            "Proceso de extracción finalizado"
        )

        return extracted_products