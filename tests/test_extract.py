"""
Pruebas automatizadas para el proceso de extracción.

Las pruebas utilizan mocks y no realizan solicitudes
reales a las APIs de Mercado Libre.
"""

from unittest.mock import (
    MagicMock,
    call,
)

import pytest

from src.exceptions import (
    DataExtractionError,
    MercadoLibreAPIError,
)
from src.extract import Extractor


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
            "items_bulk_size": 2,
            "users_bulk_size": 2,
        },
        "extraction": {
            "page_size": 2,
            "max_records_per_product": 3,
            "catalog_page_size": 2,
            "max_catalog_records_per_product": 3,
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
def enabled_products() -> list[dict]:
    """
    Retorna productos habilitados para las pruebas.
    """

    return [
        {
            "product_id": "SGS24",
            "product_line": "Samsung Galaxy S24",
            "product_variant": "Samsung Galaxy S24",
            "search_query": "Samsung Galaxy S24",
            "enabled": True,
        },
        {
            "product_id": "SGS24ULTRA",
            "product_line": "Samsung Galaxy S24",
            "product_variant": (
                "Samsung Galaxy S24 Ultra"
            ),
            "search_query": (
                "Samsung Galaxy S24 Ultra"
            ),
            "enabled": True,
        },
    ]


@pytest.fixture
def mock_config_loader(
    settings: dict,
    enabled_products: list[dict]
) -> MagicMock:
    """
    Crea un cargador de configuraciones simulado.
    """

    config_loader = MagicMock()

    config_loader.load_settings.return_value = (
        settings
    )

    config_loader.get_enabled_products.return_value = (
        enabled_products
    )

    return config_loader


@pytest.fixture
def mock_api() -> MagicMock:
    """
    Crea un cliente de Mercado Libre simulado.
    """

    return MagicMock()


@pytest.fixture
def extractor(
    mock_api: MagicMock,
    mock_config_loader: MagicMock
) -> Extractor:
    """
    Crea un extractor con dependencias simuladas.
    """

    return Extractor(
        api=mock_api,
        config_loader=mock_config_loader,
    )


def test_extractor_loads_configuration(
    extractor: Extractor
) -> None:
    """
    Verifica la inicialización de las configuraciones.
    """

    assert extractor.site_id == "MLA"
    assert extractor.page_size == 2
    assert extractor.max_records_per_product == 3
    assert extractor.catalog_page_size == 2
    assert extractor.max_catalog_records_per_product == 3
    assert extractor.items_bulk_size == 2
    assert extractor.users_bulk_size == 2
    assert extractor.source_currency == "ARS"
    assert extractor.target_currency == "USD"

def test_search_enabled_products_uses_search_query(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica que la búsqueda utilice search_query
    y preserve la clasificación configurada.
    """

    def search_side_effect(
        site_id: str,
        product_name: str,
        limit: int,
        offset: int
    ) -> dict:
        if product_name == "Samsung Galaxy S24":
            return {
                "results": [
                    {
                        "id": "MLA100"
                    }
                ]
            }

        return {
            "results": [
                {
                    "id": "MLA200"
                }
            ]
        }

    mock_api.search_products.side_effect = (
        search_side_effect
    )

    product_searches = (
        extractor._search_enabled_products()
    )

    assert len(product_searches) == 2

    first_search = product_searches[0]

    assert (
        first_search["product_id"]
        == "SGS24"
    )

    assert (
        first_search["product_line"]
        == "Samsung Galaxy S24"
    )

    assert (
        first_search["product_variant"]
        == "Samsung Galaxy S24"
    )

    assert (
        first_search["search_query"]
        == "Samsung Galaxy S24"
    )

    assert (
        first_search["item_ids"]
        == ["MLA100"]
    )

    assert (
        first_search["records_found"]
        == 1
    )

    second_search = product_searches[1]

    assert (
        second_search["product_id"]
        == "SGS24ULTRA"
    )

    assert (
        second_search["product_line"]
        == "Samsung Galaxy S24"
    )

    assert (
        second_search["product_variant"]
        == "Samsung Galaxy S24 Ultra"
    )

    assert (
        second_search["search_query"]
        == "Samsung Galaxy S24 Ultra"
    )

    assert (
        second_search["item_ids"]
        == ["MLA200"]
    )

    assert (
        second_search["records_found"]
        == 1
    )


def test_search_product_item_ids_applies_pagination(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica la paginación y el límite máximo
    configurado por producto.
    """

    mock_api.search_products.side_effect = [
        {
            "results": [
                {
                    "id": "MLA100"
                },
                {
                    "id": "MLA200"
                },
            ]
        },
        {
            "results": [
                {
                    "id": "MLA300"
                }
            ]
        },
    ]

    item_ids = (
        extractor._search_product_item_ids(
            "Samsung Galaxy S24"
        )
    )

    assert item_ids == [
        "MLA100",
        "MLA200",
        "MLA300",
    ]

    assert (
        mock_api.search_products.call_count
        == 2
    )

    assert (
        mock_api.search_products.call_args_list
        == [
            call(
                site_id="MLA",
                product_name=(
                    "Samsung Galaxy S24"
                ),
                limit=2,
                offset=0,
            ),
            call(
                site_id="MLA",
                product_name=(
                    "Samsung Galaxy S24"
                ),
                limit=1,
                offset=2,
            ),
        ]
    )


def test_search_product_item_ids_removes_duplicates(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica la eliminación de identificadores
    duplicados dentro de una búsqueda.
    """

    mock_api.search_products.return_value = {
        "results": [
            {
                "id": "MLA100"
            },
            {
                "id": " MLA100 "
            },
        ]
    }

    item_ids = (
        extractor._search_product_item_ids(
            "Samsung Galaxy S24"
        )
    )

    assert item_ids == [
        "MLA100"
    ]


def test_search_product_item_ids_ignores_invalid_entries(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica que las entradas inválidas sean ignoradas.
    """

    mock_api.search_products.return_value = {
        "results": [
            {
                "id": "MLA100"
            },
            {
                "id": ""
            },
            {
                "id": None
            },
            {
                "title": "Sin identificador"
            },
            "respuesta_invalida",
        ]
    }

    item_ids = (
        extractor._search_product_item_ids(
            "Samsung Galaxy S24"
        )
    )

    assert item_ids == [
        "MLA100"
    ]


def test_invalid_search_results_raise_error(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica una respuesta de búsqueda inválida.
    """

    mock_api.search_products.return_value = {
        "results": {
            "id": "MLA100"
        }
    }

    with pytest.raises(
        DataExtractionError,
        match="'results' inválido"
    ):
        extractor._search_product_item_ids(
            "Samsung Galaxy S24"
        )


def test_collect_unique_item_ids_preserves_order() -> None:
    """
    Verifica la deduplicación entre búsquedas
    diferentes preservando el orden.
    """

    product_searches = [
        {
            "product_id": "SGS24",
            "item_ids": [
                "MLA100",
                "MLA200",
            ],
        },
        {
            "product_id": "SGS24ULTRA",
            "item_ids": [
                "MLA100",
                "MLA300",
            ],
        },
    ]

    item_ids = (
        Extractor._collect_unique_item_ids(
            product_searches
        )
    )

    assert item_ids == [
        "MLA100",
        "MLA200",
        "MLA300",
    ]


def test_create_batches_returns_expected_groups() -> None:
    """
    Verifica la división de identificadores en lotes.
    """

    batches = list(
        Extractor._create_batches(
            values=[
                "MLA100",
                "MLA200",
                "MLA300",
                "MLA400",
                "MLA500",
            ],
            batch_size=2,
        )
    )

    assert batches == [
        [
            "MLA100",
            "MLA200",
        ],
        [
            "MLA300",
            "MLA400",
        ],
        [
            "MLA500",
        ],
    ]


def test_extract_items_processes_batches(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica la extracción masiva de publicaciones.
    """

    mock_api.get_items_bulk.side_effect = [
        [
            {
                "id": "MLA100",
                "status_code": 200,
                "body": {
                    "id": "MLA100",
                    "seller_id": 10,
                },
            },
            {
                "id": "MLA200",
                "status_code": 200,
                "body": {
                    "id": "MLA200",
                    "seller_id": 20,
                },
            },
        ],
        [
            {
                "id": "MLA300",
                "status_code": 200,
                "body": {
                    "id": "MLA300",
                    "seller_id": 30,
                },
            },
        ],
    ]

    items = extractor._extract_items(
        [
            "MLA100",
            "MLA200",
            "MLA300",
        ]
    )

    assert set(items) == {
        "MLA100",
        "MLA200",
        "MLA300",
    }

    assert (
        mock_api.get_items_bulk.call_args_list
        == [
            call(
                [
                    "MLA100",
                    "MLA200",
                ]
            ),
            call(
                [
                    "MLA300",
                ]
            ),
        ]
    )


def test_extract_items_ignores_failed_bulk_entries(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica que una falla individual no interrumpa
    el procesamiento completo del lote.
    """

    mock_api.get_items_bulk.return_value = [
        {
            "id": "MLA100",
            "status_code": 200,
            "body": {
                "id": "MLA100"
            },
        },
        {
            "id": "MLA404",
            "status_code": 404,
            "body": {
                "message": (
                    "Recurso no encontrado"
                )
            },
        },
        {
            "id": "MLA500",
            "status_code": 200,
            "body": None,
        },
    ]

    items = extractor._extract_items(
        [
            "MLA100",
            "MLA404",
            "MLA500",
        ]
    )

    assert items == {
        "MLA100": {
            "id": "MLA100"
        }
    }


def test_extract_items_returns_empty_dictionary_without_ids(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica que no se consulte la API cuando no
    existen publicaciones.
    """

    items = extractor._extract_items(
        []
    )

    assert items == {}

    mock_api.get_items_bulk.assert_not_called()


def test_collect_unique_seller_ids() -> None:
    """
    Verifica la deduplicación de vendedores
    obtenidos desde las publicaciones.
    """

    items = {
        "MLA100": {
            "id": "MLA100",
            "seller_id": 10,
        },
        "MLA200": {
            "id": "MLA200",
            "seller_id": 10,
        },
        "MLA300": {
            "id": "MLA300",
            "seller": {
                "id": 20
            },
        },
        "MLA400": {
            "id": "MLA400"
        },
    }

    seller_ids = (
        Extractor._collect_unique_seller_ids(
            items
        )
    )

    assert seller_ids == [
        "10",
        "20",
    ]


def test_extract_users_processes_batches(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica la extracción masiva de vendedores.
    """

    mock_api.get_users_bulk.side_effect = [
        [
            {
                "id": "10",
                "status_code": 200,
                "body": {
                    "id": 10,
                    "nickname": "VENDEDOR_10",
                },
            },
            {
                "id": "20",
                "status_code": 200,
                "body": {
                    "id": 20,
                    "nickname": "VENDEDOR_20",
                },
            },
        ],
        [
            {
                "id": "30",
                "status_code": 200,
                "body": {
                    "id": 30,
                    "nickname": "VENDEDOR_30",
                },
            },
        ],
    ]

    users = extractor._extract_users(
        [
            "10",
            "20",
            "30",
        ]
    )

    assert set(users) == {
        "10",
        "20",
        "30",
    }

    assert (
        users["10"]["nickname"]
        == "VENDEDOR_10"
    )

    assert (
        mock_api.get_users_bulk.call_args_list
        == [
            call(
                [
                    "10",
                    "20",
                ]
            ),
            call(
                [
                    "30",
                ]
            ),
        ]
    )


def test_extract_users_returns_empty_dictionary_without_ids(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica que no se consulte la API cuando no
    existen vendedores.
    """

    users = extractor._extract_users(
        []
    )

    assert users == {}

    mock_api.get_users_bulk.assert_not_called()


def test_parse_bulk_result_accepts_legacy_code() -> None:
    """
    Verifica compatibilidad con respuestas que
    todavía utilizan el campo code.
    """

    result = {
        "id": "MLA100",
        "code": 200,
        "body": {
            "id": "MLA100"
        },
    }

    parsed_result = (
        Extractor._parse_bulk_result(
            result=result,
            resource_name="publicación",
        )
    )

    assert parsed_result == (
        "MLA100",
        {
            "id": "MLA100"
        },
    )


def test_parse_bulk_result_uses_root_id_when_body_has_no_id() -> None:
    """
    Verifica el uso del identificador raíz cuando el
    cuerpo no contiene un identificador.
    """

    result = {
        "id": "MLA100",
        "status_code": 200,
        "body": {
            "title": "Samsung Galaxy S24"
        },
    }

    parsed_result = (
        Extractor._parse_bulk_result(
            result=result,
            resource_name="publicación",
        )
    )

    assert parsed_result == (
        "MLA100",
        {
            "title": "Samsung Galaxy S24"
        },
    )


def test_full_extraction_flow(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica el flujo completo de extracción.
    """

    extractor.products = [
        {
            "product_id": "SGS24",
            "product_line": (
                "Samsung Galaxy S24"
            ),
            "product_variant": (
                "Samsung Galaxy S24"
            ),
            "search_query": (
                "Samsung Galaxy S24"
            ),
            "enabled": True,
        }
    ]

    mock_api.search_catalog_products.return_value = {
        "results": [
            {
                "id": "MLA-CATALOG-100",
                "name": "Samsung Galaxy S24",
                "status": "active",
            }
        ]
    }

    mock_api.search_products.return_value = {
        "results": [
            {
                "id": "MLA100"
            },
            {
                "id": "MLA200"
            },
        ]
    }

    mock_api.get_items_bulk.return_value = [
        {
            "id": "MLA100",
            "status_code": 200,
            "body": {
                "id": "MLA100",
                "seller_id": 10,
            },
        },
        {
            "id": "MLA200",
            "status_code": 200,
            "body": {
                "id": "MLA200",
                "seller_id": 20,
            },
        },
    ]

    mock_api.get_users_bulk.return_value = [
        {
            "id": "10",
            "status_code": 200,
            "body": {
                "id": 10,
                "nickname": "VENDEDOR_10",
            },
        },
        {
            "id": "20",
            "status_code": 200,
            "body": {
                "id": 20,
                "nickname": "VENDEDOR_20",
            },
        },
    ]

    mock_api.get_currency_conversion.return_value = {
        "currency_base": "ARS",
        "currency_quote": "USD",
        "rate": 0.001,
        "creation_date": (
            "2026-11-28T00:00:00Z"
        ),
    }

    extracted_data = (
        extractor.extract()
    )

    assert (
        extracted_data["site_id"]
        == "MLA"
    )

    assert len(
        extracted_data["catalog_searches"]
    ) == 1

    catalog_search = (
        extracted_data["catalog_searches"][0]
    )

    assert catalog_search["product_id"] == "SGS24"
    assert (
        catalog_search["catalog_products"][0]["id"]
        == "MLA-CATALOG-100"
    )
    assert catalog_search["records_found"] == 1

    assert (
        extracted_data["source_currency"]
        == "ARS"
    )

    assert (
        extracted_data["target_currency"]
        == "USD"
    )

    assert set(
        extracted_data["items"]
    ) == {
        "MLA100",
        "MLA200",
    }

    assert set(
        extracted_data["users"]
    ) == {
        "10",
        "20",
    }

    assert (
        extracted_data[
            "currency_conversion"
        ]["rate"]
        == 0.001
    )

    product_search = (
        extracted_data[
            "product_searches"
        ][0]
    )

    assert (
        product_search[
            "product_id"
        ]
        == "SGS24"
    )

    assert (
        product_search[
            "product_line"
        ]
        == "Samsung Galaxy S24"
    )

    assert (
        product_search[
            "product_variant"
        ]
        == "Samsung Galaxy S24"
    )

    assert (
        product_search[
            "search_query"
        ]
        == "Samsung Galaxy S24"
    )

    assert (
        product_search[
            "item_ids"
        ]
        == [
            "MLA100",
            "MLA200",
        ]
    )


def test_api_error_is_converted_to_extraction_error(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica la conversión de errores de la API
    en errores de extracción.
    """

    mock_api.search_catalog_products.side_effect = (
        MercadoLibreAPIError(
            message="Error simulado",
            endpoint_name="products_search",
        )
    )

    with pytest.raises(
        DataExtractionError,
        match=(
            "No fue posible completar "
            "la extracción"
        )
    ):
        extractor.extract()

def test_extractor_close_closes_api(
    extractor: Extractor,
    mock_api: MagicMock
) -> None:
    """
    Verifica el cierre del cliente de la API.
    """

    extractor.close()

    mock_api.close.assert_called_once()
    
def test_search_enabled_catalog_products(
    extractor: Extractor,
    mock_api: MagicMock,
) -> None:
    """
    Verifica la búsqueda de catálogo para todos
    los productos habilitados.
    """

    def catalog_side_effect(
        site_id: str,
        search_query: str,
        status: str,
        limit: int,
        offset: int,
    ) -> dict:
        if search_query == "Samsung Galaxy S24":
            return {
                "results": [
                    {
                        "id": "MLA-CATALOG-100",
                        "name": (
                            "Samsung Galaxy S24"
                        ),
                    }
                ]
            }

        return {
            "results": [
                {
                    "id": "MLA-CATALOG-200",
                    "name": (
                        "Samsung Galaxy S24 Ultra"
                    ),
                }
            ]
        }

    mock_api.search_catalog_products.side_effect = (
        catalog_side_effect
    )

    catalog_searches = (
        extractor
        ._search_enabled_catalog_products()
    )

    assert len(catalog_searches) == 2

    assert (
        catalog_searches[0][
            "product_id"
        ]
        == "SGS24"
    )

    assert (
        catalog_searches[0][
            "catalog_products"
        ][0]["id"]
        == "MLA-CATALOG-100"
    )

    assert (
        catalog_searches[1][
            "product_id"
        ]
        == "SGS24ULTRA"
    )

    assert (
        catalog_searches[1][
            "catalog_products"
        ][0]["id"]
        == "MLA-CATALOG-200"
    )


def test_search_catalog_products_applies_pagination(
    extractor: Extractor,
    mock_api: MagicMock,
) -> None:
    """
    Verifica paginación, límite y deduplicación
    de productos del catálogo.
    """

    mock_api.search_catalog_products.side_effect = [
        {
            "results": [
                {
                    "id": "MLA-CATALOG-100"
                },
                {
                    "id": "MLA-CATALOG-200"
                },
            ]
        },
        {
            "results": [
                {
                    "id": "MLA-CATALOG-300"
                }
            ]
        },
    ]

    catalog_products = (
        extractor._search_catalog_products(
            search_query=(
                "Samsung Galaxy S24"
            )
        )
    )

    assert [
        product["id"]
        for product in catalog_products
    ] == [
        "MLA-CATALOG-100",
        "MLA-CATALOG-200",
        "MLA-CATALOG-300",
    ]

    assert (
        mock_api
        .search_catalog_products
        .call_args_list
        == [
            call(
                site_id="MLA",
                search_query=(
                    "Samsung Galaxy S24"
                ),
                status="active",
                limit=2,
                offset=0,
            ),
            call(
                site_id="MLA",
                search_query=(
                    "Samsung Galaxy S24"
                ),
                status="active",
                limit=1,
                offset=2,
            ),
        ]
    )


def test_search_catalog_products_removes_duplicates(
    extractor: Extractor,
    mock_api: MagicMock,
) -> None:
    """
    Verifica la deduplicación por catalog product ID.
    """

    mock_api.search_catalog_products.return_value = {
        "results": [
            {
                "id": "MLA-CATALOG-100"
            },
            {
                "id": " MLA-CATALOG-100 "
            },
        ]
    }

    catalog_products = (
        extractor._search_catalog_products(
            search_query=(
                "Samsung Galaxy S24"
            )
        )
    )

    assert len(catalog_products) == 1

    assert (
        catalog_products[0]["id"]
        == "MLA-CATALOG-100"
    )


def test_invalid_catalog_results_raise_extraction_error(
    extractor: Extractor,
    mock_api: MagicMock,
) -> None:
    """
    Verifica una respuesta inválida del catálogo.
    """

    mock_api.search_catalog_products.return_value = {
        "results": {
            "id": "MLA-CATALOG-100"
        }
    }

    with pytest.raises(
        DataExtractionError,
        match="'results' inválido",
    ):
        extractor._search_catalog_products(
            search_query=(
                "Samsung Galaxy S24"
            )
        )