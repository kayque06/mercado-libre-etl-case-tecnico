"""
Pruebas automatizadas para el cliente de Mercado Libre.

Las pruebas utilizan mocks y no realizan solicitudes
reales a servicios externos.
"""

from unittest.mock import MagicMock

import pytest
import requests

from src.exceptions import (
    MercadoLibreAPIError,
    MercadoLibreAuthenticationError,
    MercadoLibreAuthorizationRequiredError,
    MercadoLibreRateLimitError,
    MercadoLibreResourceNotFoundError,
)

from src.mercado_libre_api import (
    MercadoLibreAPI,
)


def create_mock_response(
    status_code: int,
    json_content
) -> MagicMock:
    """
    Crea una respuesta HTTP simulada.
    """

    response = MagicMock()

    response.status_code = status_code

    response.ok = (
        200 <= status_code < 400
    )

    response.json.return_value = (
        json_content
    )

    return response


@pytest.fixture
def mock_session() -> MagicMock:
    """
    Crea una sesión HTTP simulada.
    """

    session = MagicMock()

    session.headers = {}

    return session


@pytest.fixture
def api_client(
    mock_session: MagicMock,
    mock_auth_client: MagicMock,
) -> MercadoLibreAPI:
    """
    Crea el cliente con HTTP y OAuth simulados.
    """

    return MercadoLibreAPI(
        session=mock_session,
        auth_client=mock_auth_client,
    )


def test_api_client_loads_configuration(
    api_client: MercadoLibreAPI
) -> None:
    """
    Verifica la carga de las configuraciones HTTP.
    """

    assert (
        api_client.base_url
        == "https://api.mercadolibre.com"
    )

    assert (
        api_client.timeout_seconds
        == 30
    )

    assert (
        api_client.max_retries
        == 3
    )

    assert (
        api_client.backoff_factor
        == 2
    )


def test_search_products_returns_expected_response(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica una búsqueda exitosa de publicaciones.
    """

    expected_response = {
        "paging": {
            "total": 1,
            "offset": 0,
            "limit": 1
        },
        "results": [
            {
                "id": "MLA123",
                "title": (
                    "Samsung Galaxy S24"
                )
            }
        ]
    }

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content=expected_response
        )
    )

    response = (
        api_client.search_products(
            site_id="MLA",
            product_name=(
                "Samsung Galaxy S24"
            ),
            limit=1,
            offset=0
        )
    )

    assert response == expected_response

    mock_session.get.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/sites/MLA/search"
        ),
        params={
            "q": "Samsung Galaxy S24",
            "limit": 1,
            "offset": 0
        },
        timeout=30
    )


def test_items_bulk_removes_duplicated_ids(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica la normalización de identificadores.
    """

    expected_response = [
        {
            "id": "MLA123",
            "status_code": 200,
            "body": {
                "id": "MLA123"
            }
        },
        {
            "id": "MLA456",
            "status_code": 200,
            "body": {
                "id": "MLA456"
            }
        }
    ]

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content=expected_response
        )
    )

    response = api_client.get_items_bulk(
        [
            "MLA123",
            "MLA123",
            "",
            "MLA456"
        ]
    )

    assert response == expected_response

    mock_session.get.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/items/bulk"
        ),
        params={
            "ids": "MLA123,MLA456"
        },
        timeout=30
    )


def test_users_bulk_normalizes_numeric_ids(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica la consulta masiva de vendedores.
    """

    expected_response = [
        {
            "id": "123",
            "status_code": 200,
            "body": {
                "id": 123,
                "nickname": "VENDEDOR"
            }
        }
    ]

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content=expected_response
        )
    )

    response = api_client.get_users_bulk(
        [123, 123]
    )

    assert response == expected_response

    mock_session.get.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/users/bulk"
        ),
        params={
            "ids": "123"
        },
        timeout=30
    )


def test_currency_conversion_uses_expected_parameters(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica los parámetros de conversión monetaria.
    """

    expected_response = {
        "currency_base": "ARS",
        "currency_quote": "USD",
        "rate": 0.001
    }

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content=expected_response
        )
    )

    response = (
        api_client.get_currency_conversion(
            source_currency="ARS",
            target_currency="USD"
        )
    )

    assert response == expected_response

    mock_session.get.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/currency_conversions/search"
        ),
        params={
            "from": "ARS",
            "to": "USD"
        },
        timeout=30
    )

@pytest.fixture
def mock_auth_client() -> MagicMock:
    """
    Crea un cliente OAuth simulado.
    """

    auth_client = MagicMock()

    auth_client.get_valid_access_token.return_value = (
        "access-token-test"
    )

    return auth_client

@pytest.mark.parametrize(
    (
        "status_code",
        "expected_exception"
    ),
    [
        (
            401,
            MercadoLibreAuthenticationError
        ),
        (
            403,
            MercadoLibreAuthenticationError
        ),
        (
            404,
            MercadoLibreResourceNotFoundError
        ),
        (
            429,
            MercadoLibreRateLimitError
        ),
        (
            500,
            MercadoLibreAPIError
        ),
    ]
)
def test_http_errors_raise_specific_exceptions(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
    status_code: int,
    expected_exception: type[
        MercadoLibreAPIError
    ]
) -> None:
    """
    Verifica el tratamiento de errores HTTP.
    """

    mock_session.get.return_value = (
        create_mock_response(
            status_code=status_code,
            json_content={
                "message": "Error simulado",
                "error": "test_error",
                "status": status_code
            }
        )
    )

    with pytest.raises(
        expected_exception,
        match="Error simulado"
    ):
        api_client.search_products(
            site_id="MLA",
            product_name=(
                "Samsung Galaxy S24"
            ),
            limit=1,
            offset=0
        )


def test_timeout_raises_api_error(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica el tratamiento de timeout.
    """

    mock_session.get.side_effect = (
        requests.Timeout(
            "Tiempo agotado"
        )
    )

    with pytest.raises(
        MercadoLibreAPIError,
        match=(
            "tiempo máximo permitido"
        )
    ):
        api_client.search_products(
            site_id="MLA",
            product_name=(
                "Samsung Galaxy S24"
            ),
            limit=1,
            offset=0
        )


def test_connection_error_raises_api_error(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica el tratamiento de errores de conexión.
    """

    mock_session.get.side_effect = (
        requests.ConnectionError(
            "Conexión no disponible"
        )
    )

    with pytest.raises(
        MercadoLibreAPIError,
        match=(
            "establecer conexión"
        )
    ):
        api_client.search_products(
            site_id="MLA",
            product_name=(
                "Samsung Galaxy S24"
            ),
            limit=1,
            offset=0
        )


def test_empty_item_ids_raise_api_error(
    api_client: MercadoLibreAPI
) -> None:
    """
    Verifica el rechazo de identificadores vacíos.
    """

    with pytest.raises(
        MercadoLibreAPIError,
        match=(
            "No se recibieron identificadores"
        )
    ):
        api_client.get_items_bulk(
            ["", "  "]
        )


def test_invalid_search_response_raises_error(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica una estructura de búsqueda inválida.
    """

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content=[]
        )
    )

    with pytest.raises(
        MercadoLibreAPIError,
        match=(
            "estructura esperada"
        )
    ):
        api_client.search_products(
            site_id="MLA",
            product_name=(
                "Samsung Galaxy S24"
            ),
            limit=1,
            offset=0
        )


def test_close_closes_session(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock
) -> None:
    """
    Verifica el cierre de la sesión HTTP.
    """

    api_client.close()

    mock_session.close.assert_called_once()
    
def test_request_uses_oauth_access_token(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
    mock_auth_client: MagicMock,
) -> None:
    """
    Verifica el uso del access token OAuth.
    """

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content={
                "results": []
            },
        )
    )

    api_client.search_products(
        site_id="MLA",
        product_name="Samsung Galaxy S24",
        limit=1,
        offset=0,
    )

    mock_auth_client.get_valid_access_token.assert_called_once()

    assert (
        mock_session.headers[
            "Authorization"
        ]
        == "Bearer access-token-test"
    )


def test_request_updates_rotated_access_token(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
    mock_auth_client: MagicMock,
) -> None:
    """
    Verifica que cada solicitud use el token
    más reciente retornado por OAuth.
    """

    mock_auth_client.get_valid_access_token.side_effect = [
        "first-access-token",
        "second-access-token",
    ]

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content={
                "results": []
            },
        )
    )

    api_client.search_products(
        site_id="MLA",
        product_name="Samsung Galaxy S24",
        limit=1,
        offset=0,
    )

    assert (
        mock_session.headers[
            "Authorization"
        ]
        == "Bearer first-access-token"
    )

    api_client.search_products(
        site_id="MLA",
        product_name="Samsung Galaxy S24 Ultra",
        limit=1,
        offset=0,
    )

    assert (
        mock_session.headers[
            "Authorization"
        ]
        == "Bearer second-access-token"
    )


def test_missing_oauth_tokens_raise_authorization_error(
    mock_session: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verifica el error cuando no existen tokens
    ni configuración OAuth.
    """

    monkeypatch.delenv(
        "MERCADO_LIBRE_ACCESS_TOKEN",
        raising=False,
    )

    monkeypatch.delenv(
        "MERCADO_LIBRE_CLIENT_ID",
        raising=False,
    )

    monkeypatch.delenv(
        "MERCADO_LIBRE_CLIENT_SECRET",
        raising=False,
    )

    monkeypatch.delenv(
        "MERCADO_LIBRE_REDIRECT_URI",
        raising=False,
    )

    api_client = MercadoLibreAPI(
        session=mock_session,
    )

    with pytest.raises(
        MercadoLibreAuthorizationRequiredError,
        match="access token",
    ):
        api_client.search_products(
            site_id="MLA",
            product_name="Samsung Galaxy S24",
            limit=1,
            offset=0,
        )

    mock_session.get.assert_not_called()


def test_close_closes_auth_client(
    api_client: MercadoLibreAPI,
    mock_auth_client: MagicMock,
) -> None:
    """
    Verifica el cierre del cliente OAuth.
    """

    api_client.close()

    mock_auth_client.close.assert_called_once()

def test_search_catalog_products_returns_expected_response(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
) -> None:
    """
    Verifica una búsqueda exitosa en el catálogo.
    """

    expected_response = {
        "paging": {
            "total": 1,
            "offset": 0,
            "limit": 1,
        },
        "results": [
            {
                "id": "MLA-CATALOG-123",
                "status": "active",
                "name": (
                    "Samsung Galaxy S24 Ultra"
                ),
                "domain_id": (
                    "MLA-CELLPHONES"
                ),
            }
        ],
    }

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content=expected_response,
        )
    )

    response = (
        api_client.search_catalog_products(
            site_id="MLA",
            search_query=(
                "Samsung Galaxy S24 Ultra"
            ),
            status="active",
            limit=1,
            offset=0,
        )
    )

    assert response == expected_response

    mock_session.get.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/products/search"
        ),
        params={
            "site_id": "MLA",
            "q": "Samsung Galaxy S24 Ultra",
            "status": "active",
            "limit": 1,
            "offset": 0,
        },
        timeout=30,
    )


def test_search_catalog_products_accepts_domain_id(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
) -> None:
    """
    Verifica el filtro opcional por dominio.
    """

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content={
                "results": []
            },
        )
    )

    api_client.search_catalog_products(
        site_id="MLA",
        search_query="Samsung Galaxy S24",
        status="active",
        limit=10,
        offset=0,
        domain_id="MLA-CELLPHONES",
    )

    mock_session.get.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/products/search"
        ),
        params={
            "site_id": "MLA",
            "q": "Samsung Galaxy S24",
            "status": "active",
            "limit": 10,
            "offset": 0,
            "domain_id": "MLA-CELLPHONES",
        },
        timeout=30,
    )


@pytest.mark.parametrize(
    (
        "site_id",
        "search_query",
        "limit",
        "offset",
        "expected_message",
    ),
    [
        (
            "",
            "Samsung Galaxy S24",
            10,
            0,
            "site_id",
        ),
        (
            "MLA",
            "   ",
            10,
            0,
            "consulta",
        ),
        (
            "MLA",
            "Samsung Galaxy S24",
            0,
            0,
            "límite",
        ),
        (
            "MLA",
            "Samsung Galaxy S24",
            10,
            -1,
            "offset",
        ),
    ],
)
def test_invalid_catalog_search_parameters_raise_error(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
    site_id: str,
    search_query: str,
    limit: int,
    offset: int,
    expected_message: str,
) -> None:
    """
    Verifica los parámetros obligatorios del catálogo.
    """

    with pytest.raises(
        MercadoLibreAPIError,
        match=expected_message,
    ):
        api_client.search_catalog_products(
            site_id=site_id,
            search_query=search_query,
            limit=limit,
            offset=offset,
        )

    mock_session.get.assert_not_called()


def test_invalid_catalog_results_raise_error(
    api_client: MercadoLibreAPI,
    mock_session: MagicMock,
) -> None:
    """
    Verifica una estructura de catálogo inválida.
    """

    mock_session.get.return_value = (
        create_mock_response(
            status_code=200,
            json_content={
                "results": {
                    "id": "MLA-CATALOG-123"
                }
            },
        )
    )

    with pytest.raises(
        MercadoLibreAPIError,
        match="results inválido",
    ):
        api_client.search_catalog_products(
            site_id="MLA",
            search_query="Samsung Galaxy S24",
            limit=1,
            offset=0,
        )