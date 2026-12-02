"""Testes do carregamento das configurações atuais do ETL."""

import json
from copy import deepcopy

import pytest

from src.config_loader import ConfigLoader
from src.exceptions import ConfigurationError


def test_load_settings_returns_current_source():
    settings = ConfigLoader().load_settings()

    assert settings["source"]["mode"] == "api"
    assert settings["source"]["origin"] == "mock"
    assert settings["extraction"]["page_size"] == 50
    assert settings["extraction"]["max_records_per_product"] == 600


def test_load_endpoints_selects_mock_url():
    endpoints = ConfigLoader().load_endpoints()

    assert endpoints["base_url"] == "http://127.0.0.1:8000"
    assert endpoints["endpoints"] == {
        "search": "/sites/{site_id}/search",
        "products_search": "/products/search",
        "items_bulk": "/items/bulk",
        "currencies": "/currencies",
        "currency_conversion": "/currency_conversions/search",
    }


def test_get_enabled_products_returns_four_models():
    products = ConfigLoader().get_enabled_products()

    assert [product["product_id"] for product in products] == [
        "SGS24",
        "SGS24PLUS",
        "SGS24ULTRA",
        "SGS25",
    ]
    assert all(product["enabled"] for product in products)


def test_missing_settings_file_raises_error(tmp_path):
    loader = ConfigLoader()
    loader.config_path = tmp_path

    with pytest.raises(ConfigurationError, match="Arquivo não encontrado"):
        loader.load_settings()


def test_invalid_json_raises_error(tmp_path):
    (tmp_path / "settings.json").write_text("{inválido", encoding="utf-8")
    loader = ConfigLoader()
    loader.config_path = tmp_path

    with pytest.raises(ConfigurationError, match="JSON inválido"):
        loader.load_settings()


def test_invalid_source_combination_raises_error(tmp_path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["source"] = {
        "mode": "file",
        "origin": "mock",
        "data_directory": "data",
    }
    (tmp_path / "settings.json").write_text(
        json.dumps(settings),
        encoding="utf-8",
    )

    loader = ConfigLoader()
    loader.config_path = tmp_path

    with pytest.raises(ConfigurationError, match="Combinação inválida"):
        loader.load_settings()
