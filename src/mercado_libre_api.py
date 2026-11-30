"""Cliente HTTP simples para os endpoints de leitura do case."""

import os
from typing import Any

import requests
from requests import Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config_loader import ConfigLoader
from src.exceptions import (
    MercadoLibreAPIError,
    MercadoLibreAuthenticationError,
    MercadoLibreRateLimitError,
    MercadoLibreResourceNotFoundError,
)


class MercadoLibreAPI:
    """Realiza chamadas de leitura à API do Mercado Livre."""

    def __init__(self, session: Session | None = None) -> None:
        config = ConfigLoader()
        settings = config.load_settings()
        endpoint_config = config.load_endpoints()

        api_settings = settings["api"]

        self.base_url = endpoint_config["base_url"].rstrip("/")
        self.endpoints = endpoint_config["endpoints"]
        self.timeout = api_settings["timeout_seconds"]
        self.timeout_seconds = self.timeout
        self.max_retries = api_settings["max_retries"]
        self.backoff_factor = api_settings["backoff_factor"]
        self.token = os.getenv("MERCADO_LIBRE_ACCESS_TOKEN")
        self.session = session or self._create_session()

        self._configure_headers()

    def _create_session(self) -> Session:
        """Cria uma sessão HTTP com política simples de retentativas."""

        retry = Retry(
            total=self.max_retries,
            connect=self.max_retries,
            read=self.max_retries,
            status=self.max_retries,
            backoff_factor=self.backoff_factor,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
            respect_retry_after_header=True,
            raise_on_status=False,
        )

        session = requests.Session()
        session.mount(
            "https://",
            HTTPAdapter(max_retries=retry),
        )
        return session

    def _configure_headers(self) -> None:
        """Configura os cabeçalhos compartilhados sem expor o token."""

        headers = {
            "Accept": "application/json",
        }

        if self.token:
            headers["Authorization"] = (
                f"Bearer {self.token}"
            )

        self.session.headers.update(headers)

    def _get(
        self,
        endpoint_name: str,
        params: dict[str, Any] | None = None,
        site_id: str | None = None,
    ) -> Any:
        """Executa uma chamada GET e trata os principais erros HTTP."""

        path = self.endpoints[endpoint_name]

        if site_id:
            path = path.format(site_id=site_id)

        try:
            response = self.session.get(
                url=f"{self.base_url}{path}",
                params=params,
                timeout=self.timeout,
            )
        except requests.Timeout as error:
            raise MercadoLibreAPIError(
                message="A chamada à API excedeu o tempo limite.",
                endpoint_name=endpoint_name,
            ) from error
        except requests.ConnectionError as error:
            raise MercadoLibreAPIError(
                message="Não foi possível conectar à API.",
                endpoint_name=endpoint_name,
            ) from error
        except requests.RequestException as error:
            raise MercadoLibreAPIError(
                message="Falha durante a chamada à API.",
                endpoint_name=endpoint_name,
            ) from error

        if not response.ok:
            message = self._extract_error_message(response)
            error_arguments = {
                "message": message,
                "status_code": response.status_code,
                "endpoint_name": endpoint_name,
            }

            if response.status_code in {401, 403}:
                raise MercadoLibreAuthenticationError(
                    **error_arguments
                )

            if response.status_code == 404:
                raise MercadoLibreResourceNotFoundError(
                    **error_arguments
                )

            if response.status_code == 429:
                raise MercadoLibreRateLimitError(
                    **error_arguments
                )

            raise MercadoLibreAPIError(
                **error_arguments
            )

        try:
            return response.json()
        except ValueError as error:
            raise MercadoLibreAPIError(
                message="A API não retornou um JSON válido.",
                status_code=response.status_code,
                endpoint_name=endpoint_name,
            ) from error

    @staticmethod
    def _extract_error_message(
        response: requests.Response,
    ) -> str:
        """Obtém uma mensagem segura do corpo da resposta."""

        try:
            body = response.json()
        except ValueError:
            return "A API do Mercado Livre retornou um erro."

        if not isinstance(body, dict):
            return "A API do Mercado Livre retornou um erro."

        message = body.get("message")
        error_code = body.get("error")
        parts = []

        if isinstance(message, str) and message.strip():
            parts.append(message.strip())

        if isinstance(error_code, str) and error_code.strip():
            parts.append(f"error={error_code.strip()}")

        return (
            " | ".join(parts)
            or "A API do Mercado Livre retornou um erro."
        )

    def search_products(
        self,
        site_id: str,
        product_name: str,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        """Busca publicações pelo nome do produto."""

        response = self._get(
            endpoint_name="search",
            params={
                "q": product_name,
                "condition": "new",
                "limit": limit,
                "offset": offset,
            },
            site_id=site_id,
        )

        if not isinstance(response, dict):
            raise MercadoLibreAPIError(
                message="A busca não retornou um objeto JSON.",
                endpoint_name="search",
            )

        return response

    def search_catalog_products(
        self,
        site_id: str,
        search_query: str,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        """Busca o produto correspondente no catálogo."""

        response = self._get(
            endpoint_name="products_search",
            params={
                "site_id": site_id,
                "q": search_query,
                "status": "active",
                "limit": limit,
                "offset": offset,
            },
        )

        if not isinstance(response, dict):
            raise MercadoLibreAPIError(
                message="A busca de catálogo não retornou um objeto JSON.",
                endpoint_name="products_search",
            )

        return response

    def get_items_bulk(
        self,
        item_ids: list[str],
    ) -> list[dict[str, Any]]:
        """Obtém os detalhes de várias publicações."""

        normalized_ids = list(
            dict.fromkeys(
                str(item_id).strip()
                for item_id in item_ids
                if str(item_id).strip()
            )
        )

        if not normalized_ids:
            return []

        response = self._get(
            endpoint_name="items_bulk",
            params={
                "ids": ",".join(normalized_ids),
            },
        )

        if not isinstance(response, list):
            raise MercadoLibreAPIError(
                message="A consulta de itens não retornou uma lista.",
                endpoint_name="items_bulk",
            )

        return response

    def get_currencies(
        self,
    ) -> list[dict[str, Any]]:
        """Obtém as moedas disponíveis."""

        response = self._get(
            endpoint_name="currencies"
        )

        if not isinstance(response, list):
            raise MercadoLibreAPIError(
                message="A consulta de moedas não retornou uma lista.",
                endpoint_name="currencies",
            )

        return response

    def get_currency_conversion(
        self,
        source_currency: str,
        target_currency: str,
    ) -> dict[str, Any]:
        """Obtém a taxa de conversão entre duas moedas."""

        response = self._get(
            endpoint_name="currency_conversion",
            params={
                "from": source_currency,
                "to": target_currency,
            },
        )

        if not isinstance(response, dict):
            raise MercadoLibreAPIError(
                message="A conversão monetária não retornou um objeto JSON.",
                endpoint_name="currency_conversion",
            )

        return response

    def close(self) -> None:
        """Fecha a sessão HTTP."""

        self.session.close()
