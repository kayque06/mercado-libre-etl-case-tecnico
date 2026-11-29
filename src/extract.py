"""
Responsable de la extracción y consolidación de datos
desde las APIs de Mercado Libre.
"""

from typing import Any, Iterator

from src.config_loader import ConfigLoader
from src.constants import HTTP_OK
from src.exceptions import (
    DataExtractionError,
    MercadoLibreAPIError,
)
from src.logger import setup_logger
from src.mercado_libre_api import MercadoLibreAPI


logger = setup_logger(__name__)


class Extractor:
    """
    Coordina búsquedas de catálogo y publicaciones,
    extracción masiva y consolidación de vendedores.
    """

    def __init__(
        self,
        api: MercadoLibreAPI | None = None,
        config_loader: ConfigLoader | None = None,
    ) -> None:
        self.config_loader = config_loader or ConfigLoader()
        self.api = api or MercadoLibreAPI()
        self.settings = self.config_loader.load_settings()
        self.products = self.config_loader.get_enabled_products()

        self.api_settings = self.settings["api"]
        self.extraction_settings = self.settings["extraction"]
        self.currency_settings = self.settings["currency"]

        self.site_id = self.api_settings["site_id"]
        self.items_bulk_size = self.api_settings["items_bulk_size"]
        self.users_bulk_size = self.api_settings["users_bulk_size"]

        self.page_size = self.extraction_settings["page_size"]
        self.max_records_per_product = self.extraction_settings[
            "max_records_per_product"
        ]
        self.catalog_page_size = self.extraction_settings[
            "catalog_page_size"
        ]
        self.max_catalog_records_per_product = self.extraction_settings[
            "max_catalog_records_per_product"
        ]

        self.source_currency = self.currency_settings["source_currency"]
        self.target_currency = self.currency_settings["target_currency"]

    def extract(self) -> dict[str, Any]:
        """
        Ejecuta el flujo completo de extracción.

        Retorna catálogo, publicaciones, vendedores,
        asociaciones por producto y conversión monetaria.
        """

        logger.info("Iniciando proceso de extracción")

        try:
            catalog_searches = self._search_enabled_catalog_products()
            product_searches = self._search_enabled_products()

            unique_item_ids = self._collect_unique_item_ids(
                product_searches
            )
            items_by_id = self._extract_items(unique_item_ids)

            unique_seller_ids = self._collect_unique_seller_ids(
                items_by_id
            )
            users_by_id = self._extract_users(unique_seller_ids)

            currency_conversion = self.api.get_currency_conversion(
                source_currency=self.source_currency,
                target_currency=self.target_currency,
            )

        except MercadoLibreAPIError as error:
            raise DataExtractionError(
                "No fue posible completar "
                "la extracción desde Mercado Libre."
            ) from error

        extracted_data = {
            "site_id": self.site_id,
            "source_currency": self.source_currency,
            "target_currency": self.target_currency,
            "currency_conversion": currency_conversion,
            "catalog_searches": catalog_searches,
            "product_searches": product_searches,
            "items": items_by_id,
            "users": users_by_id,
        }

        catalog_records = sum(
            search["records_found"]
            for search in catalog_searches
        )

        logger.info(
            "Proceso de extracción finalizado. "
            f"Productos configurados: {len(product_searches)}. "
            f"Productos de catálogo: {catalog_records}. "
            f"Publicaciones únicas: {len(items_by_id)}. "
            f"Vendedores únicos: {len(users_by_id)}."
        )

        return extracted_data

    def _search_enabled_catalog_products(
        self,
    ) -> list[dict[str, Any]]:
        """
        Busca productos oficiales del catálogo para
        cada producto habilitado.
        """

        catalog_searches = []

        for product in self.products:
            product_id = product["product_id"]
            product_line = product["product_line"]
            product_variant = product["product_variant"]
            search_query = product["search_query"]

            logger.info(
                "Iniciando búsqueda de catálogo. "
                f"Producto: {product_variant}. "
                f"Consulta: {search_query}."
            )

            catalog_products = self._search_catalog_products(
                search_query=search_query
            )

            catalog_searches.append({
                "product_id": product_id,
                "product_line": product_line,
                "product_variant": product_variant,
                "search_query": search_query,
                "catalog_products": catalog_products,
                "records_found": len(catalog_products),
            })

            logger.info(
                "Búsqueda de catálogo finalizada. "
                f"Producto: {product_variant}. "
                f"Resultados únicos: {len(catalog_products)}."
            )

        return catalog_searches

    def _search_catalog_products(
        self,
        search_query: str,
    ) -> list[dict[str, Any]]:
        """
        Busca productos del catálogo con paginación,
        límite y deduplicación por catalog product ID.
        """

        catalog_products = []
        seen_catalog_product_ids = set()
        offset = 0

        while offset < self.max_catalog_records_per_product:
            remaining_records = (
                self.max_catalog_records_per_product - offset
            )
            current_limit = min(
                self.catalog_page_size,
                remaining_records,
            )

            response = self.api.search_catalog_products(
                site_id=self.site_id,
                search_query=search_query,
                status="active",
                limit=current_limit,
                offset=offset,
            )

            results = response.get("results", [])

            if not isinstance(results, list):
                raise DataExtractionError(
                    "La búsqueda de catálogo retornó "
                    "un campo 'results' inválido."
                )

            if not results:
                break

            for catalog_product in results:
                if not isinstance(catalog_product, dict):
                    continue

                catalog_product_id = catalog_product.get("id")

                if (
                    not isinstance(catalog_product_id, str)
                    or not catalog_product_id.strip()
                ):
                    continue

                normalized_id = catalog_product_id.strip()

                if normalized_id in seen_catalog_product_ids:
                    continue

                seen_catalog_product_ids.add(normalized_id)

                normalized_product = dict(catalog_product)
                normalized_product["id"] = normalized_id
                catalog_products.append(normalized_product)

            records_received = len(results)
            offset += records_received

            logger.info(
                "Página de catálogo procesada. "
                f"Consulta: {search_query}. "
                f"Registros recibidos: {records_received}. "
                f"Offset siguiente: {offset}."
            )

            if records_received < current_limit:
                break

        return catalog_products

    def _search_enabled_products(self) -> list[dict[str, Any]]:
        """
        Ejecuta la búsqueda paginada de publicaciones para
        cada producto habilitado.
        """

        product_searches = []

        for product in self.products:
            product_id = product["product_id"]
            product_line = product["product_line"]
            product_variant = product["product_variant"]
            search_query = product["search_query"]

            logger.info(
                "Iniciando búsqueda. "
                f"Línea: {product_line}. "
                f"Variante configurada: {product_variant}. "
                f"Consulta: {search_query}."
            )

            item_ids = self._search_product_item_ids(search_query)

            product_searches.append({
                "product_id": product_id,
                "product_line": product_line,
                "product_variant": product_variant,
                "search_query": search_query,
                "item_ids": item_ids,
                "records_found": len(item_ids),
            })

            logger.info(
                "Búsqueda finalizada. "
                f"Variante: {product_variant}. "
                f"Publicaciones únicas: {len(item_ids)}."
            )

        return product_searches

    def _search_product_item_ids(
        self,
        search_query: str,
    ) -> list[str]:
        """
        Busca identificadores de publicaciones respetando
        paginación, deduplicación y límite configurado.
        """

        item_ids = []
        seen_item_ids = set()
        offset = 0

        while offset < self.max_records_per_product:
            remaining_records = self.max_records_per_product - offset
            current_limit = min(self.page_size, remaining_records)

            response = self.api.search_products(
                site_id=self.site_id,
                product_name=search_query,
                limit=current_limit,
                offset=offset,
            )

            results = response.get("results", [])

            if not isinstance(results, list):
                raise DataExtractionError(
                    "La búsqueda retornó un campo 'results' inválido."
                )

            if not results:
                break

            for result in results:
                if not isinstance(result, dict):
                    continue

                item_id = result.get("id")

                if not isinstance(item_id, str) or not item_id.strip():
                    continue

                normalized_item_id = item_id.strip()

                if normalized_item_id in seen_item_ids:
                    continue

                seen_item_ids.add(normalized_item_id)
                item_ids.append(normalized_item_id)

            records_received = len(results)
            offset += records_received

            logger.info(
                "Página procesada. "
                f"Consulta: {search_query}. "
                f"Registros recibidos: {records_received}. "
                f"Offset siguiente: {offset}."
            )

            if records_received < current_limit:
                break

        return item_ids

    @staticmethod
    def _collect_unique_item_ids(
        product_searches: list[dict[str, Any]],
    ) -> list[str]:
        """
        Consolida identificadores únicos de todas las
        búsquedas preservando el orden.
        """

        unique_item_ids = []
        seen_item_ids = set()

        for product_search in product_searches:
            for item_id in product_search.get("item_ids", []):
                if item_id in seen_item_ids:
                    continue

                seen_item_ids.add(item_id)
                unique_item_ids.append(item_id)

        return unique_item_ids

    def _extract_items(
        self,
        item_ids: list[str],
    ) -> dict[str, dict[str, Any]]:
        """
        Obtiene los detalles de las publicaciones mediante
        consultas masivas.
        """

        if not item_ids:
            logger.warning(
                "No se encontraron publicaciones para consultar."
            )
            return {}

        items_by_id = {}

        for item_batch in self._create_batches(
            values=item_ids,
            batch_size=self.items_bulk_size,
        ):
            bulk_response = self.api.get_items_bulk(item_batch)

            for result in bulk_response:
                parsed_result = self._parse_bulk_result(
                    result=result,
                    resource_name="publicación",
                )

                if parsed_result is None:
                    continue

                item_id, item_body = parsed_result
                items_by_id[item_id] = item_body

            logger.info(
                "Lote de publicaciones procesado. "
                f"Solicitadas: {len(item_batch)}. "
                f"Total consolidado: {len(items_by_id)}."
            )

        return items_by_id

    @staticmethod
    def _collect_unique_seller_ids(
        items_by_id: dict[str, dict[str, Any]],
    ) -> list[str]:
        """
        Obtiene vendedores únicos desde las publicaciones.
        """

        seller_ids = []
        seen_seller_ids = set()

        for item in items_by_id.values():
            seller_id = item.get("seller_id")

            if seller_id is None:
                seller = item.get("seller", {})
                if isinstance(seller, dict):
                    seller_id = seller.get("id")

            if seller_id is None:
                continue

            normalized_seller_id = str(seller_id).strip()

            if (
                not normalized_seller_id
                or normalized_seller_id in seen_seller_ids
            ):
                continue

            seen_seller_ids.add(normalized_seller_id)
            seller_ids.append(normalized_seller_id)

        return seller_ids

    def _extract_users(
        self,
        seller_ids: list[str],
    ) -> dict[str, dict[str, Any]]:
        """
        Obtiene los vendedores mediante consultas masivas.
        """

        if not seller_ids:
            logger.warning(
                "No se encontraron vendedores para consultar."
            )
            return {}

        users_by_id = {}

        for user_batch in self._create_batches(
            values=seller_ids,
            batch_size=self.users_bulk_size,
        ):
            bulk_response = self.api.get_users_bulk(user_batch)

            for result in bulk_response:
                parsed_result = self._parse_bulk_result(
                    result=result,
                    resource_name="vendedor",
                )

                if parsed_result is None:
                    continue

                user_id, user_body = parsed_result
                users_by_id[user_id] = user_body

            logger.info(
                "Lote de vendedores procesado. "
                f"Solicitados: {len(user_batch)}. "
                f"Total consolidado: {len(users_by_id)}."
            )

        return users_by_id

    @staticmethod
    def _parse_bulk_result(
        result: Any,
        resource_name: str,
    ) -> tuple[str, dict[str, Any]] | None:
        """
        Valida y normaliza una entrada de respuesta bulk.
        """

        if not isinstance(result, dict):
            logger.warning(
                "Respuesta bulk inválida. "
                f"Recurso: {resource_name}."
            )
            return None

        status_code = result.get(
            "status_code",
            result.get("code"),
        )
        resource_id = result.get("id")
        body = result.get("body")

        if status_code != HTTP_OK:
            logger.warning(
                "Recurso omitido por status no exitoso. "
                f"Tipo: {resource_name}. "
                f"ID: {resource_id}. "
                f"Status code: {status_code}."
            )
            return None

        if not isinstance(body, dict):
            logger.warning(
                "Recurso omitido por contenido inválido. "
                f"Tipo: {resource_name}. "
                f"ID: {resource_id}."
            )
            return None

        body_id = body.get("id")
        normalized_id = body_id if body_id is not None else resource_id

        if normalized_id is None:
            logger.warning(
                "Recurso omitido porque no contiene identificador. "
                f"Tipo: {resource_name}."
            )
            return None

        return str(normalized_id), body

    @staticmethod
    def _create_batches(
        values: list[str],
        batch_size: int,
    ) -> Iterator[list[str]]:
        """
        Divide una lista en lotes de tamaño controlado.
        """

        for index in range(0, len(values), batch_size):
            yield values[index:index + batch_size]

    def close(self) -> None:
        """
        Cierra los recursos utilizados por el cliente.
        """

        self.api.close()

    def __enter__(self) -> "Extractor":
        """
        Permite utilizar el extractor como context manager.
        """

        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        """
        Cierra los recursos al finalizar el contexto.
        """

        self.close()
