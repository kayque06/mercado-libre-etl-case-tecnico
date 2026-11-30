"""Extrai dados da API ou dos JSONs locais, conforme configuração."""

import json
from pathlib import Path
from src.config_loader import ConfigLoader
from src.constants import HTTP_OK
from src.exceptions import DataExtractionError
from src.mercado_libre_api import MercadoLibreAPI


class Extractor:
    def __init__(self, api=None, config_loader=None):
        self.config = config_loader or ConfigLoader()
        self.settings = self.config.load_settings()
        self.products = self.config.get_enabled_products()
        self.mode = self.settings["source"]["mode"]
        self.data_path = self.config.project_root / self.settings["source"]["data_directory"]
        self.api = api or (MercadoLibreAPI() if self.mode == "api" else None)

    def _read_json(self, name):
        path = self.data_path / name
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise DataExtractionError(f"Não foi possível ler {path}") from error

    def _file_payload(self, name):
        content = self._read_json(name)
        if "response" in content:
            return content["response"]
        responses = content.get("responses", [])
        if not responses:
            raise DataExtractionError(f"{name} não contém response/responses")
        return responses[0]["response"]

    def _extract_from_files(self):
        search_response = self._file_payload("search.json")
        catalog_response = self._file_payload("products_search.json")
        bulk_response = self._file_payload("items_bulk.json")
        currencies = self._file_payload("currencies.json")
        conversion = self._file_payload("currency_conversions.json")
        item_ids = [r["id"] for r in search_response.get("results", []) if r.get("id")]
        items = {
            str(entry["id"]): entry["body"]
            for entry in bulk_response
            if entry.get("status_code", entry.get("code")) == HTTP_OK
            and isinstance(entry.get("body"), dict)
        }
        product = self.products[0]
        return {
            "site_id": self.settings["api"]["site_id"],
            "source_currency": self.settings["currency"]["source_currency"],
            "target_currency": self.settings["currency"]["target_currency"],
            "currency_conversion": conversion,
            "currencies": currencies,
            "catalog_searches": [{
                **product,
                "catalog_products": catalog_response.get("results", []),
            }],
            "product_searches": [{**product, "item_ids": item_ids}],
            "items": items,
            "metadata": {"source_mode": "file", "is_synthetic": True},
        }

    def _extract_from_api(self):
        product_searches = []
        item_ids = []
        page_size = self.settings["extraction"]["page_size"]
        maximum = self.settings["extraction"]["max_records_per_product"]
        for product in self.products:
            found = []
            for offset in range(0, maximum, page_size):
                response = self.api.search_products(
                    self.settings["api"]["site_id"],
                    product["search_query"],
                    page_size,
                    offset,
                )
                results = response.get("results", [])
                found.extend(r["id"] for r in results if r.get("id"))
                if len(results) < page_size:
                    break
            found = list(dict.fromkeys(found))
            item_ids.extend(found)
            product_searches.append({**product, "item_ids": found})
        item_ids = list(dict.fromkeys(item_ids))
        items = {}
        batch_size = self.settings["api"]["items_bulk_size"]
        for start in range(0, len(item_ids), batch_size):
            for entry in self.api.get_items_bulk(item_ids[start:start + batch_size]):
                if entry.get("status_code", entry.get("code")) == HTTP_OK:
                    body = entry.get("body")
                    if isinstance(body, dict):
                        items[str(entry.get("id") or body.get("id"))] = body
        return {
            "site_id": self.settings["api"]["site_id"],
            "source_currency": self.settings["currency"]["source_currency"],
            "target_currency": self.settings["currency"]["target_currency"],
            "currency_conversion": self.api.get_currency_conversion(
                self.settings["currency"]["source_currency"],
                self.settings["currency"]["target_currency"],
            ),
            "currencies": self.api.get_currencies(),
            "catalog_searches": [],
            "product_searches": product_searches,
            "items": items,
            "metadata": {"source_mode": "api", "is_synthetic": False},
        }

    def extract(self):
        return self._extract_from_files() if self.mode == "file" else self._extract_from_api()

    def close(self):
        if self.api:
            self.api.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
