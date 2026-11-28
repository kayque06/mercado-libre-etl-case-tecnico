"""
Cliente de lectura para las APIs de Mercado Libre.

Centraliza autenticación, configuración HTTP, reintentos,
tratamiento de errores y consumo de endpoints públicos
o autenticados.
"""

import os
from typing import Any

import requests
from requests import Response, Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv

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
    MercadoLibreRateLimitError,
    MercadoLibreResourceNotFoundError,
)
from src.logger import setup_logger

load_dotenv()

logger = setup_logger(
    __name__
)


class MercadoLibreAPI:
    """
    Cliente responsable de las solicitudes de lectura
    realizadas a las APIs de Mercado Libre.
    """

    def __init__(
        self,
        session: Session | None = None
    ) -> None:
        self.config_loader = (
            ConfigLoader()
        )

        self.settings = (
            self.config_loader
            .load_settings()
        )

        self.endpoints_config = (
            self.config_loader
            .load_endpoints()
        )

        self.api_settings = (
            self.settings["api"]
        )

        self.base_url = (
            self.endpoints_config[
                "base_url"
            ].rstrip("/")
        )

        self.timeout_seconds = (
            self.api_settings[
                "timeout_seconds"
            ]
        )

        self.max_retries = (
            self.api_settings[
                "max_retries"
            ]
        )

        self.backoff_factor = (
            self.api_settings[
                "backoff_factor"
            ]
        )

        self.access_token = (
            os.getenv(
                "MERCADO_LIBRE_ACCESS_TOKEN"
            )
        )

        if session is None:
            self.session = (
                self._create_session()
            )
        else:
            self.session = session

        self._configure_headers()

    def _create_session(
        self
    ) -> Session:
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
            allowed_methods=(
                RETRYABLE_HTTP_METHODS
            ),
            status_forcelist=(
                RETRYABLE_HTTP_STATUS_CODES
            ),
            backoff_factor=(
                self.backoff_factor
            ),
            respect_retry_after_header=True,
            raise_on_status=False,
        )

        http_adapter = HTTPAdapter(
            max_retries=retry_policy
        )

        session = requests.Session()

        session.mount(
            "https://",
            http_adapter
        )

        return session

    def _configure_headers(
        self
    ) -> None:
        """
        Configura los encabezados compartidos.

        El token se envía exclusivamente en el encabezado
        Authorization y nunca como parámetro de la URL.
        """

        headers = {
            CONTENT_TYPE_HEADER:
                JSON_CONTENT_TYPE,
            "Accept":
                JSON_CONTENT_TYPE,
        }

        if self.access_token:
            headers[
                AUTHORIZATION_HEADER
            ] = (
                f"{BEARER_TOKEN_PREFIX} "
                f"{self.access_token}"
            )

        self.session.headers.update(
            headers
        )

    def _build_url(
        self,
        endpoint_name: str,
        **path_parameters: str
    ) -> str:
        """
        Construye una URL a partir de un endpoint
        configurado.
        """

        endpoint = (
            self.config_loader.get_endpoint(
                endpoint_name
            )
        )

        if path_parameters:
            try:
                endpoint = endpoint.format(
                    **path_parameters
                )

            except KeyError as error:
                raise MercadoLibreAPIError(
                    message=(
                        "No fue posible construir "
                        "el endpoint solicitado."
                    ),
                    endpoint_name=endpoint_name,
                ) from error

        return (
            f"{self.base_url}"
            f"{endpoint}"
        )

    def _request(
        self,
        endpoint_name: str,
        params: dict[str, Any] | None = None,
        **path_parameters: str
    ) -> Any:
        """
        Ejecuta una solicitud GET y procesa su respuesta.
        """

        url = self._build_url(
            endpoint_name,
            **path_parameters
        )

        logger.info(
            "Ejecutando solicitud GET. "
            f"Endpoint: {endpoint_name}"
        )

        try:
            response = self.session.get(
                url=url,
                params=params,
                timeout=self.timeout_seconds,
            )

        except requests.Timeout as error:
            raise MercadoLibreAPIError(
                message=(
                    "La solicitud superó el "
                    "tiempo máximo permitido."
                ),
                endpoint_name=endpoint_name,
            ) from error

        except requests.ConnectionError as error:
            raise MercadoLibreAPIError(
                message=(
                    "No fue posible establecer "
                    "conexión con Mercado Libre."
                ),
                endpoint_name=endpoint_name,
            ) from error

        except requests.RequestException as error:
            raise MercadoLibreAPIError(
                message=(
                    "Ocurrió un error durante "
                    "la solicitud HTTP."
                ),
                endpoint_name=endpoint_name,
            ) from error

        logger.info(
            "Solicitud finalizada. "
            f"Endpoint: {endpoint_name}. "
            f"Status code: "
            f"{response.status_code}"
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
                    "La API retornó una respuesta "
                    "que no contiene un JSON válido."
                ),
                status_code=(
                    response.status_code
                ),
                endpoint_name=endpoint_name,
            ) from error

    def _raise_for_status(
        self,
        response: Response,
        endpoint_name: str
    ) -> None:
        """
        Convierte respuestas HTTP inválidas en
        excepciones específicas de la aplicación.
        """

        status_code = (
            response.status_code
        )

        if response.ok:
            return

        api_message = (
            self._extract_error_message(
                response
            )
        )

        if status_code in {
            HTTP_UNAUTHORIZED,
            HTTP_FORBIDDEN,
        }:
            raise (
                MercadoLibreAuthenticationError(
                    message=api_message,
                    status_code=status_code,
                    endpoint_name=(
                        endpoint_name
                    ),
                )
            )

        if (
            status_code
            == HTTP_NOT_FOUND
        ):
            raise (
                MercadoLibreResourceNotFoundError(
                    message=api_message,
                    status_code=status_code,
                    endpoint_name=(
                        endpoint_name
                    ),
                )
            )

        if (
            status_code
            == HTTP_TOO_MANY_REQUESTS
        ):
            raise (
                MercadoLibreRateLimitError(
                    message=api_message,
                    status_code=status_code,
                    endpoint_name=(
                        endpoint_name
                    ),
                )
            )

        raise MercadoLibreAPIError(
            message=api_message,
            status_code=status_code,
            endpoint_name=endpoint_name,
        )

    @staticmethod
    def _extract_error_message(
        response: Response
    ) -> str:
        """
        Extrae un mensaje seguro desde una respuesta
        de error sin registrar credenciales.
        """

        default_message = (
            "La API de Mercado Libre "
            "retornó un error."
        )

        try:
            error_body = response.json()

        except requests.JSONDecodeError:
            return default_message

        if not isinstance(
            error_body,
            dict
        ):
            return default_message

        message = error_body.get(
            "message"
        )

        error_code = error_body.get(
            "error"
        )

        message_parts = []

        if isinstance(message, str):
            message_parts.append(
                message
            )

        if isinstance(error_code, str):
            message_parts.append(
                f"error={error_code}"
            )

        if not message_parts:
            return default_message

        return " | ".join(
            message_parts
        )

    def search_products(
        self,
        site_id: str,
        product_name: str,
        limit: int,
        offset: int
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

        if not isinstance(
            response,
            dict
        ):
            raise MercadoLibreAPIError(
                message=(
                    "La búsqueda no retornó "
                    "la estructura esperada."
                ),
                endpoint_name="search",
            )

        return response

    def get_items_bulk(
        self,
        item_ids: list[str]
    ) -> list[dict[str, Any]]:
        """
        Obtiene múltiples publicaciones en una
        única solicitud.
        """

        normalized_ids = self._normalize_ids(
            identifiers=item_ids,
            resource_name="publicaciones",
        )

        response = self._request(
            endpoint_name="items_bulk",
            params={
                "ids": ",".join(
                    normalized_ids
                )
            },
        )

        if not isinstance(
            response,
            list
        ):
            raise MercadoLibreAPIError(
                message=(
                    "La consulta masiva de "
                    "publicaciones no retornó "
                    "una lista."
                ),
                endpoint_name="items_bulk",
            )

        return response

    def get_users_bulk(
        self,
        user_ids: list[str | int]
    ) -> list[dict[str, Any]]:
        """
        Obtiene múltiples vendedores en una
        única solicitud.
        """

        normalized_ids = self._normalize_ids(
            identifiers=[
                str(user_id)
                for user_id in user_ids
            ],
            resource_name="vendedores",
        )

        response = self._request(
            endpoint_name="users_bulk",
            params={
                "ids": ",".join(
                    normalized_ids
                )
            },
        )

        if not isinstance(
            response,
            list
        ):
            raise MercadoLibreAPIError(
                message=(
                    "La consulta masiva de "
                    "vendedores no retornó "
                    "una lista."
                ),
                endpoint_name="users_bulk",
            )

        return response

    def get_currencies(
        self
    ) -> list[dict[str, Any]]:
        """
        Obtiene las monedas disponibles.
        """

        response = self._request(
            endpoint_name="currencies"
        )

        if not isinstance(
            response,
            list
        ):
            raise MercadoLibreAPIError(
                message=(
                    "La consulta de monedas "
                    "no retornó una lista."
                ),
                endpoint_name="currencies",
            )

        return response

    def get_currency_conversion(
        self,
        source_currency: str,
        target_currency: str
    ) -> dict[str, Any]:
        """
        Obtiene la tasa de conversión entre dos monedas.
        """

        response = self._request(
            endpoint_name=(
                "currency_conversion"
            ),
            params={
                "from": source_currency,
                "to": target_currency,
            },
        )

        if not isinstance(
            response,
            dict
        ):
            raise MercadoLibreAPIError(
                message=(
                    "La conversión monetaria "
                    "no retornó la estructura "
                    "esperada."
                ),
                endpoint_name=(
                    "currency_conversion"
                ),
            )

        return response

    @staticmethod
    def _normalize_ids(
        identifiers: list[str],
        resource_name: str
    ) -> list:
        """
        Elimina identificadores vacíos y duplicados,
        preservando el orden original.
        """

        normalized_ids = []

        seen_identifiers = set()

        for identifier in identifiers:
            normalized_identifier = (
                str(identifier).strip()
            )

            if (
                not normalized_identifier
                or normalized_identifier
                in seen_identifiers
            ):
                continue

            seen_identifiers.add(
                normalized_identifier
            )

            normalized_ids.append(
                normalized_identifier
            )

        if not normalized_ids:
            raise MercadoLibreAPIError(
                message=(
                    f"No se recibieron identificadores "
                    f"válidos de {resource_name}."
                )
            )

        return normalized_ids

    def close(
        self
    ) -> None:
        """
        Cierra la sesión HTTP.
        """

        self.session.close()

    def __enter__(
        self
    ) -> "MercadoLibreAPI":
        """
        Permite utilizar el cliente como context manager.
        """

        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any
    ) -> None:
        """
        Cierra la sesión al salir del context manager.
        """

        self.close()