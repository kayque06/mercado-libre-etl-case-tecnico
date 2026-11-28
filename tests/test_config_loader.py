"""
Pruebas automatizadas para el cargador de configuraciones.
"""

import json
from pathlib import Path

import pytest

from src.config_loader import ConfigLoader
from src.exceptions import ConfigurationError


@pytest.fixture
def config_loader() -> ConfigLoader:
    """
    Crea una instancia del cargador de configuraciones.
    """

    return ConfigLoader()


@pytest.fixture
def temporary_config_path(
    tmp_path: Path
) -> Path:
    """
    Crea un directorio temporal para archivos de configuración.
    """

    config_path = tmp_path / "config"

    config_path.mkdir()

    return config_path


def write_json_file(
    file_path: Path,
    content: dict
) -> None:
    """
    Escribe un archivo JSON utilizado durante las pruebas.
    """

    file_path.write_text(
        json.dumps(
            content,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )


def test_load_settings_returns_valid_configuration(
    config_loader: ConfigLoader
) -> None:
    """
    Verifica la carga correcta de settings.json.
    """

    settings = (
        config_loader.load_settings()
    )

    assert settings["api"]["site_id"] == "MLA"

    assert (
        settings["extraction"]
        ["page_size"]
        == 50
    )

    assert (
        settings["data_model"]
        ["type"]
        == "snapshot"
    )

    assert (
        settings["storage"]
        ["provider"]
        == "bigquery"
    )


def test_get_enabled_products_returns_only_enabled(
    config_loader: ConfigLoader
) -> None:
    """
    Verifica que solamente se retornen productos habilitados.
    """

    enabled_products = (
        config_loader.get_enabled_products()
    )

    assert enabled_products

    assert all(
        product["enabled"]
        for product in enabled_products
    )

    product_ids = {
        product["product_id"]
        for product in enabled_products
    }

    assert "SGS25" in product_ids
    assert "SGS24" in product_ids
    assert "SGS23" in product_ids
    assert "SGS22" not in product_ids


def test_get_endpoint_returns_configured_value(
    config_loader: ConfigLoader
) -> None:
    """
    Verifica la recuperación de un endpoint configurado.
    """

    endpoint = (
        config_loader.get_endpoint(
            "items_bulk"
        )
    )

    assert endpoint == "/items/bulk"


def test_get_unknown_endpoint_raises_error(
    config_loader: ConfigLoader
) -> None:
    """
    Verifica el error cuando el endpoint no existe.
    """

    with pytest.raises(
        ConfigurationError,
        match="No existe el endpoint"
    ):
        config_loader.get_endpoint(
            "endpoint_inexistente"
        )


def test_missing_configuration_file_raises_error(
    config_loader: ConfigLoader,
    temporary_config_path: Path
) -> None:
    """
    Verifica el error cuando un archivo no existe.
    """

    config_loader.config_path = (
        temporary_config_path
    )

    with pytest.raises(
        ConfigurationError,
        match="No se encontró el archivo"
    ):
        config_loader.load_settings()


def test_invalid_json_raises_error(
    config_loader: ConfigLoader,
    temporary_config_path: Path
) -> None:
    """
    Verifica el error cuando el JSON es inválido.
    """

    settings_path = (
        temporary_config_path
        / "settings.json"
    )

    settings_path.write_text(
        "{json_invalido",
        encoding="utf-8"
    )

    config_loader.config_path = (
        temporary_config_path
    )

    with pytest.raises(
        ConfigurationError,
        match="no contiene un JSON válido"
    ):
        config_loader.load_settings()


def test_invalid_site_id_raises_error(
    config_loader: ConfigLoader,
    temporary_config_path: Path
) -> None:
    """
    Verifica que un site_id no permitido sea rechazado.
    """

    invalid_settings = {
        "api": {
            "site_id": "INVALID",
            "timeout_seconds": 30,
            "max_retries": 3,
            "backoff_factor": 2,
            "items_bulk_size": 20,
            "users_bulk_size": 20
        },
        "extraction": {
            "page_size": 50,
            "max_records_per_product": 500,
            "only_new_products": True
        },
        "currency": {
            "source_currency": "ARS",
            "target_currency": "USD"
        },
        "data_model": {
            "type": "snapshot",
            "load_strategy": "append"
        },
        "storage": {
            "provider": "bigquery",
            "project_id": "mercado-libre-etl",
            "dataset_id": "mercado_libre_etl",
            "table_id": "publicaciones"
        }
    }

    write_json_file(
        temporary_config_path
        / "settings.json",
        invalid_settings
    )

    config_loader.config_path = (
        temporary_config_path
    )

    with pytest.raises(
        ConfigurationError,
        match="no está habilitado"
    ):
        config_loader.load_settings()


def test_duplicated_product_id_raises_error(
    config_loader: ConfigLoader,
    temporary_config_path: Path
) -> None:
    """
    Verifica que no existan identificadores duplicados.
    """

    duplicated_products = {
        "products": [
            {
                "product_id": "SGS24",
                "product_name": (
                    "Samsung Galaxy S24"
                ),
                "enabled": True
            },
            {
                "product_id": "SGS24",
                "product_name": (
                    "Samsung Galaxy S24 Ultra"
                ),
                "enabled": True
            }
        ]
    }

    write_json_file(
        temporary_config_path
        / "products.json",
        duplicated_products
    )

    config_loader.config_path = (
        temporary_config_path
    )

    with pytest.raises(
        ConfigurationError,
        match="está duplicado"
    ):
        config_loader.load_products()


def test_configuration_without_enabled_products_raises_error(
    config_loader: ConfigLoader,
    temporary_config_path: Path
) -> None:
    """
    Verifica que exista al menos un producto habilitado.
    """

    disabled_products = {
        "products": [
            {
                "product_id": "SGS22",
                "product_name": (
                    "Samsung Galaxy S22"
                ),
                "enabled": False
            }
        ]
    }

    write_json_file(
        temporary_config_path
        / "products.json",
        disabled_products
    )

    config_loader.config_path = (
        temporary_config_path
    )

    with pytest.raises(
        ConfigurationError,
        match="No existen productos habilitados"
    ):
        config_loader.get_enabled_products()