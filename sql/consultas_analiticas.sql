/* ==========================================================
1. ¿Existen vendedores con múltiples publicaciones?
========================================================== */

SELECT
    seller_id,
    seller_nickname,
    COUNT(DISTINCT item_id) AS cantidad_publicaciones
FROM publicaciones
GROUP BY
    seller_id,
    seller_nickname
HAVING COUNT(DISTINCT item_id) > 1
ORDER BY cantidad_publicaciones DESC;


/* ==========================================================
2. ¿Cuál es el promedio de ventas por vendedor?
========================================================== */

SELECT
    seller_id,
    seller_nickname,
    AVG(sold_quantity) AS promedio_ventas
FROM publicaciones
GROUP BY
    seller_id,
    seller_nickname
ORDER BY promedio_ventas DESC;


/* ==========================================================
3. ¿Cuál es el precio promedio en dólares?
========================================================== */

SELECT
    ROUND(AVG(precio_usd), 2) AS precio_promedio_usd
FROM publicaciones
WHERE precio_usd IS NOT NULL;


/* ==========================================================
4. ¿Qué porcentaje de artículos ofrece garantía?
========================================================== */

SELECT
    ROUND(
        100 * COUNTIF(
            garantia IS NOT NULL
            AND garantia <> ''
        ) / COUNT(*),
        2
    ) AS porcentaje_con_garantia
FROM publicaciones;


/* ==========================================================
5. ¿Qué métodos de envío ofrecen?
========================================================== */

SELECT
    shipping_mode,
    COUNT(*) AS cantidad_publicaciones
FROM publicaciones
GROUP BY shipping_mode
ORDER BY cantidad_publicaciones DESC;


/* ==========================================================
6. Distribución por producto monitoreado
========================================================== */

SELECT
    product_name,
    COUNT(*) AS cantidad_publicaciones
FROM publicaciones
GROUP BY product_name
ORDER BY cantidad_publicaciones DESC;


/* ==========================================================
7. Evolución de snapshots
========================================================== */

SELECT
    snapshot_date,
    COUNT(*) AS registros
FROM publicaciones
GROUP BY snapshot_date
ORDER BY snapshot_date;


/* ==========================================================
8. Publicaciones por ejecución ETL
========================================================== */

SELECT
    job_run,
    COUNT(*) AS registros
FROM publicaciones
GROUP BY job_run
ORDER BY job_run DESC;