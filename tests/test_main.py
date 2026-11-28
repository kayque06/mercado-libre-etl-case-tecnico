"""
Pruebas automatizadas para la orquestacion principal del ETL.

Las pruebas utilizan dependencias simuladas y no realizan llamadas
reales a Mercado Libre ni a BigQuery.
"""

from unittest.mock import MagicMock, patch

import pandas as pd

import main as main_module
from src.exceptions import DataExtractionError


def build_settings() -> dict:
    """
    Retorna configuraciones minimas para la orquestacion.
    """

    return {
        "api": {
            "site_id": "MLA",
        },
        "extraction": {
            "only_new_products": True,
        },
        "currency": {
            "source_currency": "ARS",
            "target_currency": "USD",
        },
        "data_model": {
            "type": "snapshot",
            "load_strategy": "append",
        },
        "storage": {
            "provider": "bigquery",
            "project_id": "test-project",
            "dataset_id": "test_dataset",
            "table_id": "publicaciones",
        },
    }


def test_run_pipeline_executes_complete_flow() -> None:
    """
    Verifica extraccion, transformacion y carga en una unica ejecucion.
    """

    config_loader = MagicMock()
    config_loader.load_settings.return_value = build_settings()
    config_loader_factory = MagicMock(
        return_value=config_loader
    )

    extracted_data = {
        "items": {
            "MLA100": {
                "id": "MLA100",
            },
            "MLA200": {
                "id": "MLA200",
            },
        }
    }

    extractor = MagicMock()
    extractor.extract.return_value = extracted_data

    extractor_context = MagicMock()
    extractor_context.__enter__.return_value = extractor
    extractor_context.__exit__.return_value = None

    extractor_factory = MagicMock(
        return_value=extractor_context
    )

    dataframe = pd.DataFrame(
        [
            {
                "item_id": "MLA100",
            },
            {
                "item_id": "MLA200",
            },
        ]
    )

    transformer = MagicMock()
    transformer.job_run_id = "job-test-001"
    transformer.transform.return_value = dataframe
    transformer_factory = MagicMock(
        return_value=transformer
    )

    loader = MagicMock()
    loader.load.return_value = 2
    loader_factory = MagicMock(
        return_value=loader
    )

    summary = main_module.run_pipeline(
        config_loader_factory=config_loader_factory,
        extractor_factory=extractor_factory,
        transformer_factory=transformer_factory,
        loader_factory=loader_factory,
    )

    config_loader_factory.assert_called_once_with()

    extractor_factory.assert_called_once_with(
        config_loader=config_loader
    )

    transformer_factory.assert_called_once_with(
        config_loader=config_loader
    )

    loader_factory.assert_called_once_with(
        project_id="test-project",
        dataset_id="test_dataset",
        table_id="publicaciones",
        load_strategy="append",
    )

    extractor.extract.assert_called_once_with()
    transformer.transform.assert_called_once_with(
        extracted_data
    )
    loader.load.assert_called_once_with(
        dataframe
    )

    extractor_context.__exit__.assert_called_once()

    assert summary == {
        "job_run_id": "job-test-001",
        "extracted_items": 2,
        "transformed_records": 2,
        "loaded_records": 2,
    }


def test_run_pipeline_loads_empty_dataframe_without_failure() -> None:
    """
    Verifica el resumen cuando la transformacion no produce registros.
    """

    config_loader = MagicMock()
    config_loader.load_settings.return_value = build_settings()

    extractor = MagicMock()
    extractor.extract.return_value = {
        "items": {}
    }

    extractor_context = MagicMock()
    extractor_context.__enter__.return_value = extractor

    transformer = MagicMock()
    transformer.job_run_id = "job-empty"
    transformer.transform.return_value = pd.DataFrame()

    loader = MagicMock()
    loader.load.return_value = 0

    summary = main_module.run_pipeline(
        config_loader_factory=MagicMock(
            return_value=config_loader
        ),
        extractor_factory=MagicMock(
            return_value=extractor_context
        ),
        transformer_factory=MagicMock(
            return_value=transformer
        ),
        loader_factory=MagicMock(
            return_value=loader
        ),
    )

    assert summary["extracted_items"] == 0
    assert summary["transformed_records"] == 0
    assert summary["loaded_records"] == 0
    loader.load.assert_called_once()


def test_main_returns_zero_on_success() -> None:
    """
    Verifica el codigo de salida exitoso.
    """

    with patch.object(
        main_module,
        "run_pipeline",
        return_value={
            "job_run_id": "job-test",
            "loaded_records": 1,
        },
    ) as run_pipeline_mock:
        exit_code = main_module.main()

    assert exit_code == 0
    run_pipeline_mock.assert_called_once_with()


def test_main_returns_one_for_controlled_error() -> None:
    """
    Verifica el codigo de salida de errores controlados.
    """

    with patch.object(
        main_module,
        "run_pipeline",
        side_effect=DataExtractionError(
            "Error simulado"
        ),
    ):
        exit_code = main_module.main()

    assert exit_code == 1


def test_main_returns_one_for_unexpected_error() -> None:
    """
    Verifica el codigo de salida de errores inesperados.
    """

    with patch.object(
        main_module,
        "run_pipeline",
        side_effect=RuntimeError(
            "Error inesperado"
        ),
    ):
        exit_code = main_module.main()

    assert exit_code == 1


def test_extractor_context_is_closed_when_extraction_fails() -> None:
    """
    Verifica el cierre del extractor cuando la extraccion falla.
    """

    config_loader = MagicMock()
    config_loader.load_settings.return_value = build_settings()

    extractor = MagicMock()
    extractor.extract.side_effect = DataExtractionError(
        "Error de extraccion"
    )

    extractor_context = MagicMock()
    extractor_context.__enter__.return_value = extractor
    extractor_context.__exit__.return_value = None

    try:
        main_module.run_pipeline(
            config_loader_factory=MagicMock(
                return_value=config_loader
            ),
            extractor_factory=MagicMock(
                return_value=extractor_context
            ),
            transformer_factory=MagicMock(),
            loader_factory=MagicMock(),
        )
    except DataExtractionError:
        pass

    extractor_context.__exit__.assert_called_once()
