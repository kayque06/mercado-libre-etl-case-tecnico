"""
Punto de entrada del proceso ETL.
"""

from src.config_loader import ConfigLoader
from src.extract import Extractor
from src.transform import Transformer
from src.load import Loader
from src.logger import setup_logger


logger = setup_logger(__name__)


def main():
    """
    Ejecuta el flujo completo del ETL.
    """

    logger.info(
        "========================================"
    )

    logger.info(
        "Inicio del proceso ETL"
    )

    logger.info(
        "========================================"
    )

    config_loader = ConfigLoader()

    settings = (
        config_loader.load_settings()
    )

    storage_settings = (
        settings["storage"]
    )

    extractor = Extractor()

    transformer = Transformer()

    loader = Loader(
        project_id=storage_settings["project_id"],
        dataset_id=storage_settings["dataset_id"],
        table_id=storage_settings["table_id"],
        load_strategy=storage_settings["load_strategy"]
    )

    extracted_products = extractor.extract()

    total_loaded_records = 0

    for product in extracted_products:

        product_id = (
            product["product_id"]
        )

        product_name = (
            product["product_name"]
        )

        raw_data = (
            product["data"]
        )

        logger.info(
            f"Iniciando procesamiento de "
            f"{product_name}"
        )

        dataframe = transformer.transform(
            raw_data=raw_data,
            product_id=product_id,
            product_name=product_name
        )

        loader.load(dataframe)

        total_loaded_records += len(
            dataframe
        )

        logger.info(
            f"Procesamiento finalizado para "
            f"{product_name}"
        )

    logger.info(
        "========================================"
    )

    logger.info(
        f"Proceso ETL completado. "
        f"Total de registros procesados: "
        f"{total_loaded_records}"
    )

    logger.info(
        "========================================"
    )


if __name__ == "__main__":
    main()