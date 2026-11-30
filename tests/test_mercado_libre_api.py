"""Testes do cliente HTTP simplificado do Mercado Livre."""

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


def mock_response(status_code, payload):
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


def test_loads_http_configuration(api):
    assert api.base_url == "https://api.mercadolibre.com"
    assert api.timeout_seconds == 30
    assert api.max_retries == 3
    assert api.backoff_factor == 2


def test_search_products(api, session):
    expected = {"paging": {"total": 1}, "results": [{"id": "MLA123"}]}
    session.get.return_value = mock_response(200, expected)

    result = api.search_products("MLA", "Samsung Galaxy S24", 50, 0)

    assert result == expected
    session.get.assert_called_once_with(
        url="https://api.mercadolibre.com/sites/MLA/search",
        params={
            "q": "Samsung Galaxy S24",
            "condition": "new",
            "limit": 50,
            "offset": 0,
        },
        timeout=30,
    )


def test_items_bulk_removes_duplicates(api, session):
    expected = [{"id": "MLA123", "status_code": 200, "body": {"id": "MLA123"}}]
    session.get.return_value = mock_response(200, expected)

    result = api.get_items_bulk(["MLA123", "MLA123", ""])

    assert result == expected
    session.get.assert_called_once_with(
        url="https://api.mercadolibre.com/items/bulk",
        params={"ids": "MLA123"},
        timeout=30,
    )


def test_items_bulk_empty_list_does_not_call_api(api, session):
    assert api.get_items_bulk([]) == []
    session.get.assert_not_called()


@pytest.mark.parametrize(
    ("status_code", "expected_exception"),
    [
        (401, MercadoLibreAuthenticationError),
        (403, MercadoLibreAuthenticationError),
        (404, MercadoLibreResourceNotFoundError),
        (429, MercadoLibreRateLimitError),
        (500, MercadoLibreAPIError),
    ],
)
def test_http_errors(api, session, status_code, expected_exception):
    session.get.return_value = mock_response(
        status_code,
        {"message": "Erro simulado", "error": "test_error"},
    )

    with pytest.raises(expected_exception):
        api.get_currencies()


def test_timeout(api, session):
    session.get.side_effect = requests.Timeout()

    with pytest.raises(MercadoLibreAPIError, match="tempo limite"):
        api.get_currencies()


def test_currency_conversion(api, session):
    expected = {
        "currency_base": "ARS",
        "currency_quote": "USD",
        "rate": 0.001,
    }
    session.get.return_value = mock_response(200, expected)

    result = api.get_currency_conversion("ARS", "USD")

    assert result == expected
    session.get.assert_called_once_with(
        url="https://api.mercadolibre.com/currency_conversions/search",
        params={"from": "ARS", "to": "USD"},
        timeout=30,
    )


def test_invalid_json_response(api, session):
    response = mock_response(200, None)
    response.json.side_effect = ValueError()
    session.get.return_value = response

    with pytest.raises(MercadoLibreAPIError, match="JSON válido"):
        api.get_currencies()


def test_close_closes_session(api, session):
    api.close()
    session.close.assert_called_once()
