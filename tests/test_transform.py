"""
Pruebas automatizadas para la transformación de datos.

Las pruebas utilizan estructuras controladas y no realizan
solicitudes reales a servicios externos.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src.exceptions import DataTransformationError
from src.transform import Transformer


@pytest.fixture
def settings() -> dict:
    """
    Retorna configuraciones controladas para las pruebas.
    """

    return {
        "api": {
            "site_id": "MLA",
            "timeout_seconds": 30,
            "max_retries": 3,
            "backoff_factor": 2,
            "items_bulk_size": 20,
            "users_bulk_size": 20,
        },
        "extraction": {
            "page_size": 50,
            "max_records_per_product": 500,
            "catalog_page_size": 10,
            "max_catalog_records_per_product": 20,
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


@pytest.fixture
def mock_config_loader(settings: dict) -> MagicMock:
    """
    Crea un cargador de configuraciones simulado.
    """

    config_loader = MagicMock()
    config_loader.load_settings.return_value = settings

    return config_loader


@pytest.fixture
def fixed_job_run() -> datetime:
    """
    Retorna una fecha UTC estable para las pruebas.
    """

    return datetime(
        2026,
        11,
        28,
        12,
        30,
        0,
        tzinfo=timezone.utc,
    )


@pytest.fixture
def transformer(
    mock_config_loader: MagicMock,
    fixed_job_run: datetime,
) -> Transformer:
    """
    Crea un transformador con valores deterministas.
    """

    return Transformer(
        config_loader=mock_config_loader,
        job_run_id="job-test-001",
        job_run=fixed_job_run,
    )


@pytest.fixture
def extracted_data() -> dict:
    """
    Retorna una extracción completa con una publicación nueva.
    """

    return {
        "site_id": "MLA",
        "source_currency": "ARS",
        "target_currency": "USD",
        "currency_conversion": {
            "currency_base": "ARS",
            "currency_quote": "USD",
            "rate": 0.001,
            "creation_date": "2026-11-28T10:00:00Z",
        },
        "catalog_searches": [
            {
                "product_id": "SGS24ULTRA",
                "product_line": "Samsung Galaxy S24",
                "product_variant": "Samsung Galaxy S24 Ultra",
                "search_query": "Samsung Galaxy S24 Ultra",
                "records_found": 1,
                "catalog_products": [
                    {
                        "id": "MLA-CATALOG-100",
                        "name": "Samsung Galaxy S24 Ultra 256 GB",
                        "status": "active",
                        "domain_id": "MLA-CELLPHONES",
                        "attributes": [
                            {"id": "BRAND", "value_name": "Samsung"},
                            {"id": "LINE", "value_name": "Galaxy S"},
                            {"id": "MODEL", "value_name": "Galaxy S24 Ultra"},
                            {"id": "GTIN", "value_name": "7891234567890"},
                        ],
                    }
                ],
            }
        ],
        "product_searches": [
            {
                "product_id": "SGS24",
                "product_line": "Samsung Galaxy S24",
                "product_variant": "Samsung Galaxy S24",
                "search_query": "Samsung Galaxy S24",
                "item_ids": [
                    "MLA100",
                ],
                "records_found": 1,
            },
            {
                "product_id": "SGS24ULTRA",
                "product_line": "Samsung Galaxy S24",
                "product_variant": "Samsung Galaxy S24 Ultra",
                "search_query": "Samsung Galaxy S24 Ultra",
                "item_ids": [
                    "MLA100",
                ],
                "records_found": 1,
            },
        ],
        "items": {
            "MLA100": {
                "id": "MLA100",
                "parent_item_id": "MLA050",
                "title": "Samsung Galaxy S24 Ultra 256 GB",
                "permalink": "https://example.test/MLA100",
                "category_id": "MLA1055",
                "domain_id": "MLA-CELLPHONES",
                "listing_type_id": "gold_special",
                "catalog_product_id": "MLA-CATALOG-100",
                "catalog_listing": True,
                "user_product_id": "MLAU100",
                "family_id": "FAMILY100",
                "family_name": "Samsung Galaxy S24",
                "status": "active",
                "sub_status": [
                    "published",
                ],
                "tags": [
                    "catalog_listing_eligible",
                ],
                "variations": [
                    {
                        "id": 1,
                    },
                    {
                        "id": 2,
                    },
                ],
                "attributes": [
                    {
                        "id": "BRAND",
                        "value_name": "Samsung",
                    },
                    {
                        "id": "LINE",
                        "value_name": "Galaxy S",
                    },
                    {
                        "id": "MODEL",
                        "value_name": "Galaxy S24 Ultra",
                    },
                    {
                        "id": "ITEM_CONDITION",
                        "value_name": "new",
                    },
                    {
                        "id": "GTIN",
                        "value_name": "7891234567890",
                    },
                    {
                        "id": "MPN",
                        "value_name": "SM-S928B",
                    },
                    {
                        "id": "SELLER_SKU",
                        "value_name": "SKU-S24U",
                    },
                    {
                        "id": "INTERNAL_MEMORY",
                        "value_name": "256 GB",
                    },
                    {
                        "id": "RAM_MEMORY",
                        "value_name": "12 GB",
                    },
                    {
                        "id": "COLOR",
                        "value_name": "Negro",
                    },
                    {
                        "id": "IS_DUAL_SIM",
                        "value_name": "Sí",
                    },
                ],
                "seller_id": 10,
                "seller_address": {
                    "city": {
                        "name": "Buenos Aires",
                    },
                    "state": {
                        "name": "Capital Federal",
                    },
                    "country": {
                        "name": "Argentina",
                    },
                },
                "price": 1000000,
                "base_price": 1100000,
                "original_price": 1200000,
                "currency_id": "ARS",
                "sale_terms": [
                    {
                        "id": "WARRANTY_TYPE",
                        "value_name": "Garantía del vendedor",
                    },
                    {
                        "id": "WARRANTY_TIME",
                        "value_struct": {
                            "number": 12,
                            "unit": "meses",
                        },
                    },
                ],
                "shipping": {
                    "mode": "me2",
                    "logistic_type": "fulfillment",
                    "free_shipping": True,
                    "local_pick_up": False,
                    "store_pick_up": False,
                    "tags": [
                        "mandatory_free_shipping",
                    ],
                },
                "sold_quantity": 25,
                "start_time": "2026-11-20T10:00:00Z",
                "stop_time": None,
                "end_time": "2027-01-20T10:00:00Z",
                "expiration_time": "2027-01-15T10:00:00Z",
                "date_created": "2026-11-20T10:00:00Z",
                "last_updated": "2026-11-28T09:00:00Z",
            }
        },
        "users": {
            "10": {
                "id": 10,
                "nickname": "VENDEDOR_10",
                "seller_reputation": {
                    "level_id": "5_green",
                    "power_seller_status": "platinum",
                    "transactions": {
                        "total": 1000,
                        "completed": 950,
                        "canceled": 50,
                    },
                },
            }
        },
    }


def test_transform_creates_one_row_per_item(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica la granularidad única por publicación.
    """

    dataframe = transformer.transform(extracted_data)

    assert len(dataframe) == 1
    assert dataframe.iloc[0]["item_id"] == "MLA100"
    assert dataframe["item_id"].is_unique


def test_transform_creates_audit_fields(
    transformer: Transformer,
    extracted_data: dict,
    fixed_job_run: datetime,
) -> None:
    """
    Verifica los campos de auditoría del snapshot.
    """

    dataframe = transformer.transform(extracted_data)
    row = dataframe.iloc[0]

    assert row["job_run_id"] == "job-test-001"
    assert row["job_run"] == fixed_job_run
    assert row["snapshot_date"] == fixed_job_run.date()
    assert row["load_timestamp"].tzinfo is not None


def test_transform_preserves_all_search_matches(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que un item encontrado por varias búsquedas no se duplique.
    """

    dataframe = transformer.transform(extracted_data)
    row = dataframe.iloc[0]

    assert row["configured_product_id"] == "SGS24"
    assert row["configured_product_line"] == "Samsung Galaxy S24"
    assert row["configured_product_variant"] == "Samsung Galaxy S24"
    assert row["search_query"] == "Samsung Galaxy S24"
    assert row["matched_product_ids"] == [
        "SGS24",
        "SGS24ULTRA",
    ]
    assert row["matched_product_variants"] == [
        "Samsung Galaxy S24",
        "Samsung Galaxy S24 Ultra",
    ]
    assert row["search_match_count"] == 2


def test_transform_extracts_product_attributes(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica la extracción de atributos técnicos del producto.
    """

    row = transformer.transform(extracted_data).iloc[0]

    assert row["detected_brand"] == "Samsung"
    assert row["detected_line"] == "Galaxy S"
    assert row["detected_model"] == "Galaxy S24 Ultra"
    assert row["item_condition"] == "new"
    assert row["gtin"] == "7891234567890"
    assert row["mpn"] == "SM-S928B"
    assert row["seller_sku"] == "SKU-S24U"
    assert row["internal_memory"] == "256 GB"
    assert row["ram_memory"] == "12 GB"
    assert row["color"] == "Negro"
    assert bool(row["is_dual_sim"]) is True


def test_transform_matches_official_catalog_product(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica la asociación exacta con el producto oficial.
    """

    row = transformer.transform(extracted_data).iloc[0]

    assert bool(row["catalog_match_found"]) is True
    assert row["catalog_match_method"] == "catalog_product_id"
    assert row["catalog_match_count"] == 1
    assert row["catalog_search_product_id"] == "MLA-CATALOG-100"
    assert row["catalog_search_product_name"] == (
        "Samsung Galaxy S24 Ultra 256 GB"
    )
    assert row["catalog_search_status"] == "active"
    assert row["catalog_search_domain_id"] == "MLA-CELLPHONES"
    assert row["catalog_detected_brand"] == "Samsung"
    assert row["catalog_detected_line"] == "Galaxy S"
    assert row["catalog_detected_model"] == "Galaxy S24 Ultra"
    assert row["catalog_gtin"] == "7891234567890"


def test_transform_preserves_item_without_catalog_match(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que la ausencia de catálogo no elimine el anuncio.
    """

    extracted_data["catalog_searches"] = []
    row = transformer.transform(extracted_data).iloc[0]

    assert row["item_id"] == "MLA100"
    assert bool(row["catalog_match_found"]) is False
    assert row["catalog_match_count"] == 0
    assert pd.isna(row["catalog_search_product_id"])


def test_transform_associates_seller_and_reputation(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica el enriquecimiento con datos del vendedor.
    """

    row = transformer.transform(extracted_data).iloc[0]

    assert row["seller_id"] == 10
    assert row["seller_nickname"] == "VENDEDOR_10"
    assert row["seller_reputation_level"] == "5_green"
    assert row["seller_power_status"] == "platinum"
    assert row["seller_transactions_total"] == 1000
    assert row["seller_transactions_completed"] == 950
    assert row["seller_transactions_canceled"] == 50
    assert row["seller_city"] == "Buenos Aires"
    assert row["seller_state"] == "Capital Federal"
    assert row["seller_country"] == "Argentina"


def test_transform_converts_ars_price_to_usd(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica la conversión del precio desde ARS hacia USD.
    """

    row = transformer.transform(extracted_data).iloc[0]

    assert row["price"] == 1000000.0
    assert row["currency_id"] == "ARS"
    assert row["conversion_rate"] == 0.001
    assert row["price_usd"] == 1000.0
    assert row["conversion_created_at"].tzinfo is not None


def test_target_currency_price_is_not_converted(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que un precio ya expresado en USD no sea reconvertido.
    """

    extracted_data["items"]["MLA100"]["price"] = 999.99
    extracted_data["items"]["MLA100"]["currency_id"] = "USD"

    row = transformer.transform(extracted_data).iloc[0]

    assert row["price_usd"] == 999.99


def test_unsupported_currency_returns_null_target_price(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que una moneda no configurada no sea convertida.
    """

    extracted_data["items"]["MLA100"]["currency_id"] = "BRL"

    row = transformer.transform(extracted_data).iloc[0]

    assert pd.isna(row["price_usd"])


def test_transform_extracts_warranty_and_shipping(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica la garantía y la configuración logística.
    """

    row = transformer.transform(extracted_data).iloc[0]

    assert row["warranty_type"] == "Garantía del vendedor"
    assert row["warranty_time"] == "12 meses"
    assert bool(row["has_warranty"]) is True
    assert row["shipping_mode"] == "me2"
    assert row["logistic_type"] == "fulfillment"
    assert bool(row["free_shipping"]) is True
    assert bool(row["local_pick_up"]) is False
    assert bool(row["store_pick_up"]) is False
    assert row["shipping_tags"] == [
        "mandatory_free_shipping",
    ]


def test_no_warranty_value_returns_false(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que las expresiones sin garantía no generen falso positivo.
    """

    extracted_data["items"]["MLA100"]["sale_terms"] = [
        {
            "id": "WARRANTY_TYPE",
            "value_name": "Sin garantía",
        }
    ]

    row = transformer.transform(extracted_data).iloc[0]

    assert bool(row["has_warranty"]) is False


def test_only_new_products_filters_used_item(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica el filtro configurado para publicaciones nuevas.
    """

    attributes = extracted_data["items"]["MLA100"]["attributes"]

    for attribute in attributes:
        if attribute.get("id") == "ITEM_CONDITION":
            attribute["value_name"] = "used"

    dataframe = transformer.transform(extracted_data)

    assert dataframe.empty
    assert list(dataframe.columns) == transformer._output_columns()


def test_condition_falls_back_to_legacy_field(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica compatibilidad con el campo condition legado.
    """

    item = extracted_data["items"]["MLA100"]
    item["attributes"] = [
        attribute
        for attribute in item["attributes"]
        if attribute.get("id") != "ITEM_CONDITION"
    ]
    item["condition"] = "new"

    row = transformer.transform(extracted_data).iloc[0]

    assert row["item_condition"] == "new"


def test_transform_preserves_lifecycle_fields(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica los campos de ciclo de vida de la publicación.
    """

    row = transformer.transform(extracted_data).iloc[0]

    assert row["parent_item_id"] == "MLA050"
    assert row["item_status"] == "active"
    assert row["item_sub_status"] == ["published"]
    assert row["item_tags"] == ["catalog_listing_eligible"]
    assert row["variation_count"] == 2
    assert row["start_time"].tzinfo is not None
    assert pd.isna(row["stop_time"])
    assert row["date_created"].tzinfo is not None
    assert row["last_updated"].tzinfo is not None


def test_transform_normalizes_dataframe_types(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica los tipos anulables preparados para BigQuery.
    """

    dataframe = transformer.transform(extracted_data)

    assert str(dataframe["seller_id"].dtype) == "Int64"
    assert str(dataframe["sold_quantity"].dtype) == "Int64"
    assert str(dataframe["search_match_count"].dtype) == "Int64"
    assert str(dataframe["catalog_match_count"].dtype) == "Int64"
    assert str(dataframe["catalog_match_found"].dtype) == "boolean"
    assert str(dataframe["has_warranty"].dtype) == "boolean"
    assert str(dataframe["free_shipping"].dtype) == "boolean"


def test_invalid_conversion_rate_raises_error(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica el rechazo de una tasa monetaria inválida.
    """

    extracted_data["currency_conversion"]["rate"] = 0

    with pytest.raises(
        DataTransformationError,
        match="tasa de conversión monetaria",
    ):
        transformer.transform(extracted_data)


@pytest.mark.parametrize(
    "missing_field",
    [
        "site_id",
        "currency_conversion",
        "catalog_searches",
        "product_searches",
        "items",
        "users",
    ],
)
def test_missing_extraction_field_raises_error(
    transformer: Transformer,
    extracted_data: dict,
    missing_field: str,
) -> None:
    """
    Verifica la estructura mínima recibida desde el extractor.
    """

    extracted_data.pop(missing_field)

    with pytest.raises(
        DataTransformationError,
        match=missing_field,
    ):
        transformer.transform(extracted_data)


def test_invalid_item_is_ignored(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que una publicación con estructura inválida sea omitida.
    """

    extracted_data["items"] = {
        "MLA100": "contenido_invalido",
    }

    dataframe = transformer.transform(extracted_data)

    assert dataframe.empty


def test_transform_with_missing_user_preserves_item(
    transformer: Transformer,
    extracted_data: dict,
) -> None:
    """
    Verifica que la ausencia del vendedor no elimine la publicación.
    """

    extracted_data["users"] = {}

    row = transformer.transform(extracted_data).iloc[0]

    assert row["item_id"] == "MLA100"
    assert pd.isna(row["seller_nickname"])
    assert pd.isna(row["seller_reputation_level"])
