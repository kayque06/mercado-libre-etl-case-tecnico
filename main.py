"""
Punto de entrada y orquestacion del proceso ETL.
"""

import sys
from typing import Any, Callable

from src.config_loader import ConfigLoader
from src.exceptions import ETLException
from src.extract import Extractor
from src.load import Loader
from src.logger import setup_logger
from src.transform import Transformer


logger = setup_logger(__name__)


def run_pipeline(
    config_loader_factory: Callable[[], ConfigLoader] = ConfigLoader,
    extractor_factory: Callable[..., Extractor] = Extractor,
    transformer_factory: Callable[..., Transformer] = Transformer,
    loader_factory: Callable[..., Loader] = Loader,
) -> dict[str, Any]:
    """
    Ejecuta el flujo completo y retorna un resumen de la ejecucion.
    """

    logger.info("========================================")
    logger.info("Inicio del proceso ETL")
    logger.info("========================================")

    config_loader = config_loader_factory()
    settings = config_loader.load_settings()

    storage_settings = settings["storage"]
    data_model_settings = settings["data_model"]

    transformer = transformer_factory(
        config_loader=config_loader
    )

    loader = loader_factory(
        project_id=storage_settings["project_id"],
        dataset_id=storage_settings["dataset_id"],
        table_id=storage_settings["table_id"],
        load_strategy=data_model_settings["load_strategy"],
    )

    with extractor_factory(
        config_loader=config_loader
    ) as extractor:
        extracted_data = extractor.extract()

    dataframe = transformer.transform(
        extracted_data
    )

    loaded_records = loader.load(
        dataframe
    )

    summary = {
        "job_run_id": transformer.job_run_id,
        "extracted_items": len(
            extracted_data.get("items", {})
        ),
        "transformed_records": len(dataframe),
        "loaded_records": loaded_records,
    }

    logger.info(
        "Proceso ETL completado. "
        f"Job run ID: {summary['job_run_id']}. "
        f"Publicaciones extraidas: "
        f"{summary['extracted_items']}. "
        f"Registros transformados: "
        f"{summary['transformed_records']}. "
        f"Registros cargados: "
        f"{summary['loaded_records']}."
    )
    logger.info("========================================")

    return summary


def main() -> int:
    """
    Ejecuta el pipeline y retorna un codigo de salida del proceso.
    """

    try:
        run_pipeline()
        return 0

    except ETLException as error:
        logger.error(
            "El proceso ETL finalizo con un error controlado: "
            f"{error}"
        )
        return 1

    except Exception:
        logger.exception(
            "El proceso ETL finalizo con un error inesperado."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
