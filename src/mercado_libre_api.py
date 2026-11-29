"""
Cliente de lectura para las APIs de Mercado Libre.

Centraliza autenticación, configuración HTTP, reintentos,
tratamiento de errores y consumo de endpoints públicos
o autenticados.
"""

import os
from typing import Any

import requests
from dotenv import load_dotenv
from requests import Response, Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config_loader import ConfigLoader
from src.constants import (
    AUTHORIZATION_HEADER,
    BEARER_TOKEN_PREFIX,
    CONTENT_TYPE_HEADER,
    HTTP_FORBIDDEN,
    HTTP_NOT_FOUND,
    HTTP_TOO_MANY_REQUESTS,
    HTTP_UNAUTHORIZED,
    JSON_CONTENT_TYPE,
    RETRYABLE_HTTP_METHODS,
    RETRYABLE_HTTP_STATUS_CODES,
)
from src.exceptions import (
    MercadoLibreAPIError,
    MercadoLibreAuthenticationError,
    MercadoLibreAuthorizationRequiredError,
    MercadoLibreOAuthError,
    MercadoLibreRateLimitError,
    MercadoLibreResourceNotFoundError,
)
from src.logger import setup_logger
from src.mercado_libre_auth import MercadoLibreAuth
from src.token_store import TokenStore


load_dotenv()

logger = setup_logger(__name__)


class MercadoLibreAPI:
    """
    Cliente responsable de las solicitudes de lectura
    realizadas a las APIs de Mercado Libre.
    """

    def __init__(
        self,
        session: Session | None = None,
        auth_client: MercadoLibreAuth | None = None,
        token_store: TokenStore | None = None,
    ) -> None:
        self.config_loader = ConfigLoader()
        self.settings = self.config_loader.load_settings()
        self.endpoints_config = self.config_loader.load_endpoints()

        self.api_settings = self.settings["api"]
        self.base_url = self.endpoints_config["base_url"].rstrip("/")
        self.timeout_seconds = self.api_settings["timeout_seconds"]
        self.max_retries = self.api_settings["max_retries"]
        self.backoff_factor = self.api_settings["backoff_factor"]

        self.access_token = self._normalize_optional_value(
            os.getenv("MERCADO_LIBRE_ACCESS_TOKEN")
        )
        self.client_id = self._normalize_optional_value(
            os.getenv("MERCADO_LIBRE_CLIENT_ID")
        )
        self.client_secret = self._normalize_optional_value(
            os.getenv("MERCADO_LIBRE_CLIENT_SECRET")
        )
        self.redirect_uri = self._normalize_optional_value(
            os.getenv("MERCADO_LIBRE_REDIRECT_URI")
        )

        self.token_store = token_store or TokenStore()
        self.auth_client = auth_client

        if (
            self.auth_client is None
            and self.client_id
            and self.client_secret
            and self.redirect_uri
        ):
            self.auth_client = MercadoLibreAuth(
                client_id=self.client_id,
                client_secret=self.client_secret,
                redirect_uri=self.redirect_uri,
                token_store=self.token_store,
                timeout_seconds=self.timeout_seconds,
            )

        self.session = session or self._create_session()
        self._configure_headers()

    def _create_session(self) -> Session:
        """
        Crea una sesión HTTP reutilizable con una
        política controlada de reintentos.
        """

        retry_policy = Retry(
            total=self.max_retries,
            connect=self.max_retries,
            read=self.max_retries,
            status=self.max_retries,
            other=0,
            allowed_methods=RETRYABLE_HTTP_METHODS,
            status_forcelist=RETRYABLE_HTTP_STATUS_CODES,
            backoff_factor=self.backoff_factor,
            respect_retry_after_header=True,
            raise_on_status=False,
        )

        http_adapter = HTTPAdapter(max_retries=retry_policy)
        session = requests.Session()
        session.mount("https://", http_adapter)
        return session

    def _configure_headers(self) -> None:
        """
        Configura los encabezados HTTP compartidos.

        Authorization se actualiza antes de cada solicitud
        para permitir la renovación automática del token.
        """

        self.session.headers.update({
            CONTENT_TYPE_HEADER: JSON_CONTENT_TYPE,
            "Accept": JSON_CONTENT_TYPE,
        })

    def _get_valid_access_token(self) -> str:
        """
        Obtiene un access token válido.

        Prioridad:
        1. Token informado directamente por variable.
        2. Token administrado por el flujo OAuth.
        """

        if self.access_token:
            return self.access_token

        if self.auth_client is None:
            raise MercadoLibreAuthorizationRequiredError(
                "No existe un access token disponible. "
                "Configure las credenciales OAuth y ejecute "
                "la autorización inicial, o importe tokens válidos."
            )

        try:
            return self.auth_client.get_valid_access_token()
        except (
            MercadoLibreAuthorizationRequiredError,
            MercadoLibreOAuthError,
        ):
            raise
        except Exception as error:
            raise MercadoLibreOAuthError(
                "No fue posible obtener un access token válido."
            ) from error

    def _update_authorization_header(self) -> None:
        """
        Actualiza Authorization antes de cada solicitud.
        """

        access_token = self._get_valid_access_token()
        self.session.headers[AUTHORIZATION_HEADER] = (
            f"{BEARER_TOKEN_PREFIX} {access_token}"
        )

    def _build_url(
        self,
        endpoint_name: str,
        **path_parameters: str,
    ) -> str:
        """
        Construye una URL a partir de un endpoint configurado.
        """

        endpoint = self.config_loader.get_endpoint(endpoint_name)

        if path_parameters:
            try:
                endpoint = endpoint.format(**path_parameters)
            except KeyError as error:
                raise MercadoLibreAPIError(
                    message=(
                        "No fue posible construir el endpoint solicitado."
                    ),
                    endpoint_name=endpoint_name,
                ) from error

        return f"{self.base_url}{endpoint}"

    def _request(
        self,
        endpoint_name: str,
        params: dict[str, Any] | None = None,
        **path_parameters: str,
    ) -> Any:
        """
        Ejecuta una solicitud GET y procesa su respuesta.
        """

        url = self._build_url(endpoint_name, **path_parameters)

        logger.info(
            "Ejecutando solicitud GET. Endpoint: %s",
            endpoint_name,
        )

        self._update_authorization_header()

        try:
            response = self.session.get(
                url=url,
                params=params,
                timeout=self.timeout_seconds,
            )
        except requests.Timeout as error:
            raise MercadoLibreAPIError(
                message="La solicitud superó el tiempo máximo permitido.",
                endpoint_name=endpoint_name,
            ) from error
        except requests.ConnectionError as error:
            raise MercadoLibreAPIError(
                message=(
                    "No fue posible establecer conexión con Mercado Libre."
                ),
                endpoint_name=endpoint_name,
            ) from error
        except requests.RequestException as error:
            raise MercadoLibreAPIError(
                message="Ocurrió un error durante la solicitud HTTP.",
                endpoint_name=endpoint_name,
            ) from error

        logger.info(
            "Solicitud finalizada. Endpoint: %s. Status code: %s",
            endpoint_name,
            response.status_code,
        )

        self._raise_for_status(
            response=response,
            endpoint_name=endpoint_name,
        )

        try:
            return response.json()
        except requests.JSONDecodeError as error:
            raise MercadoLibreAPIError(
                message=(
                    "La API retornó una respuesta que no contiene "
                    "un JSON válido."
                ),
                status_code=response.status_code,
                endpoint_name=endpoint_name,
            ) from error

    def _raise_for_status(
        self,
        response: Response,
        endpoint_name: str,
    ) -> None:
        """
        Convierte respuestas HTTP inválidas en excepciones específicas.
        """

        status_code = response.status_code

        if response.ok:
            return

        api_message = self._extract_error_message(response)

        if status_code in {HTTP_UNAUTHORIZED, HTTP_FORBIDDEN}:
            raise MercadoLibreAuthenticationError(
                message=api_message,
                status_code=status_code,
                endpoint_name=endpoint_name,
            )

        if status_code == HTTP_NOT_FOUND:
            raise MercadoLibreResourceNotFoundError(
                message=api_message,
                status_code=status_code,
                endpoint_name=endpoint_name,
            )

        if status_code == HTTP_TOO_MANY_REQUESTS:
            raise MercadoLibreRateLimitError(
                message=api_message,
                status_code=status_code,
                endpoint_name=endpoint_name,
            )

        raise MercadoLibreAPIError(
            message=api_message,
            status_code=status_code,
            endpoint_name=endpoint_name,
        )

    @staticmethod
    def _extract_error_message(response: Response) -> str:
        """
        Extrae un mensaje seguro sin registrar credenciales.
        """

        default_message = "La API de Mercado Libre retornó un error."

        try:
            error_body = response.json()
        except requests.JSONDecodeError:
            return default_message

        if not isinstance(error_body, dict):
            return default_message

        message = error_body.get("message")
        error_code = error_body.get("error")
        message_parts = []

        if isinstance(message, str):
            message_parts.append(message)

        if isinstance(error_code, str):
            message_parts.append(f"error={error_code}")

        return " | ".join(message_parts) if message_parts else default_message

    def search_products(
        self,
        site_id: str,
        product_name: str,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        """
        Busca publicaciones mediante una consulta textual.
        """

        response = self._request(
            endpoint_name="search",
            params={
                "q": product_name,
                "limit": limit,
                "offset": offset,
            },
            site_id=site_id,
        )

        if not isinstance(response, dict):
            raise MercadoLibreAPIError(
                message="La búsqueda no retornó la estructura esperada.",
                endpoint_name="search",
            )

        return response

    def get_items_bulk(
        self,
        item_ids: list[str],
    ) -> list[dict[str, Any]]:
        """
        Obtiene múltiples publicaciones en una solicitud.
        """

        normalized_ids = self._normalize_ids(
            identifiers=item_ids,
            resource_name="publicaciones",
        )

        response = self._request(
            endpoint_name="items_bulk",
            params={"ids": ",".join(normalized_ids)},
        )

        if not isinstance(response, list):
            raise MercadoLibreAPIError(
                message=(
                    "La consulta masiva de publicaciones no retornó una lista."
                ),
                endpoint_name="items_bulk",
            )

        return response

    def get_users_bulk(
        self,
        user_ids: list[str | int],
    ) -> list[dict[str, Any]]:
        """
        Obtiene múltiples vendedores en una solicitud.
        """

        normalized_ids = self._normalize_ids(
            identifiers=[str(user_id) for user_id in user_ids],
            resource_name="vendedores",
        )

        response = self._request(
            endpoint_name="users_bulk",
            params={"ids": ",".join(normalized_ids)},
        )

        if not isinstance(response, list):
            raise MercadoLibreAPIError(
                message=(
                    "La consulta masiva de vendedores no retornó una lista."
                ),
                endpoint_name="users_bulk",
            )

        return response

    def get_currencies(self) -> list[dict[str, Any]]:
        """
        Obtiene las monedas disponibles.
        """

        response = self._request(endpoint_name="currencies")

        if not isinstance(response, list):
            raise MercadoLibreAPIError(
                message="La consulta de monedas no retornó una lista.",
                endpoint_name="currencies",
            )

        return response

    def get_currency_conversion(
        self,
        source_currency: str,
        target_currency: str,
    ) -> dict[str, Any]:
        """
        Obtiene la tasa de conversión entre dos monedas.
        """

        response = self._request(
            endpoint_name="currency_conversion",
            params={
                "from": source_currency,
                "to": target_currency,
            },
        )

        if not isinstance(response, dict):
            raise MercadoLibreAPIError(
                message=(
                    "La conversión monetaria no retornó "
                    "la estructura esperada."
                ),
                endpoint_name="currency_conversion",
            )

        return response

    @staticmethod
    def _normalize_ids(
        identifiers: list[str],
        resource_name: str,
    ) -> list[str]:
        """
        Elimina identificadores vacíos y duplicados.
        """

        normalized_ids = []
        seen_identifiers = set()

        for identifier in identifiers:
            normalized_identifier = str(identifier).strip()

            if (
                not normalized_identifier
                or normalized_identifier in seen_identifiers
            ):
                continue

            seen_identifiers.add(normalized_identifier)
            normalized_ids.append(normalized_identifier)

        if not normalized_ids:
            raise MercadoLibreAPIError(
                message=(
                    f"No se recibieron identificadores válidos "
                    f"de {resource_name}."
                )
            )

        return normalized_ids

    @staticmethod
    def _normalize_optional_value(value: Any) -> str | None:
        """
        Normaliza una configuración opcional.
        """

        if not isinstance(value, str):
            return None

        normalized_value = value.strip()
        return normalized_value or None

    def close(self) -> None:
        """
        Cierra las sesiones HTTP utilizadas.
        """

        self.session.close()

        if self.auth_client is not None and hasattr(
            self.auth_client,
            "close",
        ):
            self.auth_client.close()

    def __enter__(self) -> "MercadoLibreAPI":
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
        Cierra la sesión al salir del context manager.
        """

        self.close()
