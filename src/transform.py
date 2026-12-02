"""Transforma os dados extraídos em uma tabela analítica por publicação."""

from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd

from src.constants import (
    NO_WARRANTY_VALUES,
    SALE_TERM_WARRANTY_TIME,
    SALE_TERM_WARRANTY_TYPE,
)
from src.exceptions import DataTransformationError


class Transformer:
    """Cruza busca, itens, câmbio, garantia e envio com pandas."""

    def __init__(
        self,
        config_loader=None,
        job_run_id=None,
        job_run=None,
        dt_carga=None,
    ):
        self.job_run_id = (
            job_run_id
            or str(uuid4())
        )

        self.job_run = (
            job_run
            or datetime.now(
                timezone.utc
            ).replace(
                microsecond=0,
                tzinfo=None,
            )
        )

        self.dt_carga = dt_carga

    @staticmethod
    def _sale_term(
        terms,
        term_id,
    ):
        """Localiza um termo de venda pelo identificador."""

        for term in terms or []:
            if (
                isinstance(term, dict)
                and term.get("id") == term_id
            ):
                return (
                    term.get("value_name")
                    or term.get("value_id")
                )

        return None

    def transform(self, extracted):
        """Converte os dados extraídos em uma linha por publicação."""

        try:
            # 1. Base principal: detalhes de /items/bulk.
            items_df = (
                pd.DataFrame.from_dict(
                    extracted.get(
                        "items",
                        {},
                    ),
                    orient="index",
                )
                .rename_axis("item_id")
                .reset_index()
            )

            if items_df.empty:
                return items_df

            # 2. Regra do case: somente publicações novas.
            items_df = items_df.loc[
                items_df["condition"].eq("new")
            ].copy()

            # 3. Base de busca: relação entre item e produto pesquisado.
            searches_df = pd.DataFrame(
                extracted.get(
                    "product_searches",
                    [],
                )
            )

            if not searches_df.empty:
                searches_df = (
                    searches_df
                    .explode("item_ids")
                    .rename(
                        columns={
                            "item_ids": "item_id",
                            "product_id": (
                                "configured_product_id"
                            ),
                            "product_line": (
                                "configured_product_line"
                            ),
                            "product_variant": (
                                "configured_product_variant"
                            ),
                        }
                    )
                    .drop_duplicates(
                        subset="item_id",
                        keep="first",
                    )
                )

                search_columns = [
                    "item_id",
                    "configured_product_id",
                    "configured_product_line",
                    "configured_product_variant",
                    "search_query",
                ]

                # Cruzamento principal:
                # /items/bulk + /sites/{site_id}/search.
                items_df = items_df.merge(
                    searches_df.reindex(
                        columns=search_columns
                    ),
                    on="item_id",
                    how="left",
                )

            else:
                for column in (
                    "configured_product_id",
                    "configured_product_line",
                    "configured_product_variant",
                    "search_query",
                ):
                    items_df[column] = None

            # 4. Conversão cambial.
            conversion = extracted[
                "currency_conversion"
            ]

            rate = float(
                conversion["rate"]
            )

            base_currency = (
                conversion.get(
                    "currency_base"
                )
            )

            items_df["price"] = (
                pd.to_numeric(
                    items_df["price"],
                    errors="coerce",
                )
            )

            items_df[
                "conversion_rate"
            ] = rate

            items_df["price_usd"] = pd.NA

            is_usd = items_df[
                "currency_id"
            ].eq("USD")

            is_base_currency = items_df[
                "currency_id"
            ].eq(base_currency)

            items_df.loc[
                is_usd,
                "price_usd",
            ] = items_df.loc[
                is_usd,
                "price",
            ]

            items_df.loc[
                is_base_currency,
                "price_usd",
            ] = (
                items_df.loc[
                    is_base_currency,
                    "price",
                ]
                * rate
            )

            items_df["price_usd"] = (
                pd.to_numeric(
                    items_df["price_usd"],
                    errors="coerce",
                )
            )

            # 5. Garantia.
            items_df["warranty_type"] = (
                items_df["sale_terms"].apply(
                    lambda terms: self._sale_term(
                        terms,
                        SALE_TERM_WARRANTY_TYPE,
                    )
                )
            )

            items_df["warranty_time"] = (
                items_df["sale_terms"].apply(
                    lambda terms: self._sale_term(
                        terms,
                        SALE_TERM_WARRANTY_TIME,
                    )
                )
            )

            warranty_text = (
                items_df["warranty"]
                .fillna(
                    items_df["warranty_type"]
                )
                .fillna("")
                .astype(str)
                .str.strip()
                .str.lower()
            )

            items_df["has_warranty"] = (
                warranty_text.ne("")
                & ~warranty_text.isin(
                    NO_WARRANTY_VALUES
                )
            )

            # 6. Logística.
            shipping_df = (
                pd.json_normalize(
                    items_df["shipping"].apply(
                        lambda value: (
                            value
                            if isinstance(
                                value,
                                dict,
                            )
                            else {}
                        )
                    )
                )
                .reindex(
                    columns=[
                        "mode",
                        "logistic_type",
                        "free_shipping",
                        "local_pick_up",
                        "store_pick_up",
                    ]
                )
                .rename(
                    columns={
                        "mode": "shipping_mode"
                    }
                )
            )

            shipping_df.index = (
                items_df.index
            )

            items_df = pd.concat(
                [
                    items_df.drop(
                        columns=["shipping"]
                    ),
                    shipping_df,
                ],
                axis=1,
            )

            boolean_columns = [
                "free_shipping",
                "local_pick_up",
                "store_pick_up",
            ]

            items_df[boolean_columns] = (
                items_df[boolean_columns]
                .fillna(False)
                .astype(bool)
            )

            # 7. Campos técnicos e de auditoria.
            metadata = extracted.get(
                "metadata",
                {},
            )

            dt_carga = (
                self.dt_carga
                or datetime.now(
                    timezone.utc
                ).replace(
                    microsecond=0,
                    tzinfo=None,
                )
            )

            items_df["site_id"] = (
                extracted.get("site_id")
            )

            items_df["JOB_RUN_ID"] = (
                self.job_run_id
            )

            items_df["JOB_RUN"] = (
                self.job_run
            )

            items_df["dt_carga"] = (
                dt_carga
            )

            items_df["source_origin"] = (
                metadata.get(
                    "source_origin"
                )
            )

            items_df["is_synthetic"] = (
                metadata.get(
                    "is_synthetic",
                    False,
                )
            )

            # 8. Ordem final da tabela.
            final_columns = [
                # Publicação e vendedor
                "item_id",
                "title",
                "seller_id",
                "site_id",
                "condition",

                # Produto pesquisado
                "configured_product_id",
                "configured_product_line",
                "configured_product_variant",
                "search_query",

                # Vendas e preços
                "sold_quantity",
                "price",
                "currency_id",
                "conversion_rate",
                "price_usd",

                # Garantia
                "has_warranty",
                "warranty_type",
                "warranty_time",

                # Logística
                "shipping_mode",
                "logistic_type",
                "free_shipping",
                "local_pick_up",
                "store_pick_up",

                # Auditoria e origem do ETL
                "JOB_RUN_ID",
                "JOB_RUN",
                "dt_carga",
                "source_origin",
                "is_synthetic",
            ]

            return (
                items_df
                .reindex(
                    columns=final_columns
                )
                .reset_index(drop=True)
            )

        except (
            KeyError,
            TypeError,
            ValueError,
        ) as error:
            raise DataTransformationError(
                "Falha ao transformar "
                f"os dados: {error}"
            ) from error