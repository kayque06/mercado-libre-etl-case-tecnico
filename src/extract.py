"""Extrae datos de la API seleccionada o de archivos JSON locales."""

import json

from src.config_loader import ConfigLoader
from src.constants import HTTP_OK
from src.exceptions import DataExtractionError
from src.mercado_libre_api import MercadoLibreAPI


class Extractor:
    """Recopila y organiza los datos antes de la transformación."""

    def __init__(
        self,
        api=None,
        config_loader=None,
    ):
        self.config = (
            config_loader
            or ConfigLoader()
        )

        self.settings = (
            self.config.load_settings()
        )

        self.source = self.settings[
            "source"
        ]

        self.products = (
            self.config.get_enabled_products()
        )

        self.data_path = (
            self.config.project_root
            / self.source["data_directory"]
        )

        self.api = (
            api
            or (
                MercadoLibreAPI()
                if self.source["mode"] == "api"
                else None
            )
        )

    def _read_payload(
        self,
        file_name,
    ):
        """Lee la respuesta principal de un archivo JSON."""

        path = (
            self.data_path
            / file_name
        )

        try:
            content = json.loads(
                path.read_text(
                    encoding="utf-8-sig"
                )
            )

            if "response" in content:
                return content[
                    "response"
                ]

            return content[
                "responses"
            ][0]["response"]

        except (
            OSError,
            KeyError,
            IndexError,
            TypeError,
            json.JSONDecodeError,
        ) as error:
            raise DataExtractionError(
                "No fue posible leer "
                f"la respuesta de {path}"
            ) from error

    @staticmethod
    def _valid_items(
        entries,
    ):
        """Conserva únicamente los ítems exitosos del bulk."""

        items = {}

        for entry in entries:
            body = entry.get(
                "body"
            )

            status = entry.get(
                "status_code",
                entry.get("code"),
            )

            if (
                status == HTTP_OK
                and isinstance(
                    body,
                    dict,
                )
            ):
                item_id = (
                    entry.get("id")
                    or body.get("id")
                )

                if item_id:
                    items[
                        str(item_id)
                    ] = body

        return items

    def _metadata(self):
        """Genera metadatos sobre el origen de la ejecución."""

        origin = self.source[
            "origin"
        ]

        return {
            "source_mode": self.source[
                "mode"
            ],
            "source_origin": origin,
            "http_integration": (
                self.source["mode"]
                == "api"
            ),
            "is_synthetic": origin in {
                "mock",
                "local",
            },
        }

    def _result(
        self,
        searches,
        items,
        conversion,
        currencies,
        catalogs=None,
    ):
        """Estandariza la salida de API y archivos locales."""

        currency = self.settings[
            "currency"
        ]

        return {
            "site_id": self.settings[
                "api"
            ]["site_id"],
            "source_currency": currency[
                "source_currency"
            ],
            "target_currency": currency[
                "target_currency"
            ],
            "currency_conversion": (
                conversion
            ),
            "currencies": currencies,
            "catalog_searches": (
                catalogs or []
            ),
            "product_searches": searches,
            "items": items,
            "metadata": self._metadata(),
        }

    def _get_items_bulk_size(self):
        """
        Determina el tamaño del lote según el origen.

        La API mock admite lotes mayores para reducir
        la cantidad de solicitudes HTTP realizadas al
        servicio publicado.
        """

        api_settings = self.settings[
            "api"
        ]

        if self.source["origin"] == "mock":
            return api_settings.get(
                "mock_items_bulk_size",
                100,
            )

        return api_settings[
            "items_bulk_size"
        ]

    def _extract_from_files(self):
        """Extrae datos desde los archivos JSON locales."""

        search = self._read_payload(
            "search.json"
        )

        catalog = self._read_payload(
            "products_search.json"
        )

        product = self.products[0]

        item_ids = [
            item["id"]
            for item in search.get(
                "results",
                [],
            )
            if item.get("id")
        ]

        searches = [
            {
                **product,
                "item_ids": item_ids,
            }
        ]

        catalogs = [
            {
                **product,
                "catalog_products": (
                    catalog.get(
                        "results",
                        [],
                    )
                ),
            }
        ]

        return self._result(
            searches=searches,
            items=self._valid_items(
                self._read_payload(
                    "items_bulk.json"
                )
            ),
            conversion=self._read_payload(
                "currency_conversions.json"
            ),
            currencies=self._read_payload(
                "currencies.json"
            ),
            catalogs=catalogs,
        )

    def _search_api(self):
        """
        Busca productos con paginación y elimina
        identificadores duplicados.
        """

        extraction = self.settings[
            "extraction"
        ]

        site_id = self.settings[
            "api"
        ]["site_id"]

        page_size = extraction[
            "page_size"
        ]

        maximum = extraction[
            "max_records_per_product"
        ]

        searches = []
        all_ids = []

        for product in self.products:
            product_ids = []

            for offset in range(
                0,
                maximum,
                page_size,
            ):
                response = (
                    self.api.search_products(
                        site_id,
                        product[
                            "search_query"
                        ],
                        page_size,
                        offset,
                    )
                )

                results = response.get(
                    "results",
                    [],
                )

                product_ids.extend(
                    item["id"]
                    for item in results
                    if item.get("id")
                )

                if len(results) < page_size:
                    break

            product_ids = list(
                dict.fromkeys(
                    product_ids
                )
            )

            searches.append(
                {
                    **product,
                    "item_ids": (
                        product_ids
                    ),
                }
            )

            all_ids.extend(
                product_ids
            )

        unique_ids = list(
            dict.fromkeys(
                all_ids
            )
        )

        return searches, unique_ids

    def _extract_from_api(self):
        """Extrae búsquedas, publicaciones y monedas por HTTP."""

        searches, item_ids = (
            self._search_api()
        )

        batch_size = (
            self._get_items_bulk_size()
        )

        entries = []

        for start in range(
            0,
            len(item_ids),
            batch_size,
        ):
            batch_ids = item_ids[
                start:start + batch_size
            ]

            batch_entries = (
                self.api.get_items_bulk(
                    batch_ids
                )
            )

            if not isinstance(
                batch_entries,
                list,
            ):
                raise DataExtractionError(
                    "El endpoint items_bulk "
                    "no devolvió una lista"
                )

            entries.extend(
                batch_entries
            )

        currency = self.settings[
            "currency"
        ]

        return self._result(
            searches=searches,
            items=self._valid_items(
                entries
            ),
            conversion=(
                self.api
                .get_currency_conversion(
                    currency[
                        "source_currency"
                    ],
                    currency[
                        "target_currency"
                    ],
                )
            ),
            currencies=(
                self.api.get_currencies()
            ),
        )

    def extract(self):
        """Ejecuta la extracción según el modo configurado."""

        if self.source["mode"] == "file":
            return (
                self._extract_from_files()
            )

        return self._extract_from_api()

    def close(self):
        """Cierra el cliente HTTP cuando fue utilizado."""

        if self.api:
            self.api.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()