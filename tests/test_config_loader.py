"""Testes essenciais das configurações do projeto."""

import json
from pathlib import Path

import pytest

from src.config_loader import ConfigLoader
from src.exceptions import ConfigurationError


def test_load_settings_returns_final_configuration():
    settings = ConfigLoader().load_settings()

    assert settings["source"]["mode"] in {"api", "file"}
    assert settings["source"]["data_directory"] == "data"
    assert settings["extraction"]["page_size"] == 50
    assert settings["storage"]["table_id"] == "tb_publicaciones_mercado_libre"
    assert settings["result"]["file_name"] == "tb_publicaciones_mercado_libre.csv"


def test_get_enabled_products_returns_only_enabled():
    products = ConfigLoader().get_enabled_products()

    assert products
    assert all(product["enabled"] for product in products)
    assert all(product.get("search_query") for product in products)


def test_load_endpoints_returns_expected_paths():
    endpoints = ConfigLoader().load_endpoints()

    assert endpoints["base_url"] == "https://api.mercadolibre.com"
    assert endpoints["endpoints"]["items_bulk"] == "/items/bulk"
    assert endpoints["endpoints"]["currency_conversion"] == "/currency_conversions/search"


def test_missing_settings_file_raises_error(tmp_path: Path):
    loader = ConfigLoader()
    loader.config_path = tmp_path

    with pytest.raises(ConfigurationError, match="Arquivo não encontrado"):
        loader.load_settings()


def test_invalid_settings_json_raises_error(tmp_path: Path):
    (tmp_path / "settings.json").write_text("{inválido", encoding="utf-8")
    loader = ConfigLoader()
    loader.config_path = tmp_path

    with pytest.raises(ConfigurationError, match="JSON inválido"):
        loader.load_settings()


def test_invalid_source_mode_raises_error(tmp_path: Path):
    settings = ConfigLoader().load_settings()
    settings["source"]["mode"] = "auto"
    (tmp_path / "settings.json").write_text(
        json.dumps(settings), encoding="utf-8"
    )
    loader = ConfigLoader()
    loader.config_path = tmp_path

    with pytest.raises(ConfigurationError, match="api ou file"):
        loader.load_settings()
