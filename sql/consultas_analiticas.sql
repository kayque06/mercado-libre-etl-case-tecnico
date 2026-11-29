/*
==========================================================
Consultas analiticas del case tecnico de Mercado Libre
==========================================================

Antes de ejecutar:
1. Reemplazar el project_id si fuera diferente.
2. Ajustar fecha_snapshot a la fecha que se desea analizar.

La tabla exige filtro por snapshot_date.
*/

DECLARE fecha_snapshot DATE DEFAULT CURRENT_DATE();

DECLARE fecha_desde DATE DEFAULT DATE_SUB(
    CURRENT_DATE(),
    INTERVAL 30 DAY
);

DECLARE fecha_hasta DATE DEFAULT CURRENT_DATE();


/*
==========================================================
1. Vendedores con multiples publicaciones
==========================================================
*/

SELECT
    seller_id,
    seller_nickname,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones,
    COUNT(DISTINCT user_product_id) AS productos_fisicos_distintos,
    COUNT(DISTINCT catalog_product_id) AS productos_catalogo_distintos
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
    AND seller_id IS NOT NULL
GROUP BY
    seller_id,
    seller_nickname
HAVING
    COUNT(DISTINCT item_id) > 1
ORDER BY
    cantidad_publicaciones DESC,
    seller_id;


/*
==========================================================
2. Promedio de ventas por vendedor y cobertura del dato
==========================================================

sold_quantity puede no estar disponible para todas las publicaciones.
La consulta informa la cobertura antes de interpretar el promedio.
*/

SELECT
    seller_id,
    seller_nickname,
    COUNT(DISTINCT item_id) AS total_publicaciones,
    COUNT(sold_quantity) AS publicaciones_con_dato_ventas,
    ROUND(
        100 * SAFE_DIVIDE(
            COUNT(sold_quantity),
            COUNT(DISTINCT item_id)
        ),
        2
    ) AS cobertura_ventas_porcentaje,
    ROUND(AVG(sold_quantity), 2) AS promedio_ventas
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
    AND seller_id IS NOT NULL
GROUP BY
    seller_id,
    seller_nickname
ORDER BY
    promedio_ventas DESC,
    total_publicaciones DESC;


/*
==========================================================
3. Precio promedio en USD por linea, variante y modelo
==========================================================
*/

SELECT
    configured_product_line,
    configured_product_variant,
    detected_model,
    item_condition,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones,
    COUNT(price_usd) AS publicaciones_con_precio_usd,
    ROUND(AVG(price_usd), 2) AS precio_promedio_usd,
    ROUND(MIN(price_usd), 2) AS precio_minimo_usd,
    ROUND(MAX(price_usd), 2) AS precio_maximo_usd
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
    AND price_usd IS NOT NULL
GROUP BY
    configured_product_line,
    configured_product_variant,
    detected_model,
    item_condition
ORDER BY
    configured_product_line,
    configured_product_variant,
    detected_model;


/*
==========================================================
4. Porcentaje de publicaciones con garantia
==========================================================
*/

SELECT
    configured_product_line,
    configured_product_variant,
    COUNT(DISTINCT item_id) AS total_publicaciones,
    COUNTIF(has_warranty IS TRUE) AS publicaciones_con_garantia,
    ROUND(
        100 * SAFE_DIVIDE(
            COUNTIF(has_warranty IS TRUE),
            COUNT(DISTINCT item_id)
        ),
        2
    ) AS porcentaje_con_garantia
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
GROUP BY
    configured_product_line,
    configured_product_variant
ORDER BY
    configured_product_line,
    configured_product_variant;


/*
==========================================================
5. Metodos y tipos logisticos ofrecidos
==========================================================
*/

SELECT
    shipping_mode,
    logistic_type,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones,
    COUNTIF(free_shipping IS TRUE) AS publicaciones_envio_gratis,
    COUNTIF(local_pick_up IS TRUE) AS publicaciones_retiro_local,
    COUNTIF(store_pick_up IS TRUE) AS publicaciones_retiro_tienda
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
GROUP BY
    shipping_mode,
    logistic_type
ORDER BY
    cantidad_publicaciones DESC,
    shipping_mode,
    logistic_type;


/*
==========================================================
6. Tags de envio observadas
==========================================================

UNNEST convierte cada elemento del ARRAY en una fila analitica.
*/

SELECT
    shipping_tag,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`,
    UNNEST(shipping_tags) AS shipping_tag
WHERE
    snapshot_date = fecha_snapshot
GROUP BY
    shipping_tag
ORDER BY
    cantidad_publicaciones DESC,
    shipping_tag;


/*
==========================================================
7. Publicaciones encontradas por varias busquedas
==========================================================
*/

SELECT
    item_id,
    title,
    search_match_count,
    matched_product_ids,
    matched_product_variants,
    matched_search_queries
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
    AND search_match_count > 1
ORDER BY
    search_match_count DESC,
    item_id;


/*
==========================================================
8. Variantes configuradas versus modelos detectados
==========================================================

Esta consulta ayuda a identificar resultados textuales incorrectos,
como accesorios o publicaciones de otro modelo.
*/

SELECT
    configured_product_variant,
    detected_brand,
    detected_line,
    detected_model,
    category_id,
    domain_id,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
GROUP BY
    configured_product_variant,
    detected_brand,
    detected_line,
    detected_model,
    category_id,
    domain_id
ORDER BY
    configured_product_variant,
    cantidad_publicaciones DESC;


/*
==========================================================
9. Multiples ofertas del mismo producto de catalogo
==========================================================
*/

SELECT
    catalog_product_id,
    detected_brand,
    detected_model,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones,
    COUNT(DISTINCT seller_id) AS cantidad_vendedores,
    ROUND(AVG(price_usd), 2) AS precio_promedio_usd,
    ROUND(MIN(price_usd), 2) AS precio_minimo_usd,
    ROUND(MAX(price_usd), 2) AS precio_maximo_usd
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
    AND catalog_product_id IS NOT NULL
GROUP BY
    catalog_product_id,
    detected_brand,
    detected_model
HAVING
    COUNT(DISTINCT item_id) > 1
ORDER BY
    cantidad_publicaciones DESC,
    cantidad_vendedores DESC;


/*
==========================================================
10. Publicaciones republicadas
==========================================================
*/

SELECT
    item_id,
    parent_item_id,
    seller_id,
    seller_nickname,
    title,
    item_status,
    start_time,
    stop_time,
    last_updated
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot
    AND parent_item_id IS NOT NULL
ORDER BY
    seller_id,
    parent_item_id,
    item_id;


/*
==========================================================
11. Evolucion historica de precio y estado
==========================================================

SELECT
    snapshot_date,
    configured_product_variant,
    detected_model,
    item_status,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones,
    ROUND(AVG(price_usd), 2) AS precio_promedio_usd,
    COUNTIF(has_warranty IS TRUE) AS publicaciones_con_garantia,
    COUNTIF(free_shipping IS TRUE) AS publicaciones_envio_gratis
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date BETWEEN fecha_desde AND fecha_hasta
GROUP BY
    snapshot_date,
    configured_product_variant,
    detected_model,
    item_status
ORDER BY
    snapshot_date,
    configured_product_variant,
    detected_model,
    item_status;


/*
==========================================================
12. Cobertura general de calidad de los datos
==========================================================
*/

SELECT
    COUNT(DISTINCT item_id) AS total_publicaciones,
    COUNTIF(detected_brand IS NOT NULL) AS con_marca,
    COUNTIF(detected_model IS NOT NULL) AS con_modelo,
    COUNTIF(gtin IS NOT NULL) AS con_gtin,
    COUNTIF(price_usd IS NOT NULL) AS con_precio_usd,
    COUNTIF(sold_quantity IS NOT NULL) AS con_dato_ventas,
    ROUND(
        100 * SAFE_DIVIDE(
            COUNTIF(detected_model IS NOT NULL),
            COUNT(DISTINCT item_id)
        ),
        2
    ) AS cobertura_modelo_porcentaje,
    ROUND(
        100 * SAFE_DIVIDE(
            COUNTIF(sold_quantity IS NOT NULL),
            COUNT(DISTINCT item_id)
        ),
        2
    ) AS cobertura_ventas_porcentaje
FROM
    `mercado-libre-etl-case.mercado_libre_etl.publicaciones`
WHERE
    snapshot_date = fecha_snapshot;

