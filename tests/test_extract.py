"""Testes da extração com os fixtures de 520 referências."""

from copy import deepcopy
from unittest.mock import MagicMock

from src.config_loader import ConfigLoader
from src.extract import Extractor


def make_file_loader():
    real_loader = ConfigLoader()
    settings = deepcopy(real_loader.load_settings())
    settings["source"].update({"mode": "file", "origin": "local"})

    loader = MagicMock()
    loader.project_root = real_loader.project_root
    loader.load_settings.return_value = settings
    loader.get_enabled_products.return_value = real_loader.get_enabled_products()
    return loader


def test_file_extraction_reads_expanded_dataset():
    with Extractor(config_loader=make_file_loader()) as extractor:
        data = extractor.extract()

    assert data["metadata"] == {
        "source_mode": "file",
        "source_origin": "local",
        "http_integration": False,
        "is_synthetic": True,
    }
    assert len(data["items"]) == 510
    assert len(data["product_searches"][0]["item_ids"]) == 520
    assert data["currency_conversion"]["rate"] == 0.001
    assert [currency["id"] for currency in data["currencies"]] == ["ARS", "USD"]


def test_file_extraction_discards_bulk_errors():
    with Extractor(config_loader=make_file_loader()) as extractor:
        data = extractor.extract()

    assert "MLA-DEMO-052" not in data["items"]
    assert "MLA-DEMO-520" not in data["items"]
    assert "MLA-DEMO-001" in data["items"]


def test_file_mode_does_not_create_api_client():
    extractor = Extractor(config_loader=make_file_loader())

    assert extractor.api is None
    extractor.close()


def test_valid_items_accepts_only_successful_entries():
    entries = [
        {"id": "OK", "status_code": 200, "body": {"id": "OK"}},
        {"id": "ERROR", "status_code": 404, "body": {"message": "not found"}},
    ]

    assert Extractor._valid_items(entries) == {"OK": {"id": "OK"}}


def test_api_mode_uses_injected_client():
    real_loader = ConfigLoader()
    settings = deepcopy(real_loader.load_settings())
    settings["source"].update({"mode": "api", "origin": "mock"})
    settings["extraction"]["max_records_per_product"] = 50

    loader = MagicMock()
    loader.project_root = real_loader.project_root
    loader.load_settings.return_value = settings
    loader.get_enabled_products.return_value = [real_loader.get_enabled_products()[0]]

    api = MagicMock()
    api.search_products.return_value = {"results": []}
    api.get_currency_conversion.return_value = {
        "currency_base": "ARS",
        "currency_quote": "USD",
        "rate": 0.001,
    }
    api.get_currencies.return_value = [{"id": "ARS"}, {"id": "USD"}]

    with Extractor(api=api, config_loader=loader) as extractor:
        data = extractor.extract()

    assert data["items"] == {}
    assert data["metadata"]["source_origin"] == "mock"
    assert data["metadata"]["http_integration"] is True
    api.search_products.assert_called_once()
    api.get_items_bulk.assert_not_called()
    api.close.assert_called_once()
