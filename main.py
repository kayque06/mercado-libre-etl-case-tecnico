"""Punto de entrada del ETL."""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.config_loader import ConfigLoader
from src.exceptions import ETLException
from src.extract import Extractor
from src.load import Loader
from src.mercado_libre_api import MercadoLibreAPI
from src.transform import Transformer


LINE = "=" * 70
SUBLINE = "-" * 70
LABEL_WIDTH = 25


def print_section(title):
    """Muestra el título de una etapa del pipeline."""
    print()
    print(LINE)
    print(title)
    print(LINE)


def print_value(label, value):
    """Muestra una etiqueta y su valor con alineación uniforme."""
    print(f"{label:<{LABEL_WIDTH}}: {value}")


def yes_or_no(value):
    return "sí" if value else "no"


def show_configuration(settings):
    source = settings["source"]
    api = settings["api"]
    extraction = settings["extraction"]
    storage = settings["storage"]
    mode = source["mode"]
    origin = source["origin"]

    items_bulk_size = (
        api.get("mock_items_bulk_size", api["items_bulk_size"])
        if origin == "mock"
        else api["items_bulk_size"]
    )

    print_section("1. CONFIGURACIÓN DE LA EJECUCIÓN")
    print_value("Modo de entrada", mode)
    print_value("Origen seleccionado", origin)
    print_value("Integración HTTP", yes_or_no(mode == "api"))
    print_value("Datos sintéticos", yes_or_no(origin in {"mock", "local"}))
    print_value("Sitio", api["site_id"])
    print_value("Paginación", f"{extraction['page_size']} registros por página")
    print_value(
        "Límite por producto",
        f"{extraction['max_records_per_product']} registros",
    )
    print_value("Tamaño del lote", f"{items_bulk_size} IDs")
    print_value(
        "Solo productos nuevos",
        yes_or_no(extraction["only_new_products"]),
    )
    print_value(
        "Conversión de moneda",
        f"{settings['currency']['source_currency']} → "
        f"{settings['currency']['target_currency']}",
    )
    print_value(
        "Carga en BigQuery",
        yes_or_no(storage.get("load_to_bigquery", False)),
    )

    if origin == "official":
        print_value(
            "Autenticación",
            "Access Token mediante variable de entorno",
        )
        print_value(
            "Access Token presente",
            yes_or_no(bool(os.getenv("MERCADO_LIBRE_ACCESS_TOKEN"))),
        )
    else:
        print_value("Evidencia API oficial", "result/api_validation.json")


def show_endpoint_diagnostics(settings):
    """Ejecuta llamadas HTTP reales y muestra una línea por endpoint."""
    source = settings["source"]

    if source["mode"] != "api":
        return True

    print_section("2. RESULTADO DE LAS LLAMADAS API")
    api = MercadoLibreAPI()

    try:
        results = api.diagnose_endpoints()
    finally:
        api.close()

    for result in results:
        endpoint = result["name"]
        status_code = result["status_code"]
        body = result["response_body"]

        if result["success"]:
            status = f"OK {status_code}"

            if isinstance(body, list):
                quantity = len(body)
                label = (
                    "registro devuelto"
                    if quantity == 1
                    else "registros devueltos"
                )
                message = f"{quantity} {label}"
            elif isinstance(body, dict) and isinstance(body.get("results"), list):
                quantity = len(body["results"])
                label = (
                    "resultado devuelto"
                    if quantity == 1
                    else "resultados devueltos"
                )
                message = f"{quantity} {label}"
            else:
                message = "respuesta recibida"
        else:
            status = (
                f"ERROR {status_code}"
                if status_code is not None
                else "ERROR DE RED"
            )

            if isinstance(body, dict):
                message = (
                    body.get("message")
                    or body.get("error")
                    or body.get("detail")
                    or "error devuelto por la API"
                )
            else:
                message = result["network_error"] or str(body) or "sin respuesta"

        print(f"{endpoint:<20} -> {status}: {message}")

    evidence = {
        "purpose": "Evidencia de las llamadas HTTP reales realizadas antes del ETL.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "credentials_included": False,
        "access_token_available": bool(
            os.getenv("MERCADO_LIBRE_ACCESS_TOKEN")
        ),
        "source_mode": source["mode"],
        "source_origin": source["origin"],
        "endpoints": results,
    }

    evidence_path = Path("result/api_validation.json")
    evidence_path.parent.mkdir(parents=True, exist_ok=True)

    if evidence_path.exists():
        try:
            evidence_path.chmod(0o666)
        except OSError:
            pass

    try:
        evidence_path.write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except PermissionError as error:
        raise ETLException(
            "No fue posible actualizar result/api_validation.json. "
            "Cierre el archivo si está abierto y elimine el atributo de solo lectura."
        ) from error

    success_count = sum(result["success"] for result in results)

    print()
    print(f"Resultado: {success_count} de {len(results)} endpoints disponibles")
    print(f"Evidencia: {evidence_path}")

    return success_count == len(results)


def show_extraction(extracted, products):
    product_searches = extracted.get("product_searches", [])
    items = extracted.get("items", {})
    metadata = extracted.get("metadata", {})
    found_ids = sum(
        len(search.get("item_ids", []))
        for search in product_searches
    )

    print_section("3. EXTRACCIÓN")
    print_value("Productos configurados", len(products))
    print_value("Referencias encontradas", found_ids)
    print_value("Publicaciones válidas", len(items))
    print_value(
        "Fuente efectiva",
        f"{metadata.get('source_mode')} / {metadata.get('source_origin')}",
    )

    print()
    print("Resultados por producto:")
    print(SUBLINE)

    for search in product_searches:
        print(
            f"- {search.get('product_id')}: {search.get('search_query')} "
            f"({len(search.get('item_ids', []))} referencias)"
        )


def show_transformation(dataframe, extracted_count):
    transformed_count = len(dataframe)
    warranty_count = int(dataframe["has_warranty"].sum())
    free_shipping_count = int(dataframe["free_shipping"].sum())
    average_price_usd = dataframe["price_usd"].dropna().mean()

    print_section("4. TRANSFORMACIÓN Y CALIDAD")
    print_value("Registros recibidos", extracted_count)
    print_value("Registros transformados", transformed_count)
    print_value("Registros filtrados", extracted_count - transformed_count)
    print_value("IDs únicos", dataframe["item_id"].nunique())
    print_value("Vendedores distintos", dataframe["seller_id"].nunique())
    print_value("Con garantía", warranty_count)
    print_value("Sin garantía", transformed_count - warranty_count)
    print_value("Con envío gratuito", free_shipping_count)
    print_value("Precio promedio en USD", f"{average_price_usd:.2f}")

    print()
    print("Distribución por producto:")
    print(SUBLINE)
    product_counts = (
        dataframe.groupby("configured_product_id", dropna=False)["item_id"]
        .count()
        .sort_index()
    )

    for product_id, count in product_counts.items():
        print(f"- {product_id}: {count}")

    print()
    print("Métodos logísticos:")
    print(SUBLINE)
    shipping_counts = (
        dataframe.groupby(
            ["shipping_mode", "logistic_type"],
            dropna=False,
        )["item_id"]
        .count()
        .sort_values(ascending=False)
    )

    for (shipping_mode, logistic_type), count in shipping_counts.items():
        print(f"- {shipping_mode} / {logistic_type}: {count}")


def show_persistence(dataframe, load_result):
    paths = load_result["paths"]
    loaded = load_result["loaded"]
    history_path = Path(paths["history"])
    history_count = 0

    if history_path.exists():
        with history_path.open("r", encoding="utf-8-sig") as file:
            history_count = max(sum(1 for _ in file) - 1, 0)

    print_section("5. PERSISTENCIA Y SNAPSHOT")
    print_value("JOB_RUN_ID", dataframe["JOB_RUN_ID"].iloc[0])
    print_value("Inicio de la ejecución", dataframe["JOB_RUN"].iloc[0])
    print_value("Fecha de carga", dataframe["dt_carga"].iloc[0])
    print_value("Filas en el snapshot", len(dataframe))
    print_value("Filas en el histórico", history_count)
    print_value("Snapshot", paths["snapshot"])
    print_value("Archivo más reciente", paths["latest"])
    print_value("Histórico consolidado", paths["history"])
    print_value("Manifiesto", paths["manifest"])

    print_section("6. BIGQUERY")
    print_value("Carga habilitada", yes_or_no(loaded > 0))
    print_value("Registros cargados", loaded)


def show_final_summary(extracted_count, transformed_count, loaded):
    print_section("7. RESUMEN FINAL")
    print_value("Estado", "EJECUCIÓN COMPLETADA")
    print_value("Publicaciones extraídas", extracted_count)
    print_value("Registros transformados", transformed_count)
    print_value("Registros en BigQuery", loaded)
    print_value(
        "Resultado",
        "snapshot, latest, histórico y manifiesto creados",
    )
    print(LINE)


def run_pipeline():
    config = ConfigLoader()
    settings = config.load_settings()
    products = config.get_enabled_products()

    show_configuration(settings)
    endpoints_available = show_endpoint_diagnostics(settings)

    source = settings["source"]
    if (
        source["mode"] == "api"
        and source["origin"] == "official"
        and not endpoints_available
    ):
        raise ETLException(
            "La ejecución oficial no puede continuar porque no todos los "
            "endpoints necesarios están disponibles."
        )

    with Extractor(config_loader=config) as extractor:
        extracted = extractor.extract()

    extracted_count = len(extracted.get("items", {}))
    show_extraction(extracted, products)

    dataframe = Transformer(config_loader=config).transform(extracted)
    show_transformation(dataframe, extracted_count)

    load_result = Loader(settings).load(dataframe)
    show_persistence(dataframe, load_result)

    summary = {
        "extracted": extracted_count,
        "transformed": len(dataframe),
        "loaded": load_result["loaded"],
    }

    show_final_summary(
        extracted_count=summary["extracted"],
        transformed_count=summary["transformed"],
        loaded=summary["loaded"],
    )

    return summary


def main():
    try:
        run_pipeline()
        return 0
    except KeyboardInterrupt:
        print()
        print(LINE)
        print("EJECUCIÓN CANCELADA")
        print(LINE)
        print("El proceso fue interrumpido manualmente por el usuario.")
        print(LINE)
        return 130
    except ETLException as error:
        print()
        print(LINE)
        print("EJECUCIÓN INTERRUMPIDA")
        print(LINE)
        print(f"Error controlado: {error}")
        print("Para una ejecución demostrativa, configure:")
        print("- mode=api y origin=mock")
        print("- mode=file y origin=local")
        print(LINE)
        return 1
    except Exception as error:
        print()
        print(LINE)
        print("EJECUCIÓN INTERRUMPIDA")
        print(LINE)
        print(f"Error inesperado: {type(error).__name__}: {error}")
        print(LINE)
        return 1


if __name__ == "__main__":
    sys.exit(main())
