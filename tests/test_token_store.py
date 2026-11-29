"""
Pruebas automatizadas para el almacenamiento
local de tokens OAuth.
"""

import json
from datetime import (
    datetime,
    timedelta,
    timezone,
)
from pathlib import Path

import pytest

from src.exceptions import TokenStoreError
from src.token_store import TokenStore


@pytest.fixture
def token_file(
    tmp_path: Path,
) -> Path:
    """
    Retorna un archivo temporal de tokens.
    """

    return (
        tmp_path
        / ".secrets"
        / "mercado_libre_tokens.json"
    )


@pytest.fixture
def token_store(
    token_file: Path,
) -> TokenStore:
    """
    Crea un TokenStore temporal.
    """

    return TokenStore(
        file_path=token_file,
        expiration_margin_seconds=0,
    )


@pytest.fixture
def valid_token_response() -> dict:
    """
    Retorna una respuesta OAuth simulada.
    """

    return {
        "access_token": "access-token-test",
        "refresh_token": "refresh-token-test",
        "token_type": "Bearer",
        "expires_in": 21600,
        "user_id": 123456789,
        "scope": "read offline_access",
    }


def test_store_does_not_exist_initially(
    token_store: TokenStore,
) -> None:
    """
    Verifica el estado inicial.
    """

    assert token_store.exists() is False


def test_save_creates_token_file(
    token_store: TokenStore,
    valid_token_response: dict,
) -> None:
    """
    Verifica la persistencia de tokens.
    """

    saved_data = token_store.save(
        valid_token_response
    )

    assert token_store.exists() is True

    assert (
        saved_data["access_token"]
        == "access-token-test"
    )

    assert (
        saved_data["refresh_token"]
        == "refresh-token-test"
    )

    assert (
        saved_data["expires_in"]
        == 21600
    )

    assert "expires_at" in saved_data
    assert "updated_at" in saved_data


def test_load_returns_saved_tokens(
    token_store: TokenStore,
    valid_token_response: dict,
) -> None:
    """
    Verifica la lectura del archivo.
    """

    token_store.save(
        valid_token_response
    )

    loaded_data = (
        token_store.load()
    )

    assert (
        loaded_data["access_token"]
        == "access-token-test"
    )

    assert (
        loaded_data["user_id"]
        == 123456789
    )


def test_valid_access_token_is_detected(
    token_store: TokenStore,
    valid_token_response: dict,
) -> None:
    """
    Verifica un access token válido.
    """

    token_store.save(
        valid_token_response
    )

    assert (
        token_store.is_access_token_valid()
        is True
    )

    assert (
        token_store.get_access_token()
        == "access-token-test"
    )


def test_expired_access_token_is_detected(
    token_store: TokenStore,
    token_file: Path,
) -> None:
    """
    Verifica la detección de expiración.
    """

    token_file.parent.mkdir(
        parents=True
    )

    expired_at = (
        datetime.now(
            timezone.utc
        )
        - timedelta(
            minutes=1
        )
    )

    token_file.write_text(
        json.dumps({
            "access_token": "expired-token",
            "refresh_token": "refresh-token",
            "expires_at": (
                expired_at.isoformat()
            ),
        }),
        encoding="utf-8",
    )

    assert (
        token_store.is_access_token_valid()
        is False
    )

    with pytest.raises(
        TokenStoreError,
        match="expirado",
    ):
        token_store.get_access_token()


def test_save_preserves_current_refresh_token(
    token_store: TokenStore,
) -> None:
    """
    Verifica la conservación del refresh token
    cuando la respuesta no incluye uno nuevo.
    """

    saved_data = token_store.save(
        token_response={
            "access_token": "new-access-token",
            "expires_in": 21600,
        },
        current_refresh_token=(
            "current-refresh-token"
        ),
    )

    assert (
        saved_data["refresh_token"]
        == "current-refresh-token"
    )


def test_save_replaces_refresh_token(
    token_store: TokenStore,
) -> None:
    """
    Verifica la rotación del refresh token.
    """

    saved_data = token_store.save(
        token_response={
            "access_token": "new-access-token",
            "refresh_token": (
                "new-refresh-token"
            ),
            "expires_in": 21600,
        },
        current_refresh_token=(
            "old-refresh-token"
        ),
    )

    assert (
        saved_data["refresh_token"]
        == "new-refresh-token"
    )


def test_import_tokens(
    token_store: TokenStore,
) -> None:
    """
    Verifica la importación de tokens externos.
    """

    saved_data = (
        token_store.import_tokens(
            access_token=(
                "provided-access-token"
            ),
            refresh_token=(
                "provided-refresh-token"
            ),
            expires_in=3600,
            user_id=987654321,
        )
    )

    assert (
        saved_data["access_token"]
        == "provided-access-token"
    )

    assert (
        saved_data["refresh_token"]
        == "provided-refresh-token"
    )


def test_clear_removes_token_file(
    token_store: TokenStore,
    valid_token_response: dict,
) -> None:
    """
    Verifica la eliminación de tokens.
    """

    token_store.save(
        valid_token_response
    )

    token_store.clear()

    assert token_store.exists() is False


def test_load_without_file_raises_error(
    token_store: TokenStore,
) -> None:
    """
    Verifica el error cuando no existen tokens.
    """

    with pytest.raises(
        TokenStoreError,
        match="No existen tokens",
    ):
        token_store.load()


@pytest.mark.parametrize(
    "invalid_expires_in",
    [
        None,
        "",
        0,
        -1,
        True,
    ],
)
def test_invalid_expires_in_raises_error(
    token_store: TokenStore,
    invalid_expires_in,
) -> None:
    """
    Verifica valores inválidos de expiración.
    """

    with pytest.raises(
        TokenStoreError,
        match="expires_in",
    ):
        token_store.save({
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_in": invalid_expires_in,
        })


def test_invalid_json_raises_error(
    token_store: TokenStore,
    token_file: Path,
) -> None:
    """
    Verifica un archivo JSON inválido.
    """

    token_file.parent.mkdir(
        parents=True
    )

    token_file.write_text(
        "{json-invalido",
        encoding="utf-8",
    )

    with pytest.raises(
        TokenStoreError,
        match="JSON válido",
    ):
        token_store.load()