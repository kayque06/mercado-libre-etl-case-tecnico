"""
Pruebas automatizadas para el cliente OAuth
de Mercado Libre.
"""

from unittest.mock import MagicMock
from urllib.parse import (
    parse_qs,
    urlparse,
)

import pytest
import requests

from src.exceptions import (
    MercadoLibreAuthorizationRequiredError,
    MercadoLibreOAuthError,
)
from src.mercado_libre_auth import MercadoLibreAuth


@pytest.fixture
def token_store() -> MagicMock:
    """
    Crea un almacenamiento de tokens simulado.
    """

    return MagicMock()


@pytest.fixture
def session() -> MagicMock:
    """
    Crea una sesión HTTP simulada.
    """

    return MagicMock()


@pytest.fixture
def auth(
    token_store: MagicMock,
    session: MagicMock,
) -> MercadoLibreAuth:
    """
    Crea un cliente OAuth para las pruebas.
    """

    return MercadoLibreAuth(
        client_id="123456789",
        client_secret="client-secret-test",
        redirect_uri=(
            "https://localhost:8080/callback"
        ),
        token_store=token_store,
        session=session,
    )


def create_response(
    status_code: int,
    json_content,
) -> MagicMock:
    """
    Crea una respuesta OAuth simulada.
    """

    response = MagicMock()

    response.status_code = status_code

    response.ok = (
        200 <= status_code < 300
    )

    response.json.return_value = (
        json_content
    )

    return response


def test_generate_state_returns_unique_values() -> None:
    """
    Verifica la generación segura de state.
    """

    first_state = (
        MercadoLibreAuth.generate_state()
    )

    second_state = (
        MercadoLibreAuth.generate_state()
    )

    assert first_state
    assert second_state
    assert first_state != second_state


def test_build_authorization_url(
    auth: MercadoLibreAuth,
) -> None:
    """
    Verifica la URL de autorización.
    """

    authorization_url = (
        auth.build_authorization_url(
            state="state-test"
        )
    )

    parsed_url = urlparse(
        authorization_url
    )

    query = parse_qs(
        parsed_url.query
    )

    assert (
        parsed_url.scheme
        == "https"
    )

    assert (
        query["response_type"]
        == ["code"]
    )

    assert (
        query["client_id"]
        == ["123456789"]
    )

    assert (
        query["redirect_uri"]
        == [
            "https://localhost:8080/callback"
        ]
    )

    assert (
        query["state"]
        == ["state-test"]
    )


def test_validate_state_accepts_equal_values() -> None:
    """
    Verifica un state válido.
    """

    MercadoLibreAuth.validate_state(
        expected_state="state-test",
        received_state="state-test",
    )


def test_validate_state_rejects_different_values() -> None:
    """
    Verifica un state inválido.
    """

    with pytest.raises(
        MercadoLibreOAuthError,
        match="state",
    ):
        MercadoLibreAuth.validate_state(
            expected_state="state-original",
            received_state="state-different",
        )


def test_exchange_code_for_tokens(
    auth: MercadoLibreAuth,
    session: MagicMock,
    token_store: MagicMock,
) -> None:
    """
    Verifica la primera obtención de tokens.
    """

    token_payload = {
        "access_token": "access-token-test",
        "refresh_token": "refresh-token-test",
        "expires_in": 21600,
    }

    session.post.return_value = (
        create_response(
            status_code=200,
            json_content=token_payload,
        )
    )

    token_store.save.return_value = {
        **token_payload,
        "expires_at": (
            "2026-11-28T12:00:00+00:00"
        ),
    }

    result = auth.exchange_code_for_tokens(
        authorization_code="temporary-code"
    )

    session.post.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/oauth/token"
        ),
        data={
            "grant_type": (
                "authorization_code"
            ),
            "client_id": "123456789",
            "client_secret": (
                "client-secret-test"
            ),
            "code": "temporary-code",
            "redirect_uri": (
                "https://localhost:8080/callback"
            ),
        },
        headers={
            "Accept": "application/json",
            "Content-Type": (
                "application/"
                "x-www-form-urlencoded"
            ),
        },
        timeout=30,
    )

    token_store.save.assert_called_once_with(
        token_payload
    )

    assert (
        result["access_token"]
        == "access-token-test"
    )


def test_refresh_access_token(
    auth: MercadoLibreAuth,
    session: MagicMock,
    token_store: MagicMock,
) -> None:
    """
    Verifica la renovación de tokens.
    """

    token_store.get_refresh_token.return_value = (
        "current-refresh-token"
    )

    token_payload = {
        "access_token": "new-access-token",
        "refresh_token": "new-refresh-token",
        "expires_in": 21600,
    }

    session.post.return_value = (
        create_response(
            status_code=200,
            json_content=token_payload,
        )
    )

    token_store.save.return_value = {
        **token_payload,
        "expires_at": (
            "2026-11-28T12:00:00+00:00"
        ),
    }

    result = auth.refresh_access_token()

    session.post.assert_called_once_with(
        url=(
            "https://api.mercadolibre.com"
            "/oauth/token"
        ),
        data={
            "grant_type": "refresh_token",
            "client_id": "123456789",
            "client_secret": (
                "client-secret-test"
            ),
            "refresh_token": (
                "current-refresh-token"
            ),
        },
        headers={
            "Accept": "application/json",
            "Content-Type": (
                "application/"
                "x-www-form-urlencoded"
            ),
        },
        timeout=30,
    )

    token_store.save.assert_called_once_with(
        token_response=token_payload,
        current_refresh_token=(
            "current-refresh-token"
        ),
    )

    assert (
        result["access_token"]
        == "new-access-token"
    )


def test_get_valid_access_token_uses_saved_token(
    auth: MercadoLibreAuth,
    token_store: MagicMock,
) -> None:
    """
    Verifica el uso de un token todavía válido.
    """

    token_store.exists.return_value = True

    token_store.is_access_token_valid.return_value = (
        True
    )

    token_store.get_access_token.return_value = (
        "valid-access-token"
    )

    access_token = (
        auth.get_valid_access_token()
    )

    assert (
        access_token
        == "valid-access-token"
    )


def test_get_valid_access_token_refreshes_expired_token(
    auth: MercadoLibreAuth,
    token_store: MagicMock,
    session: MagicMock,
) -> None:
    """
    Verifica la renovación automática.
    """

    token_store.exists.return_value = True

    token_store.is_access_token_valid.return_value = (
        False
    )

    token_store.get_refresh_token.return_value = (
        "current-refresh-token"
    )

    session.post.return_value = (
        create_response(
            status_code=200,
            json_content={
                "access_token": (
                    "renewed-access-token"
                ),
                "refresh_token": (
                    "renewed-refresh-token"
                ),
                "expires_in": 21600,
            },
        )
    )

    token_store.save.return_value = {
        "access_token": (
            "renewed-access-token"
        ),
        "refresh_token": (
            "renewed-refresh-token"
        ),
    }

    access_token = (
        auth.get_valid_access_token()
    )

    assert (
        access_token
        == "renewed-access-token"
    )


def test_missing_tokens_require_authorization(
    auth: MercadoLibreAuth,
    token_store: MagicMock,
) -> None:
    """
    Verifica el error cuando no existen tokens.
    """

    token_store.exists.return_value = False

    with pytest.raises(
        MercadoLibreAuthorizationRequiredError,
        match="autorización inicial",
    ):
        auth.get_valid_access_token()


def test_oauth_http_error_does_not_expose_secrets(
    auth: MercadoLibreAuth,
    session: MagicMock,
) -> None:
    """
    Verifica el tratamiento seguro de errores.
    """

    session.post.return_value = (
        create_response(
            status_code=400,
            json_content={
                "error": "invalid_grant",
                "message": (
                    "authorization code invalid"
                ),
            },
        )
    )

    with pytest.raises(
        MercadoLibreOAuthError,
        match="invalid_grant",
    ) as error_info:
        auth.exchange_code_for_tokens(
            authorization_code=(
                "temporary-secret-code"
            )
        )

    error_message = str(
        error_info.value
    )

    assert (
        "temporary-secret-code"
        not in error_message
    )

    assert (
        "client-secret-test"
        not in error_message
    )


def test_oauth_timeout_raises_error(
    auth: MercadoLibreAuth,
    session: MagicMock,
) -> None:
    """
    Verifica el tratamiento de timeout.
    """

    session.post.side_effect = (
        requests.Timeout()
    )

    with pytest.raises(
        MercadoLibreOAuthError,
        match="tiempo máximo",
    ):
        auth.exchange_code_for_tokens(
            authorization_code=(
                "temporary-code"
            )
        )


@pytest.mark.parametrize(
    (
        "client_id",
        "client_secret",
        "redirect_uri",
        "expected_field",
    ),
    [
        (
            "",
            "secret",
            "https://localhost/callback",
            "MERCADO_LIBRE_CLIENT_ID",
        ),
        (
            "123",
            "",
            "https://localhost/callback",
            "MERCADO_LIBRE_CLIENT_SECRET",
        ),
        (
            "123",
            "secret",
            "",
            "MERCADO_LIBRE_REDIRECT_URI",
        ),
    ],
)
def test_missing_oauth_configuration_raises_error(
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    expected_field: str,
) -> None:
    """
    Verifica configuraciones obligatorias.
    """

    with pytest.raises(
        MercadoLibreOAuthError,
        match=expected_field,
    ):
        MercadoLibreAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
        )


def test_close_closes_session(
    auth: MercadoLibreAuth,
    session: MagicMock,
) -> None:
    """
    Verifica el cierre de la sesión HTTP.
    """

    auth.close()

    session.close.assert_called_once()