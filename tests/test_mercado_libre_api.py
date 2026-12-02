"""Testes do cliente HTTP da API selecionada."""

from unittest.mock import MagicMock

import pytest
import requests

from src.exceptions import (
    MercadoLibreAPIError,
    MercadoLibreAuthenticationError,
    MercadoLibreRateLimitError,
    MercadoLibreResourceNotFoundError,
)
from src.mercado_libre_api import MercadoLibreAPI


def response_mock(status_code, payload):
    response = MagicMock()
    response.status_code = status_code
    response.ok = 200 <= status_code < 400
    response.json.return_value = payload
    return response


@pytest.fixture
def session():
    value = MagicMock()
    value.headers = {}
    return value


@pytest.fixture
def api(session, monkeypatch):
    monkeypatch.delenv("MERCADO_LIBRE_ACCESS_TOKEN", raising=False)
    return MercadoLibreAPI(session=session)


def test_loads_mock_http_configuration(api):
    assert api.origin == "mock"
    assert api.base_url == "http://127.0.0.1:8000"
    assert api.timeout_seconds == 30
    assert api.max_retries == 3
    assert api.backoff_factor == 2


def test_search_products(api, session):
    expected = {"paging": {"total": 130}, "results": [{"id": "MLA-DEMO-001"}]}
    session.get.return_value = response_mock(200, expected)

    result = api.search_products("MLA", "Samsung Galaxy S24", 50, 0)

    assert result == expected
    session.get.assert_called_once_with(
        url="http://127.0.0.1:8000/sites/MLA/search",
        params={
            "q": "Samsung Galaxy S24",
            "condition": "new",
            "limit": 50,
            "offset": 0,
        },
        timeout=30,
    )


def test_items_bulk_removes_duplicates(api, session):
    expected = [{"id": "MLA-DEMO-001", "status_code": 200, "body": {"id": "MLA-DEMO-001"}}]
    session.get.return_value = response_mock(200, expected)

    result = api.get_items_bulk(["MLA-DEMO-001", "MLA-DEMO-001", ""])

    assert result == expected
    session.get.assert_called_once_with(
        url="http://127.0.0.1:8000/items/bulk",
        params={"ids": "MLA-DEMO-001"},
        timeout=30,
    )


def test_items_bulk_empty_list_skips_request(api, session):
    assert api.get_items_bulk([]) == []
    session.get.assert_not_called()


@pytest.mark.parametrize(
    ("status_code", "error_class"),
    [
        (401, MercadoLibreAuthenticationError),
        (403, MercadoLibreAuthenticationError),
        (404, MercadoLibreResourceNotFoundError),
        (429, MercadoLibreRateLimitError),
        (500, MercadoLibreAPIError),
    ],
)
def test_http_errors(api, session, status_code, error_class):
    session.get.return_value = response_mock(
        status_code,
        {"message": "Erro simulado"},
    )

    with pytest.raises(error_class):
        api.get_currencies()


def test_request_error_is_controlled(api, session):
    session.get.side_effect = requests.Timeout()

    with pytest.raises(MercadoLibreAPIError, match="Falha na comunicação com a API"):
        api.get_currencies()


def test_currency_conversion(api, session):
    expected = {
        "currency_base": "ARS",
        "currency_quote": "USD",
        "rate": 0.001,
    }
    session.get.return_value = response_mock(200, expected)

    assert api.get_currency_conversion("ARS", "USD") == expected
    session.get.assert_called_once_with(
        url="http://127.0.0.1:8000/currency_conversions/search",
        params={"from": "ARS", "to": "USD"},
        timeout=30,
    )


def test_invalid_json_response(api, session):
    response = response_mock(200, None)
    response.json.side_effect = ValueError()
    session.get.return_value = response

    with pytest.raises(MercadoLibreAPIError, match="JSON válido"):
        api.get_currencies()


def test_close_closes_session(api, session):
    api.close()
    session.close.assert_called_once()
