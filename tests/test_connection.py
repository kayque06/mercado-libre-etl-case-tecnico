"""
Prueba de conexión con la API de Mercado Libre.
"""

import json

from src.mercado_libre_api import MercadoLibreAPI


def main():

    api = MercadoLibreAPI()

    response = api.search_products(
        site_id="MLA",
        product_name="Samsung Galaxy S24",
        limit=1,
        offset=0
    )

    results = response.get(
        "results",
        []
    )

    if not results:

        print(
            "No se encontraron publicaciones."
        )

        return

    first_item = results[0]

    item_id = first_item.get("id")

    print("\n" + "=" * 80)
    print("RESPUESTA DEL ENDPOINT SEARCH")
    print("=" * 80)

    print(
        json.dumps(
            first_item,
            indent=4,
            ensure_ascii=False
        )
    )

    item_detail = (
        api.get_item_detail(
            item_id
        )
    )

    print("\n" + "=" * 80)
    print("RESPUESTA DEL ENDPOINT ITEMS")
    print("=" * 80)

    print(
        json.dumps(
            item_detail,
            indent=4,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()