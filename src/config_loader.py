"""
Responsable de cargar y validar las configuraciones de la aplicación.
"""

import json
from pathlib import Path
from typing import Any

from src.constants import (
    ALLOWED_DATA_MODELS,
    ALLOWED_LOAD_STRATEGIES,
    ALLOWED_SITE_IDS,
    ALLOWED_STORAGE_PROVIDERS,
)
from src.exceptions import ConfigurationError


class ConfigLoader:
    """
    Carga y valida los archivos de configuración del proyecto.
    """

    def __init__(self) -> None:
        project_root = (
            Path(__file__)
            .resolve()
            .parent
            .parent
        )

        self.config_path = (
            project_root / "config"
        )

    def _load_json(
        self,
        file_name: str
    ) -> dict[str, Any]:
        """
        Carga un archivo JSON de configuración.
        """

        file_path = (
            self.config_path / file_name
        )

        if not file_path.exists():
            raise ConfigurationError(
                f"No se encontró el archivo "
                f"de configuración: {file_path}"
            )

        try:
            with file_path.open(
                mode="r",
                encoding="utf-8"
            ) as file:
                content = json.load(file)

        except json.JSONDecodeError as error:
            raise ConfigurationError(
                f"El archivo {file_name} "
                f"no contiene un JSON válido. "
                f"Línea {error.lineno}, "
                f"columna {error.colno}."
            ) from error

        except OSError as error:
            raise ConfigurationError(
                f"No fue posible leer el archivo "
                f"de configuración: {file_path}"
            ) from error

        if not isinstance(content, dict):
            raise ConfigurationError(
                f"El archivo {file_name} debe "
                f"contener un objeto JSON."
            )

        return content

    @staticmethod
    def _require_keys(
        data: dict[str, Any],
        required_keys: set[str],
        context: str
    ) -> None:
        """
        Valida la existencia de claves obligatorias.
        """

        missing_keys = (
            required_keys - data.keys()
        )

        if missing_keys:
            formatted_keys = ", ".join(
                sorted(missing_keys)
            )

            raise ConfigurationError(
                f"Faltan configuraciones obligatorias "
                f"en {context}: {formatted_keys}"
            )

    @staticmethod
    def _validate_positive_integer(
        value: Any,
        field_name: str
    ) -> None:
        """
        Valida que un valor sea un entero positivo.
        """

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ConfigurationError(
                f"La configuración {field_name} "
                f"debe ser un número entero positivo."
            )

    def load_settings(
        self
    ) -> dict[str, Any]:
        """
        Carga y valida las configuraciones generales del ETL.
        """

        settings = self._load_json(
            "settings.json"
        )

        self._validate_settings(
            settings
        )

        return settings

    def load_products(
        self
    ) -> dict[str, Any]:
        """
        Carga y valida la lista de productos monitoreados.
        """

        products_config = self._load_json(
            "products.json"
        )

        self._validate_products(
            products_config
        )

        return products_config

    def load_endpoints(
        self
    ) -> dict[str, Any]:
        """
        Carga y valida la configuración de endpoints.
        """

        endpoints_config = self._load_json(
            "endpoints.json"
        )

        self._validate_endpoints(
            endpoints_config
        )

        return endpoints_config

    def get_enabled_products(
        self
    ) -> list[dict[str, Any]]:
        """
        Retorna solamente los productos habilitados.
        """

        products = (
            self.load_products()["products"]
        )

        enabled_products = [
            product
            for product in products
            if product["enabled"]
        ]

        if not enabled_products:
            raise ConfigurationError(
                "No existen productos habilitados "
                "para la extracción."
            )

        return enabled_products

    def get_endpoint(
        self,
        endpoint_name: str
    ) -> str:
        """
        Retorna un endpoint específico.
        """

        endpoints_config = (
            self.load_endpoints()
        )

        endpoints = (
            endpoints_config["endpoints"]
        )

        if endpoint_name not in endpoints:
            raise ConfigurationError(
                f"No existe el endpoint configurado: "
                f"{endpoint_name}"
            )

        return endpoints[endpoint_name]

    def _validate_settings(
        self,
        settings: dict[str, Any]
    ) -> None:
        """
        Valida los dominios y valores de settings.json.
        """

        self._require_keys(
            data=settings,
            required_keys={
                "api",
                "extraction",
                "currency",
                "data_model",
                "storage",
            },
            context="settings.json",
        )

        api_settings = (
            settings["api"]
        )

        extraction_settings = (
            settings["extraction"]
        )

        currency_settings = (
            settings["currency"]
        )

        data_model_settings = (
            settings["data_model"]
        )

        storage_settings = (
            settings["storage"]
        )

        config_sections = {
            "api": api_settings,
            "extraction": extraction_settings,
            "currency": currency_settings,
            "data_model": data_model_settings,
            "storage": storage_settings,
        }

        for section_name, section in (
            config_sections.items()
        ):
            if not isinstance(section, dict):
                raise ConfigurationError(
                    f"La sección {section_name} "
                    f"debe ser un objeto JSON."
                )

        self._require_keys(
            data=api_settings,
            required_keys={
                "site_id",
                "timeout_seconds",
                "max_retries",
                "backoff_factor",
                "items_bulk_size",
                "users_bulk_size",
            },
            context="settings.api",
        )

        site_id = (
            api_settings["site_id"]
        )

        if site_id not in ALLOWED_SITE_IDS:
            raise ConfigurationError(
                f"El site_id {site_id} "
                f"no está habilitado."
            )

        for field_name in {
            "timeout_seconds",
            "max_retries",
            "backoff_factor",
            "items_bulk_size",
            "users_bulk_size",
        }:
            self._validate_positive_integer(
                value=api_settings[field_name],
                field_name=f"api.{field_name}",
            )

        self._require_keys(
            data=extraction_settings,
            required_keys={
                "page_size",
                "max_records_per_product",
                "catalog_page_size",
                "max_catalog_records_per_product",
                "only_new_products",
            },
            context="settings.extraction",
        )

        self._validate_positive_integer(
            value=extraction_settings[
                "page_size"
            ],
            field_name="extraction.page_size",
        )

        self._validate_positive_integer(
            value=extraction_settings[
                "max_records_per_product"
            ],
            field_name=(
                "extraction."
                "max_records_per_product"
            ),
        )

        if not isinstance(
            extraction_settings[
                "only_new_products"
            ],
            bool
        ):
            raise ConfigurationError(
                "La configuración "
                "extraction.only_new_products "
                "debe ser booleana."
            )

        self._require_keys(
            data=currency_settings,
            required_keys={
                "source_currency",
                "target_currency",
            },
            context="settings.currency",
        )

        for field_name in {
            "source_currency",
            "target_currency",
        }:
            currency_value = (
                currency_settings[field_name]
            )

            if (
                not isinstance(
                    currency_value,
                    str
                )
                or len(currency_value) != 3
            ):
                raise ConfigurationError(
                    f"La configuración "
                    f"currency.{field_name} "
                    f"debe contener un código "
                    f"de moneda de tres caracteres."
                )

        self._require_keys(
            data=data_model_settings,
            required_keys={
                "type",
                "load_strategy",
            },
            context="settings.data_model",
        )

        if (
            data_model_settings["type"]
            not in ALLOWED_DATA_MODELS
        ):
            raise ConfigurationError(
                "El tipo de modelo de datos "
                "no está habilitado."
            )

        if (
            data_model_settings[
                "load_strategy"
            ]
            not in ALLOWED_LOAD_STRATEGIES
        ):
            raise ConfigurationError(
                "La estrategia de carga "
                "no está habilitada."
            )

        self._require_keys(
            data=storage_settings,
            required_keys={
                "provider",
                "project_id",
                "dataset_id",
                "table_id",
            },
            context="settings.storage",
        )

        if (
            storage_settings["provider"]
            not in ALLOWED_STORAGE_PROVIDERS
        ):
            raise ConfigurationError(
                "El proveedor de almacenamiento "
                "no está habilitado."
            )

        for field_name in {
            "project_id",
            "dataset_id",
            "table_id",
        }:
            value = (
                storage_settings[field_name]
            )

            if (
                not isinstance(value, str)
                or not value.strip()
            ):
                raise ConfigurationError(
                    f"La configuración "
                    f"storage.{field_name} "
                    f"no puede estar vacía."
                )

    def _validate_products(
        self,
        products_config: dict[str, Any]
    ) -> None:
        """
        Valida la configuración de productos.
        """

        self._require_keys(
            data=products_config,
            required_keys={"products"},
            context="products.json",
        )

        products = (
            products_config["products"]
        )

        if (
            not isinstance(products, list)
            or not products
        ):
            raise ConfigurationError(
                "La configuración de productos "
                "debe contener una lista no vacía."
            )

        product_ids = set()

        for index, product in enumerate(
            products
        ):
            context = (
                f"products[{index}]"
            )

            if not isinstance(product, dict):
                raise ConfigurationError(
                    f"{context} debe ser "
                    f"un objeto JSON."
                )

            self._require_keys(
                data=product,
                required_keys={
                    "product_id",
                    "product_line",
                    "product_variant",
                    "search_query",
                    "enabled",
                },
                context=context,
            )

            product_id = (
                product["product_id"]
            )

            product_line = (
                product["product_line"]
            )

            product_variant = (
                product["product_variant"]
            )

            search_query = (
                product["search_query"]
            )

            enabled = (
                product["enabled"]
            )

            if (
                not isinstance(product_id, str)
                or not product_id.strip()
            ):
                raise ConfigurationError(
                    f"{context}.product_id "
                    f"no puede estar vacío."
                )

            normalized_product_id = (
                product_id.strip()
            )

            if normalized_product_id in product_ids:
                raise ConfigurationError(
                    f"El product_id "
                    f"{normalized_product_id} "
                    f"está duplicado."
                )

            product_ids.add(
                normalized_product_id
            )

            text_fields = {
                "product_line": (
                    product_line
                ),
                "product_variant": (
                    product_variant
                ),
                "search_query": (
                    search_query
                ),
            }

            for field_name, field_value in (
                text_fields.items()
            ):
                if (
                    not isinstance(
                        field_value,
                        str
                    )
                    or not field_value.strip()
                ):
                    raise ConfigurationError(
                        f"{context}.{field_name} "
                        f"no puede estar vacío."
                    )

            if not isinstance(enabled, bool):
                raise ConfigurationError(
                    f"{context}.enabled "
                    f"debe ser booleano."
                )

    def _validate_endpoints(
        self,
        endpoints_config: dict[str, Any]
    ) -> None:
        """
        Valida la configuración de endpoints.
        """

        self._require_keys(
            data=endpoints_config,
            required_keys={
                "base_url",
                "endpoints",
            },
            context="endpoints.json",
        )

        base_url = (
            endpoints_config["base_url"]
        )

        endpoints = (
            endpoints_config["endpoints"]
        )

        if (
            not isinstance(base_url, str)
            or not base_url.startswith(
                "https://"
            )
        ):
            raise ConfigurationError(
                "La base_url debe utilizar HTTPS."
            )

        if not isinstance(endpoints, dict):
            raise ConfigurationError(
                "La sección endpoints debe "
                "ser un objeto JSON."
            )

        required_endpoints = {
            "search",
            "products_search",
            "items_bulk",
            "users_bulk",
            "currencies",
            "currency_conversion",
        }

        self._require_keys(
            data=endpoints,
            required_keys=required_endpoints,
            context="endpoints.endpoints",
        )

        for endpoint_name, endpoint_value in (
            endpoints.items()
        ):
            if (
                not isinstance(
                    endpoint_value,
                    str
                )
                or not endpoint_value.startswith(
                    "/"
                )
            ):
                raise ConfigurationError(
                    f"El endpoint {endpoint_name} "
                    f"debe comenzar con '/'."
                )