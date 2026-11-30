"""Transforma respostas brutas em uma tabela analítica por publicação."""

from datetime import datetime, timezone
import pandas as pd
from src.constants import NO_WARRANTY_VALUES, SALE_TERM_WARRANTY_TIME, SALE_TERM_WARRANTY_TYPE
from src.exceptions import DataTransformationError


class Transformer:
    def __init__(self, config_loader=None):
        self.job_run = datetime.now(timezone.utc).replace(microsecond=0)

    @staticmethod
    def _value(values, value_id):
        for value in values or []:
            if isinstance(value, dict) and value.get("id") == value_id:
                return value.get("value_name") or value.get("value_id")
        return None

    def transform(self, extracted):
        try:
            conversion = extracted["currency_conversion"]
            rate = float(conversion["rate"])
            searches = extracted.get("product_searches", [])
            match_by_item = {}
            for search in searches:
                for item_id in search.get("item_ids", []):
                    match_by_item.setdefault(item_id, search)
            rows = []
            for item_id, item in extracted.get("items", {}).items():
                if item.get("condition") != "new":
                    continue
                shipping = item.get("shipping") or {}
                terms = item.get("sale_terms") or []
                warranty_type = self._value(terms, SALE_TERM_WARRANTY_TYPE)
                warranty_time = self._value(terms, SALE_TERM_WARRANTY_TIME)
                warranty_text = str(item.get("warranty") or warranty_type or "").strip()
                has_warranty = bool(warranty_text) and warranty_text.lower() not in NO_WARRANTY_VALUES
                price = float(item["price"]) if item.get("price") is not None else None
                price_usd = price if item.get("currency_id") == "USD" else (
                    price * rate if price is not None and item.get("currency_id") == conversion.get("currency_base") else None
                )
                search = match_by_item.get(item_id, {})
                rows.append({
                    "JOB_RUN": self.job_run.replace(tzinfo=None),
                    "source_mode": extracted.get("metadata", {}).get("source_mode"),
                    "is_synthetic": extracted.get("metadata", {}).get("is_synthetic", False),
                    "site_id": extracted.get("site_id"),
                    "configured_product_id": search.get("product_id"),
                    "configured_product_line": search.get("product_line"),
                    "configured_product_variant": search.get("product_variant"),
                    "search_query": search.get("search_query"),
                    "item_id": item_id,
                    "title": item.get("title"),
                    "seller_id": item.get("seller_id"),
                    "condition": item.get("condition"),
                    "sold_quantity": item.get("sold_quantity"),
                    "price": price,
                    "currency_id": item.get("currency_id"),
                    "conversion_rate": rate,
                    "price_usd": price_usd,
                    "warranty_type": warranty_type,
                    "warranty_time": warranty_time,
                    "has_warranty": has_warranty,
                    "shipping_mode": shipping.get("mode"),
                    "logistic_type": shipping.get("logistic_type"),
                    "free_shipping": bool(shipping.get("free_shipping")),
                    "local_pick_up": bool(shipping.get("local_pick_up")),
                    "store_pick_up": bool(shipping.get("store_pick_up")),
                })
            return pd.DataFrame(rows)
        except (KeyError, TypeError, ValueError) as error:
            raise DataTransformationError("Falha ao transformar os dados") from error
