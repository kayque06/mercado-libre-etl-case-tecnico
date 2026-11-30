"""
Responsable de transformar y normalizar los datos extraídos
desde las APIs de Mercado Libre.

La transformación genera una fila única por publicación y ejecución.
Las búsquedas configuradas que encontraron la misma publicación se
conservan como arreglos para evitar duplicar físicamente el item.
"""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4
import unicodedata

import pandas as pd

from src.config_loader import ConfigLoader
from src.constants import (
    ATTRIBUTE_BRAND,
    ATTRIBUTE_COLOR,
    ATTRIBUTE_GRADING,
    ATTRIBUTE_GTIN,
    ATTRIBUTE_INTERNAL_MEMORY,
    ATTRIBUTE_IS_DUAL_SIM,
    ATTRIBUTE_ITEM_CONDITION,
    ATTRIBUTE_LINE,
    ATTRIBUTE_MODEL,
    ATTRIBUTE_MPN,
    ATTRIBUTE_RAM_MEMORY,
    ATTRIBUTE_SELLER_SKU,
    ITEM_CONDITION_NEW,
    NO_WARRANTY_VALUES,
    SALE_TERM_WARRANTY_TIME,
    SALE_TERM_WARRANTY_TYPE,
)
from src.exceptions import DataTransformationError
from src.logger import setup_logger


logger = setup_logger(__name__)


class Transformer:
    """
    Convierte la estructura consolidada del extractor en un DataFrame
    analítico preparado para la carga en BigQuery.
    """

    def __init__(
        self,
        config_loader: ConfigLoader | None = None,
        job_run_id: str | None = None,
        job_run: datetime | None = None,
    ) -> None:
        self.config_loader = config_loader or ConfigLoader()
        self.settings = self.config_loader.load_settings()

        self.extraction_settings = self.settings["extraction"]
        self.only_new_products = self.extraction_settings[
            "only_new_products"
        ]

        self.job_run_id = job_run_id or str(uuid4())
        self.job_run = job_run or datetime.now(timezone.utc)

        if self.job_run.tzinfo is None:
            self.job_run = self.job_run.replace(tzinfo=timezone.utc)

        self.snapshot_date = self.job_run.date()

    def transform(
        self,
        extracted_data: dict[str, Any],
    ) -> pd.DataFrame:
        """
        Transforma los datos consolidados en una fila por publicación.
        """

        logger.info(
            "Iniciando transformación. "
            f"Job run ID: {self.job_run_id}."
        )

        try:
            self._validate_extracted_data(extracted_data)

            items = extracted_data["items"]
            users = extracted_data["users"]
            product_matches = self._build_product_matches(
                extracted_data["product_searches"]
            )
            catalog_products = self._build_catalog_products(
                extracted_data["catalog_searches"]
            )
            conversion = self._parse_currency_conversion(
                extracted_data["currency_conversion"]
            )

            source_currency = extracted_data["source_currency"]
            target_currency = extracted_data["target_currency"]
            site_id = extracted_data["site_id"]

            transformed_rows: list[dict[str, Any]] = []

            for item_id, item in items.items():
                if not isinstance(item, dict):
                    logger.warning(
                        "Publicación omitida por estructura inválida. "
                        f"ID: {item_id}."
                    )
                    continue

                row = self._transform_item(
                    item_id=str(item_id),
                    item=item,
                    user=self._get_user_for_item(item, users),
                    matches=product_matches.get(str(item_id), []),
                    catalog_products=catalog_products,
                    site_id=site_id,
                    source_currency=source_currency,
                    target_currency=target_currency,
                    conversion=conversion,
                )

                if row is not None:
                    transformed_rows.append(row)

            dataframe = pd.DataFrame(
                transformed_rows,
                columns=self._output_columns(),
            )

            dataframe = self._normalize_dataframe_types(dataframe)

        except DataTransformationError:
            raise
        except Exception as error:
            raise DataTransformationError(
                "Ocurrió un error inesperado durante la transformación."
            ) from error

        logger.info(
            "Transformación finalizada. "
            f"Job run ID: {self.job_run_id}. "
            f"Registros transformados: {len(dataframe)}."
        )

        return dataframe

    @staticmethod
    def _validate_extracted_data(
        extracted_data: dict[str, Any],
    ) -> None:
        """
        Valida la estructura mínima recibida desde el extractor.
        """

        if not isinstance(extracted_data, dict):
            raise DataTransformationError(
                "Los datos de extracción deben ser un diccionario."
            )

        required_fields = {
            "site_id",
            "source_currency",
            "target_currency",
            "currency_conversion",
            "catalog_searches",
            "product_searches",
            "items",
            "users",
        }

        missing_fields = required_fields - extracted_data.keys()

        if missing_fields:
            formatted_fields = ", ".join(sorted(missing_fields))
            raise DataTransformationError(
                "Faltan campos obligatorios en la extracción: "
                f"{formatted_fields}"
            )

        if not isinstance(extracted_data["catalog_searches"], list):
            raise DataTransformationError(
                "catalog_searches debe ser una lista."
            )

        if not isinstance(extracted_data["product_searches"], list):
            raise DataTransformationError(
                "product_searches debe ser una lista."
            )

        if not isinstance(extracted_data["items"], dict):
            raise DataTransformationError(
                "items debe ser un diccionario."
            )

        if not isinstance(extracted_data["users"], dict):
            raise DataTransformationError(
                "users debe ser un diccionario."
            )

    @staticmethod
    def _build_product_matches(
        product_searches: list[dict[str, Any]],
    ) -> dict[str, list[dict[str, str]]]:
        """
        Relaciona cada item con todas las búsquedas que lo encontraron.
        """

        matches_by_item: dict[str, list[dict[str, str]]] = {}

        for product_search in product_searches:
            if not isinstance(product_search, dict):
                continue

            item_ids = product_search.get("item_ids", [])
            if not isinstance(item_ids, list):
                continue

            match = {
                "product_id": str(product_search.get("product_id", "")),
                "product_line": str(
                    product_search.get("product_line", "")
                ),
                "product_variant": str(
                    product_search.get("product_variant", "")
                ),
                "search_query": str(
                    product_search.get("search_query", "")
                ),
            }

            for item_id in item_ids:
                normalized_item_id = str(item_id).strip()
                if not normalized_item_id:
                    continue

                item_matches = matches_by_item.setdefault(
                    normalized_item_id,
                    [],
                )

                if match not in item_matches:
                    item_matches.append(match.copy())

        return matches_by_item

    @staticmethod
    def _build_catalog_products(
        catalog_searches: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Consolida productos oficiales encontrados en el catálogo.
        """

        catalog_products: list[dict[str, Any]] = []
        seen_product_ids: set[str] = set()

        for catalog_search in catalog_searches:
            if not isinstance(catalog_search, dict):
                continue

            configured_product_id = str(
                catalog_search.get("product_id", "")
            ).strip()
            products = catalog_search.get("catalog_products", [])

            if not isinstance(products, list):
                continue

            for product in products:
                if not isinstance(product, dict):
                    continue

                product_id = str(product.get("id", "")).strip()
                if not product_id or product_id in seen_product_ids:
                    continue

                seen_product_ids.add(product_id)
                normalized_product = dict(product)
                normalized_product["id"] = product_id
                normalized_product["configured_product_id"] = (
                    configured_product_id
                )
                catalog_products.append(normalized_product)

        return catalog_products

    @classmethod
    def _match_catalog_product(
        cls,
        item: dict[str, Any],
        catalog_products: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Relaciona un anuncio con el catálogo por identificador exacto,
        GTIN o marca y modelo normalizados.
        """

        item_attributes = cls._list_of_dicts(item.get("attributes"))
        item_catalog_id = str(item.get("catalog_product_id") or "").strip()
        item_gtin = cls._normalize_text(
            cls._get_structured_value(item_attributes, ATTRIBUTE_GTIN)
        )
        item_brand = cls._normalize_text(
            cls._get_structured_value(item_attributes, ATTRIBUTE_BRAND)
        )
        item_model = cls._normalize_text(
            cls._get_structured_value(item_attributes, ATTRIBUTE_MODEL)
        )

        candidates: list[tuple[str, dict[str, Any]]] = []

        for product in catalog_products:
            product_id = str(product.get("id") or "").strip()
            product_attributes = cls._list_of_dicts(
                product.get("attributes")
            )
            product_gtin = cls._normalize_text(
                cls._get_structured_value(product_attributes, ATTRIBUTE_GTIN)
            )
            product_brand = cls._normalize_text(
                cls._get_structured_value(product_attributes, ATTRIBUTE_BRAND)
            )
            product_model = cls._normalize_text(
                cls._get_structured_value(product_attributes, ATTRIBUTE_MODEL)
            )

            if item_catalog_id and product_id == item_catalog_id:
                candidates.append(("catalog_product_id", product))
            elif item_gtin and product_gtin == item_gtin:
                candidates.append(("gtin", product))
            elif (
                item_brand
                and item_model
                and product_brand == item_brand
                and product_model == item_model
            ):
                candidates.append(("brand_model", product))

        if not candidates:
            return {
                "found": False,
                "method": None,
                "count": 0,
                "product": {},
            }

        method_priority = {
            "catalog_product_id": 0,
            "gtin": 1,
            "brand_model": 2,
        }
        candidates.sort(key=lambda entry: method_priority[entry[0]])

        return {
            "found": True,
            "method": candidates[0][0],
            "count": len(candidates),
            "product": candidates[0][1],
        }

    @staticmethod
    def _parse_currency_conversion(
        currency_conversion: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Valida y normaliza la respuesta de conversión monetaria.
        """

        if not isinstance(currency_conversion, dict):
            raise DataTransformationError(
                "La conversión monetaria debe ser un diccionario."
            )

        rate = Transformer._to_float(currency_conversion.get("rate"))

        if rate is None or rate <= 0:
            raise DataTransformationError(
                "La tasa de conversión monetaria no es válida."
            )

        return {
            "currency_base": currency_conversion.get("currency_base"),
            "currency_quote": currency_conversion.get("currency_quote"),
            "rate": rate,
            "creation_date": Transformer._to_datetime(
                currency_conversion.get("creation_date")
            ),
        }

    def _transform_item(
        self,
        item_id: str,
        item: dict[str, Any],
        user: dict[str, Any],
        matches: list[dict[str, str]],
        catalog_products: list[dict[str, Any]],
        site_id: str,
        source_currency: str,
        target_currency: str,
        conversion: dict[str, Any],
    ) -> dict[str, Any] | None:
        """
        Transforma una publicación individual.
        """

        attributes = self._list_of_dicts(item.get("attributes"))
        sale_terms = self._list_of_dicts(item.get("sale_terms"))
        shipping = self._dictionary(item.get("shipping"))
        seller_address = self._dictionary(item.get("seller_address"))

        detected_condition = (
            self._get_structured_value(
                attributes,
                ATTRIBUTE_ITEM_CONDITION,
            )
            or item.get("condition")
        )

        if (
            self.only_new_products
            and detected_condition != ITEM_CONDITION_NEW
        ):
            logger.info(
                "Publicación omitida por condición. "
                f"ID: {item_id}. "
                f"Condición: {detected_condition}."
            )
            return None

        seller_id = self._get_seller_id(item)
        price = self._to_float(item.get("price"))
        currency_id = item.get("currency_id")

        price_usd = self._calculate_target_price(
            price=price,
            currency_id=currency_id,
            source_currency=source_currency,
            target_currency=target_currency,
            conversion_rate=conversion["rate"],
        )

        warranty_type = self._get_structured_value(
            sale_terms,
            SALE_TERM_WARRANTY_TYPE,
        )
        warranty_time = self._get_structured_value(
            sale_terms,
            SALE_TERM_WARRANTY_TIME,
        )

        if warranty_type is None:
            warranty_type = item.get("warranty")

        has_warranty = self._has_warranty(
            warranty_type=warranty_type,
            warranty_time=warranty_time,
        )

        matches = self._normalize_matches(matches)
        primary_match = matches[0] if matches else {}

        item_tags = self._string_list(item.get("tags"))
        shipping_tags = self._string_list(shipping.get("tags"))
        sub_status = self._string_list(item.get("sub_status"))

        seller_reputation = self._dictionary(
            user.get("seller_reputation")
        )
        seller_transactions = self._dictionary(
            seller_reputation.get("transactions")
        )

        catalog_match = self._match_catalog_product(
            item=item,
            catalog_products=catalog_products,
        )
        catalog_product = self._dictionary(
            catalog_match["product"]
        )
        catalog_attributes = self._list_of_dicts(
            catalog_product.get("attributes")
        )

        return {
            "job_run_id": self.job_run_id,
            "job_run": self.job_run,
            "snapshot_date": self.snapshot_date,
            "load_timestamp": datetime.now(timezone.utc),
            "site_id": site_id,
            "configured_product_id": primary_match.get("product_id"),
            "configured_product_line": primary_match.get("product_line"),
            "configured_product_variant": primary_match.get(
                "product_variant"
            ),
            "search_query": primary_match.get("search_query"),
            "matched_product_ids": self._match_values(
                matches,
                "product_id",
            ),
            "matched_product_lines": self._match_values(
                matches,
                "product_line",
            ),
            "matched_product_variants": self._match_values(
                matches,
                "product_variant",
            ),
            "matched_search_queries": self._match_values(
                matches,
                "search_query",
            ),
            "search_match_count": len(matches),
            "item_id": item.get("id") or item_id,
            "parent_item_id": item.get("parent_item_id"),
            "title": item.get("title"),
            "permalink": item.get("permalink"),
            "category_id": item.get("category_id"),
            "domain_id": item.get("domain_id"),
            "listing_type_id": item.get("listing_type_id"),
            "catalog_product_id": item.get("catalog_product_id"),
            "catalog_match_found": catalog_match["found"],
            "catalog_match_method": catalog_match["method"],
            "catalog_match_count": catalog_match["count"],
            "catalog_search_product_id": catalog_product.get("id"),
            "catalog_search_product_name": catalog_product.get("name"),
            "catalog_search_status": catalog_product.get("status"),
            "catalog_search_domain_id": catalog_product.get("domain_id"),
            "catalog_detected_brand": self._get_structured_value(
                catalog_attributes, ATTRIBUTE_BRAND
            ),
            "catalog_detected_line": self._get_structured_value(
                catalog_attributes, ATTRIBUTE_LINE
            ),
            "catalog_detected_model": self._get_structured_value(
                catalog_attributes, ATTRIBUTE_MODEL
            ),
            "catalog_gtin": self._get_structured_value(
                catalog_attributes, ATTRIBUTE_GTIN
            ),
            "catalog_listing": self._to_bool(item.get("catalog_listing")),
            "user_product_id": item.get("user_product_id"),
            "family_id": item.get("family_id"),
            "family_name": item.get("family_name"),
            "item_status": item.get("status"),
            "item_sub_status": sub_status,
            "item_tags": item_tags,
            "variation_count": len(
                item.get("variations", [])
                if isinstance(item.get("variations"), list)
                else []
            ),
            "detected_brand": self._get_structured_value(
                attributes,
                ATTRIBUTE_BRAND,
            ),
            "detected_line": self._get_structured_value(
                attributes,
                ATTRIBUTE_LINE,
            ),
            "detected_model": self._get_structured_value(
                attributes,
                ATTRIBUTE_MODEL,
            ),
            "item_condition": detected_condition,
            "grading": self._get_structured_value(
                attributes,
                ATTRIBUTE_GRADING,
            ),
            "gtin": self._get_structured_value(
                attributes,
                ATTRIBUTE_GTIN,
            ),
            "mpn": self._get_structured_value(
                attributes,
                ATTRIBUTE_MPN,
            ),
            "seller_sku": self._get_structured_value(
                attributes,
                ATTRIBUTE_SELLER_SKU,
            ),
            "internal_memory": self._get_structured_value(
                attributes,
                ATTRIBUTE_INTERNAL_MEMORY,
            ),
            "ram_memory": self._get_structured_value(
                attributes,
                ATTRIBUTE_RAM_MEMORY,
            ),
            "color": self._get_structured_value(
                attributes,
                ATTRIBUTE_COLOR,
            ),
            "is_dual_sim": self._to_bool(
                self._get_structured_value(
                    attributes,
                    ATTRIBUTE_IS_DUAL_SIM,
                )
            ),
            "seller_id": self._to_int(seller_id),
            "seller_nickname": user.get("nickname"),
            "seller_reputation_level": seller_reputation.get("level_id"),
            "seller_power_status": seller_reputation.get(
                "power_seller_status"
            ),
            "seller_transactions_total": self._to_int(
                seller_transactions.get("total")
            ),
            "seller_transactions_completed": self._to_int(
                seller_transactions.get("completed")
            ),
            "seller_transactions_canceled": self._to_int(
                seller_transactions.get("canceled")
            ),
            "seller_city": self._nested_name(seller_address, "city"),
            "seller_state": self._nested_name(seller_address, "state"),
            "seller_country": self._nested_name(
                seller_address,
                "country",
            ),
            "price": price,
            "base_price": self._to_float(item.get("base_price")),
            "original_price": self._to_float(item.get("original_price")),
            "currency_id": currency_id,
            "price_usd": price_usd,
            "conversion_rate": conversion["rate"],
            "conversion_created_at": conversion["creation_date"],
            "warranty_type": warranty_type,
            "warranty_time": warranty_time,
            "has_warranty": has_warranty,
            "shipping_mode": shipping.get("mode"),
            "logistic_type": shipping.get("logistic_type"),
            "free_shipping": self._to_bool(shipping.get("free_shipping")),
            "local_pick_up": self._to_bool(shipping.get("local_pick_up")),
            "store_pick_up": self._to_bool(shipping.get("store_pick_up")),
            "shipping_tags": shipping_tags,
            "sold_quantity": self._to_int(item.get("sold_quantity")),
            "start_time": self._to_datetime(item.get("start_time")),
            "stop_time": self._to_datetime(item.get("stop_time")),
            "end_time": self._to_datetime(item.get("end_time")),
            "expiration_time": self._to_datetime(
                item.get("expiration_time")
            ),
            "date_created": self._to_datetime(item.get("date_created")),
            "last_updated": self._to_datetime(item.get("last_updated")),
        }

    @staticmethod
    def _get_user_for_item(
        item: dict[str, Any],
        users: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Localiza el vendedor asociado con una publicación.
        """

        seller_id = Transformer._get_seller_id(item)
        if seller_id is None:
            return {}

        user = users.get(str(seller_id), {})
        return user if isinstance(user, dict) else {}

    @staticmethod
    def _get_seller_id(item: dict[str, Any]) -> Any:
        """
        Obtiene el identificador del vendedor en formatos nuevos o legados.
        """

        seller_id = item.get("seller_id")
        if seller_id is not None:
            return seller_id

        seller = item.get("seller")
        if isinstance(seller, dict):
            return seller.get("id")

        return None

    @staticmethod
    def _get_structured_value(
        values: list[dict[str, Any]],
        value_id: str,
    ) -> Any:
        """
        Obtiene value_name o value_struct de atributos y términos.
        """

        for value in values:
            if value.get("id") != value_id:
                continue

            value_name = value.get("value_name")
            if value_name is not None:
                return value_name

            value_struct = value.get("value_struct")
            if isinstance(value_struct, dict):
                number = value_struct.get("number")
                unit = value_struct.get("unit")

                if number is not None and unit:
                    return f"{number} {unit}"

                if number is not None:
                    return number

            values_collection = value.get("values")
            if isinstance(values_collection, list) and values_collection:
                first_value = values_collection[0]
                if isinstance(first_value, dict):
                    return first_value.get("name") or first_value.get("id")

            return value.get("value_id")

        return None

    @staticmethod
    def _calculate_target_price(
        price: float | None,
        currency_id: Any,
        source_currency: str,
        target_currency: str,
        conversion_rate: float,
    ) -> float | None:
        """
        Convierte el precio únicamente cuando la moneda es compatible.
        """

        if price is None or not isinstance(currency_id, str):
            return None

        normalized_currency = currency_id.upper()

        if normalized_currency == target_currency.upper():
            return price

        if normalized_currency == source_currency.upper():
            return price * conversion_rate

        return None

    @staticmethod
    def _has_warranty(
        warranty_type: Any,
        warranty_time: Any,
    ) -> bool:
        """
        Indica si la publicación declara una garantía válida.
        """

        if warranty_type is None and warranty_time is None:
            return False

        normalized_type = Transformer._normalize_text(warranty_type)
        normalized_no_warranty_values = {
            Transformer._normalize_text(value)
            for value in NO_WARRANTY_VALUES
        }

        if normalized_type in normalized_no_warranty_values:
            return False

        return True

    @staticmethod
    def _normalize_text(value: Any) -> str:
        """
        Normaliza texto para comparaciones independientes de acentos.
        """

        if value is None:
            return ""

        normalized = unicodedata.normalize(
            "NFKD",
            str(value).strip().lower(),
        )

        return "".join(
            character
            for character in normalized
            if not unicodedata.combining(character)
        )

    @staticmethod
    def _normalize_matches(
        matches: list[dict[str, str]],
    ) -> list[dict[str, str]]:
        """
        Elimina asociaciones vacías o duplicadas preservando el orden.
        """

        normalized_matches: list[dict[str, str]] = []
        seen_matches: set[tuple[str, str, str, str]] = set()

        for match in matches:
            normalized_match = {
                "product_id": str(match.get("product_id", "")).strip(),
                "product_line": str(
                    match.get("product_line", "")
                ).strip(),
                "product_variant": str(
                    match.get("product_variant", "")
                ).strip(),
                "search_query": str(
                    match.get("search_query", "")
                ).strip(),
            }

            match_key = (
                normalized_match["product_id"],
                normalized_match["product_line"],
                normalized_match["product_variant"],
                normalized_match["search_query"],
            )

            if not any(match_key) or match_key in seen_matches:
                continue

            seen_matches.add(match_key)
            normalized_matches.append(normalized_match)

        return normalized_matches

    @staticmethod
    def _match_values(
        matches: list[dict[str, str]],
        field_name: str,
    ) -> list[str]:
        """
        Retorna valores únicos de una dimensión configurada.
        """

        values: list[str] = []
        seen_values: set[str] = set()

        for match in matches:
            value = match.get(field_name, "").strip()
            if not value or value in seen_values:
                continue

            seen_values.add(value)
            values.append(value)

        return values

    @staticmethod
    def _dictionary(value: Any) -> dict[str, Any]:
        """
        Retorna un diccionario seguro.
        """

        return value if isinstance(value, dict) else {}

    @staticmethod
    def _list_of_dicts(value: Any) -> list[dict[str, Any]]:
        """
        Retorna solamente diccionarios de una lista externa.
        """

        if not isinstance(value, list):
            return []

        return [entry for entry in value if isinstance(entry, dict)]

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        """
        Normaliza un valor externo como lista de strings únicas.
        """

        if value is None:
            return []

        values = value if isinstance(value, list) else [value]
        normalized_values: list[str] = []
        seen_values: set[str] = set()

        for entry in values:
            normalized_entry = str(entry).strip()
            if not normalized_entry or normalized_entry in seen_values:
                continue

            seen_values.add(normalized_entry)
            normalized_values.append(normalized_entry)

        return normalized_values

    @staticmethod
    def _nested_name(
        container: dict[str, Any],
        field_name: str,
    ) -> Any:
        """
        Obtiene el nombre de una estructura anidada de ubicación.
        """

        value = container.get(field_name)
        if isinstance(value, dict):
            return value.get("name")

        return value

    @staticmethod
    def _to_float(value: Any) -> float | None:
        """
        Convierte un valor numérico externo a float.
        """

        if value is None or isinstance(value, bool):
            return None

        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_int(value: Any) -> int | None:
        """
        Convierte un valor numérico externo a entero.
        """

        if value is None or isinstance(value, bool):
            return None

        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_bool(value: Any) -> bool | None:
        """
        Convierte valores booleanos frecuentes sin asumir valores inválidos.
        """

        if value is None:
            return None

        if isinstance(value, bool):
            return value

        if isinstance(value, (int, float)):
            if value == 1:
                return True
            if value == 0:
                return False
            return None

        normalized_value = Transformer._normalize_text(value)

        if normalized_value in {"true", "yes", "si", "1"}:
            return True

        if normalized_value in {"false", "no", "0"}:
            return False

        return None

    @staticmethod
    def _to_datetime(value: Any) -> datetime | None:
        """
        Convierte fechas ISO externas a datetime UTC.
        """

        if value is None or value == "":
            return None

        try:
            timestamp = pd.to_datetime(
                value,
                utc=True,
                errors="raise",
            )
        except (TypeError, ValueError):
            return None

        if pd.isna(timestamp):
            return None

        return timestamp.to_pydatetime()

    @staticmethod
    def _output_columns() -> list[str]:
        """
        Define el orden estable de columnas del DataFrame.
        """

        return [
            "job_run_id",
            "job_run",
            "snapshot_date",
            "load_timestamp",
            "site_id",
            "configured_product_id",
            "configured_product_line",
            "configured_product_variant",
            "search_query",
            "matched_product_ids",
            "matched_product_lines",
            "matched_product_variants",
            "matched_search_queries",
            "search_match_count",
            "item_id",
            "parent_item_id",
            "title",
            "permalink",
            "category_id",
            "domain_id",
            "listing_type_id",
            "catalog_product_id",
            "catalog_match_found",
            "catalog_match_method",
            "catalog_match_count",
            "catalog_search_product_id",
            "catalog_search_product_name",
            "catalog_search_status",
            "catalog_search_domain_id",
            "catalog_detected_brand",
            "catalog_detected_line",
            "catalog_detected_model",
            "catalog_gtin",
            "catalog_listing",
            "user_product_id",
            "family_id",
            "family_name",
            "item_status",
            "item_sub_status",
            "item_tags",
            "variation_count",
            "detected_brand",
            "detected_line",
            "detected_model",
            "item_condition",
            "grading",
            "gtin",
            "mpn",
            "seller_sku",
            "internal_memory",
            "ram_memory",
            "color",
            "is_dual_sim",
            "seller_id",
            "seller_nickname",
            "seller_reputation_level",
            "seller_power_status",
            "seller_transactions_total",
            "seller_transactions_completed",
            "seller_transactions_canceled",
            "seller_city",
            "seller_state",
            "seller_country",
            "price",
            "base_price",
            "original_price",
            "currency_id",
            "price_usd",
            "conversion_rate",
            "conversion_created_at",
            "warranty_type",
            "warranty_time",
            "has_warranty",
            "shipping_mode",
            "logistic_type",
            "free_shipping",
            "local_pick_up",
            "store_pick_up",
            "shipping_tags",
            "sold_quantity",
            "start_time",
            "stop_time",
            "end_time",
            "expiration_time",
            "date_created",
            "last_updated",
        ]

    @staticmethod
    def _normalize_dataframe_types(
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Normaliza tipos escalares sin modificar columnas repetidas.
        """

        if dataframe.empty:
            return dataframe

        integer_columns = [
            "search_match_count",
            "catalog_match_count",
            "variation_count",
            "seller_id",
            "seller_transactions_total",
            "seller_transactions_completed",
            "seller_transactions_canceled",
            "sold_quantity",
        ]

        boolean_columns = [
            "catalog_match_found",
            "catalog_listing",
            "is_dual_sim",
            "has_warranty",
            "free_shipping",
            "local_pick_up",
            "store_pick_up",
        ]

        for column in integer_columns:
            dataframe[column] = pd.array(
                dataframe[column],
                dtype="Int64",
            )

        for column in boolean_columns:
            dataframe[column] = pd.array(
                dataframe[column],
                dtype="boolean",
            )

        return dataframe
