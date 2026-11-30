-- 1. Vendedores com múltiplas publicações
SELECT seller_id, COUNT(DISTINCT item_id) AS cantidad_publicaciones
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
GROUP BY seller_id HAVING COUNT(DISTINCT item_id) > 1
ORDER BY cantidad_publicaciones DESC;

-- 2. Promedio de ventas por seller
SELECT seller_id, AVG(sold_quantity) AS promedio_ventas
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
GROUP BY seller_id ORDER BY promedio_ventas DESC;

-- 3. Precio promedio en dólares
SELECT AVG(price_usd) AS precio_promedio_usd
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
WHERE price_usd IS NOT NULL;

-- 4. Porcentaje de artículos con garantía
SELECT ROUND(100 * SAFE_DIVIDE(COUNTIF(has_warranty), COUNT(*)), 2) AS porcentaje_con_garantia
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`;

-- 5. Métodos de shipping ofrecidos
SELECT shipping_mode, logistic_type, free_shipping, COUNT(*) AS cantidad_publicaciones
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
GROUP BY shipping_mode, logistic_type, free_shipping
ORDER BY cantidad_publicaciones DESC;
