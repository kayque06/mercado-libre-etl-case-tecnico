"""Cliente HTTP para a API oficial ou simulada do Mercado Livre."""

import os
import time

import requests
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
    """Centraliza autenticação, chamadas HTTP e diagnóstico dos endpoints."""

    ERROR_BY_STATUS = {
        401: MercadoLibreAuthenticationError,
        403: MercadoLibreAuthenticationError,
        404: MercadoLibreResourceNotFoundError,
        429: MercadoLibreRateLimitError,
    }

    def __init__(self, session=None, config_loader=None):
        config = config_loader or ConfigLoader()
        settings = config.load_settings()
        endpoint_config = config.load_endpoints()
        api_config = settings["api"]

        self.site_id = api_config["site_id"]
        self.origin = settings["source"]["origin"]
        self.source_currency = settings["currency"]["source_currency"]
        self.target_currency = settings["currency"]["target_currency"]
        self.diagnostic_item_id = api_config.get(
            "diagnostic_item_id",
            "MLA844702264",
        )

        self.base_url = endpoint_config["base_url"]
        self.endpoints = endpoint_config["endpoints"]
        self.timeout = self.timeout_seconds = api_config["timeout_seconds"]
        self.max_retries = api_config["max_retries"]
        self.backoff_factor = api_config["backoff_factor"]
        self.session = session or self._create_session()
        self._configure_headers()

    def _create_session(self):
        retry = Retry(
            total=self.max_retries,
            backoff_factor=self.backoff_factor,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods={"GET"},
            raise_on_status=False,
        )
        session = requests.Session()
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _configure_headers(self):
        headers = {"Accept": "application/json"}
        token = os.getenv("MERCADO_LIBRE_ACCESS_TOKEN")
        if self.origin == "official" and token:
            headers["Authorization"] = f"Bearer {token}"
        self.session.headers.update(headers)

    def _url(self, endpoint_name, site_id=None):
        path = self.endpoints[endpoint_name]
        if site_id:
            path = path.format(site_id=site_id)
        return f"{self.base_url}{path}"

    def _get(self, endpoint_name, params=None, site_id=None):
        url = self._url(endpoint_name, site_id)
        try:
            response = self.session.get(
                url=url,
                params=params,
                timeout=self.timeout,
            )
        except requests.RequestException as error:
            raise MercadoLibreAPIError(
                message="Falha na comunicação com a API",
                endpoint_name=endpoint_name,
            ) from error

        if not response.ok:
            self._raise_api_error(response, endpoint_name)

        try:
            return response.json()
        except ValueError as error:
            raise MercadoLibreAPIError(
                message="A API não retornou um JSON válido",
                status_code=response.status_code,
                endpoint_name=endpoint_name,
            ) from error

    def _raise_api_error(self, response, endpoint_name):
        try:
            body = response.json()
            message = (
                body.get("message")
                or body.get("detail")
                or body.get("error")
                if isinstance(body, dict)
                else None
            )
        except ValueError:
            message = None

        error_class = self.ERROR_BY_STATUS.get(
            response.status_code,
            MercadoLibreAPIError,
        )
        raise error_class(
            message=message or "A API retornou um erro",
            status_code=response.status_code,
            endpoint_name=endpoint_name,
        )

    def search_products(self, site_id, product_name, limit, offset):
        return self._get(
            "search",
            {
                "q": product_name,
                "condition": "new",
                "limit": limit,
                "offset": offset,
            },
            site_id,
        )

    def search_catalog_products(self, site_id, query, limit, offset):
        return self._get(
            "products_search",
            {
                "site_id": site_id,
                "q": query,
                "status": "active",
                "limit": limit,
                "offset": offset,
            },
        )

    def get_items_bulk(self, item_ids):
        unique_ids = []
        for item_id in item_ids:
            item_id = str(item_id).strip()
            if item_id and item_id not in unique_ids:
                unique_ids.append(item_id)
        if not unique_ids:
            return []
        return self._get("items_bulk", {"ids": ",".join(unique_ids)})

    def get_currencies(self):
        return self._get("currencies")

    def get_currency_conversion(self, source_currency, target_currency):
        return self._get(
            "currency_conversion",
            {"from": source_currency, "to": target_currency},
        )

    @staticmethod
    def _response_body(response):
        """Retorna o corpo real recebido, em JSON ou texto."""
        try:
            return response.json()
        except ValueError:
            return response.text

    def _diagnostic_call(
        self,
        endpoint_name,
        params=None,
        site_id=None,
        on_start=None,
        on_result=None,
    ):
        """Executa uma chamada HTTP real sem lançar erro por status HTTP."""
        url = self._url(endpoint_name, site_id)
        request_info = {
            "name": endpoint_name,
            "method": "GET",
            "url": url,
            "parameters": params or {},
        }

        if on_start:
            on_start(request_info)

        started_at = time.perf_counter()
        try:
            response = self.session.get(
                url=url,
                params=params,
                timeout=self.timeout,
            )
            result = {
                **request_info,
                "final_url": getattr(response, "url", url),
                "status_code": response.status_code,
                "success": response.ok,
                "response_body": self._response_body(response),
                "duration_seconds": round(
                    time.perf_counter() - started_at,
                    3,
                ),
                "network_error": None,
            }
        except requests.RequestException as error:
            result = {
                **request_info,
                "final_url": url,
                "status_code": None,
                "success": False,
                "response_body": None,
                "duration_seconds": round(
                    time.perf_counter() - started_at,
                    3,
                ),
                "network_error": f"{type(error).__name__}: {error}",
            }

        if on_result:
            on_result(result)

        return result

    def diagnose_endpoints(self, on_start=None, on_result=None):
        """Chama de verdade todos os endpoints e retorna as respostas reais."""
        results = []

        search = self._diagnostic_call(
            "search",
            {
                "q": "Samsung Galaxy S24",
                "condition": "new",
                "limit": 1,
                "offset": 0,
            },
            site_id=self.site_id,
            on_start=on_start,
            on_result=on_result,
        )
        results.append(search)

        search_item_id = None
        body = search.get("response_body")
        if search["success"] and isinstance(body, dict):
            search_results = body.get("results", [])
            if search_results and isinstance(search_results[0], dict):
                search_item_id = search_results[0].get("id")

        results.append(
            self._diagnostic_call(
                "products_search",
                {
                    "site_id": self.site_id,
                    "q": "Samsung Galaxy S24",
                    "status": "active",
                    "limit": 1,
                    "offset": 0,
                },
                on_start=on_start,
                on_result=on_result,
            )
        )

        item_id = search_item_id or self.diagnostic_item_id
        items_result = self._diagnostic_call(
            "items_bulk",
            {"ids": item_id},
            on_start=on_start,
            on_result=on_result,
        )
        items_result["diagnostic_item_id"] = item_id
        items_result["diagnostic_item_source"] = (
            "search_response" if search_item_id else "settings"
        )
        results.append(items_result)

        results.append(
            self._diagnostic_call(
                "currencies",
                on_start=on_start,
                on_result=on_result,
            )
        )

        results.append(
            self._diagnostic_call(
                "currency_conversion",
                {
                    "from": self.source_currency,
                    "to": self.target_currency,
                },
                on_start=on_start,
                on_result=on_result,
            )
        )

        return results

    def close(self):
        self.session.close()
