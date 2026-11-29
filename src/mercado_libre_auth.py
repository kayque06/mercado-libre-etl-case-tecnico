"""
Cliente OAuth para la autenticación de Mercado Libre.

Administra la URL de autorización, el intercambio del
authorization code, la renovación de tokens y la obtención
de un access token válido.
"""

import secrets
from typing import Any
from urllib.parse import urlencode

import requests
from requests import Session

from src.exceptions import (
    MercadoLibreAuthorizationRequiredError,
    MercadoLibreOAuthError,
    TokenStoreError,
)
from src.token_store import TokenStore


class MercadoLibreAuth:
    """
    Administra el flujo OAuth de Mercado Libre.
    """

    DEFAULT_AUTHORIZATION_URL = (
        "https://auth.mercadolibre.com.ar/authorization"
    )

    DEFAULT_TOKEN_URL = (
        "https://api.mercadolibre.com/oauth/token"
    )

    def __init__(
        self,
        client_id: str | None,
        client_secret: str | None,
        redirect_uri: str | None,
        token_store: TokenStore | None = None,
        session: Session | None = None,
        authorization_url: str = (
            DEFAULT_AUTHORIZATION_URL
        ),
        token_url: str = DEFAULT_TOKEN_URL,
        timeout_seconds: int = 30,
    ) -> None:
        self.client_id = self._normalize_required_value(
            client_id,
            "MERCADO_LIBRE_CLIENT_ID",
        )

        self.client_secret = (
            self._normalize_required_value(
                client_secret,
                "MERCADO_LIBRE_CLIENT_SECRET",
            )
        )

        self.redirect_uri = (
            self._normalize_required_value(
                redirect_uri,
                "MERCADO_LIBRE_REDIRECT_URI",
            )
        )

        self.authorization_url = (
            self._validate_https_url(
                authorization_url,
                "authorization_url",
            )
        )

        self.token_url = self._validate_https_url(
            token_url,
            "token_url",
        )

        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or timeout_seconds <= 0
        ):
            raise MercadoLibreOAuthError(
                "El timeout OAuth debe ser un "
                "número entero positivo."
            )

        self.timeout_seconds = timeout_seconds

        self.token_store = (
            token_store
            or TokenStore()
        )

        self.session = (
            session
            or requests.Session()
        )

    @staticmethod
    def generate_state() -> str:
        """
        Genera un valor state criptográficamente seguro.
        """

        return secrets.token_urlsafe(
            32
        )

    def build_authorization_url(
        self,
        state: str,
    ) -> str:
        """
        Construye la URL para iniciar la autorización.
        """

        normalized_state = (
            self._normalize_required_value(
                state,
                "state",
            )
        )

        query_parameters = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "state": normalized_state,
        }

        return (
            f"{self.authorization_url}"
            f"?{urlencode(query_parameters)}"
        )

    @staticmethod
    def validate_state(
        expected_state: str,
        received_state: str | None,
    ) -> None:
        """
        Valida el valor state recibido en el callback.
        """

        if (
            not received_state
            or not secrets.compare_digest(
                expected_state,
                received_state,
            )
        ):
            raise MercadoLibreOAuthError(
                "El parámetro state recibido "
                "no es válido."
            )

    def exchange_code_for_tokens(
        self,
        authorization_code: str,
    ) -> dict[str, Any]:
        """
         Intercambia un authorization code por tokens.

        El authorization code se utiliza solamente durante
        esta operación y no es guardado.
        """

        normalized_code = (
            self._normalize_required_value(
                authorization_code,
                "authorization_code",
            )
        )

        token_response = self._request_tokens({
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": normalized_code,
            "redirect_uri": self.redirect_uri,
        })

        return self.token_store.save(
            token_response
        )

    def refresh_access_token(
        self,
        refresh_token: str | None = None,
    ) -> dict[str, Any]:
        """
        Renueva los tokens mediante el refresh token.

        Si Mercado Libre retorna un nuevo refresh token,
        el TokenStore sustituye el valor anterior.
        """

        current_refresh_token = (
            refresh_token
            or self.token_store.get_refresh_token()
        )

        current_refresh_token = (
            self._normalize_required_value(
                current_refresh_token,
                "refresh_token",
            )
        )

        token_response = self._request_tokens({
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": (
                current_refresh_token
            ),
        })

        return self.token_store.save(
            token_response=token_response,
            current_refresh_token=(
                current_refresh_token
            ),
        )

    def get_valid_access_token(self) -> str:
        """
        Retorna un access token válido.

        Si el access token expiró, intenta renovarlo
        automáticamente utilizando el refresh token.
        """

        if not self.token_store.exists():
            raise (
                MercadoLibreAuthorizationRequiredError(
                    "No existen tokens OAuth. "
                    "Ejecute la autorización inicial "
                    "o importe credenciales válidas."
                )
            )

        if (
            self.token_store
            .is_access_token_valid()
        ):
            return (
                self.token_store
                .get_access_token()
            )

        try:
            refreshed_data = (
                self.refresh_access_token()
            )

        except TokenStoreError as error:
            raise (
                MercadoLibreAuthorizationRequiredError(
                    "No fue posible obtener un "
                    "refresh token válido. "
                    "Es necesario autorizar nuevamente."
                )
            ) from error

        return refreshed_data[
            "access_token"
        ]

    def _request_tokens(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Ejecuta una solicitud segura a /oauth/token.
        """

        try:
            response = self.session.post(
                url=self.token_url,
                data=payload,
                headers={
                    "Accept": "application/json",
                    "Content-Type": (
                        "application/"
                        "x-www-form-urlencoded"
                    ),
                },
                timeout=self.timeout_seconds,
            )

        except requests.Timeout as error:
            raise MercadoLibreOAuthError(
                "La solicitud OAuth superó el "
                "tiempo máximo permitido."
            ) from error

        except requests.ConnectionError as error:
            raise MercadoLibreOAuthError(
                "No fue posible establecer conexión "
                "con el servicio OAuth."
            ) from error

        except requests.RequestException as error:
            raise MercadoLibreOAuthError(
                "Ocurrió un error durante la "
                "solicitud OAuth."
            ) from error

        if not response.ok:
            safe_error_message = (
                self._extract_safe_error(
                    response
                )
            )

            raise MercadoLibreOAuthError(
                "Mercado Libre rechazó la solicitud "
                f"OAuth: {safe_error_message}. "
                f"status_code={response.status_code}"
            )

        try:
            token_response = response.json()

        except requests.JSONDecodeError as error:
            raise MercadoLibreOAuthError(
                "La respuesta OAuth no contiene "
                "un JSON válido."
            ) from error

        if not isinstance(
            token_response,
            dict,
        ):
            raise MercadoLibreOAuthError(
                "La respuesta OAuth no contiene "
                "la estructura esperada."
            )

        return token_response

    @staticmethod
    def _extract_safe_error(
        response: requests.Response,
    ) -> str:
        """
        Extrae un error sin exponer tokens o secrets.
        """

        try:
            error_body = response.json()

        except requests.JSONDecodeError:
            return "error no identificado"

        if not isinstance(
            error_body,
            dict,
        ):
            return "error no identificado"

        error_code = error_body.get(
            "error"
        )

        error_message = error_body.get(
            "message"
        )

        if isinstance(
            error_code,
            str,
        ):
            return error_code

        if isinstance(
            error_message,
            str,
        ):
            return error_message

        return "error no identificado"

    @staticmethod
    def _normalize_required_value(
        value: Any,
        field_name: str,
    ) -> str:
        """
        Valida un valor obligatorio sin mostrarlo.
        """

        if (
            not isinstance(value, str)
            or not value.strip()
        ):
            raise MercadoLibreOAuthError(
                f"La configuración {field_name} "
                "es obligatoria."
            )

        return value.strip()

    @staticmethod
    def _validate_https_url(
        value: str,
        field_name: str,
    ) -> str:
        """
        Valida que una URL OAuth utilice HTTPS.
        """

        normalized_value = (
            MercadoLibreAuth
            ._normalize_required_value(
                value,
                field_name,
            )
        )

        if not normalized_value.startswith(
            "https://"
        ):
            raise MercadoLibreOAuthError(
                f"La configuración {field_name} "
                "debe utilizar HTTPS."
            )

        return normalized_value

    def close(self) -> None:
        """
        Cierra la sesión HTTP.
        """

        self.session.close()

    def __enter__(
        self,
    ) -> "MercadoLibreAuth":
        """
        Permite utilizar el cliente como context manager.
        """

        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        """
        Cierra la sesión al salir del contexto.
        """

        self.close()