"""Testes da extração simplificada."""

from unittest.mock import MagicMock

from src.config_loader import ConfigLoader
from src.extract import Extractor


def test_file_extraction_reads_demonstration_data():
    with Extractor() as extractor:
        data = extractor.extract()

    assert data["metadata"] == {
        "source_mode": "file",
        "is_synthetic": True,
    }
    assert len(data["items"]) == 13
    assert len(data["product_searches"][0]["item_ids"]) == 14
    assert data["currency_conversion"]["rate"] == 0.001
    assert data["currencies"][0]["id"] == "ARS"


def test_file_extraction_ignores_failed_bulk_item():
    with Extractor() as extractor:
        data = extractor.extract()

    assert "MLA-DEMO-014" not in data["items"]
    assert "MLA-DEMO-013" in data["items"]


def test_close_does_nothing_in_file_mode():
    extractor = Extractor()
    assert extractor.api is None
    extractor.close()


def test_api_mode_uses_injected_client():
    loader = ConfigLoader()
    settings = loader.load_settings()
    settings["source"]["mode"] = "api"

    fake_loader = MagicMock()
    fake_loader.project_root = loader.project_root
    fake_loader.load_settings.return_value = settings
    fake_loader.get_enabled_products.return_value = [
        {
            "product_id": "SGS24",
            "product_line": "Samsung Galaxy S24",
            "product_variant": "Samsung Galaxy S24",
            "search_query": "Samsung Galaxy S24",
            "enabled": True,
        }
    ]

    api = MagicMock()
    api.search_products.return_value = {"results": []}
    api.get_currency_conversion.return_value = {
        "currency_base": "ARS",
        "currency_quote": "USD",
        "rate": 0.001,
    }
    api.get_currencies.return_value = []

    with Extractor(api=api, config_loader=fake_loader) as extractor:
        data = extractor.extract()

    assert data["metadata"]["source_mode"] == "api"
    assert data["items"] == {}
    api.search_products.assert_called_once()
    api.close.assert_called_once()
