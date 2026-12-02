-- Consultas analíticas do case
-- Todas as respostas consideram somente o snapshot mais recente.

-- ================================================================
-- 1. Quais vendedores possuem mais de uma publicação?
-- ================================================================
WITH ultima_execucao AS (
  SELECT JOB_RUN_ID
  FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
  ORDER BY JOB_RUN DESC, dt_carga DESC
  LIMIT 1
)
SELECT
  seller_id,
  COUNT(DISTINCT item_id) AS quantidade_publicacoes
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
WHERE JOB_RUN_ID = (SELECT JOB_RUN_ID FROM ultima_execucao)
GROUP BY seller_id
HAVING COUNT(DISTINCT item_id) > 1
ORDER BY quantidade_publicacoes DESC, seller_id;

-- ================================================================
-- 2. Qual é a média de vendas por vendedor?
-- ================================================================
WITH ultima_execucao AS (
  SELECT JOB_RUN_ID
  FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
  ORDER BY JOB_RUN DESC, dt_carga DESC
  LIMIT 1
)
SELECT
  seller_id,
  COUNT(DISTINCT item_id) AS quantidade_publicacoes,
  ROUND(AVG(sold_quantity), 2) AS media_vendas,
  SUM(sold_quantity) AS total_vendas
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
WHERE JOB_RUN_ID = (SELECT JOB_RUN_ID FROM ultima_execucao)
GROUP BY seller_id
ORDER BY media_vendas DESC, seller_id;

-- ================================================================
-- 3. Qual é o preço médio das publicações em dólares?
-- ================================================================
WITH ultima_execucao AS (
  SELECT JOB_RUN_ID
  FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
  ORDER BY JOB_RUN DESC, dt_carga DESC
  LIMIT 1
)
SELECT
  ROUND(AVG(price_usd), 2) AS preco_medio_usd,
  COUNTIF(price_usd IS NOT NULL) AS publicacoes_com_preco_convertido,
  COUNT(*) AS total_publicacoes
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
WHERE JOB_RUN_ID = (SELECT JOB_RUN_ID FROM ultima_execucao);

-- ================================================================
-- 4. Qual é o percentual de artigos com garantia?
-- ================================================================
WITH ultima_execucao AS (
  SELECT JOB_RUN_ID
  FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
  ORDER BY JOB_RUN DESC, dt_carga DESC
  LIMIT 1
)
SELECT
  COUNTIF(has_warranty) AS artigos_com_garantia,
  COUNTIF(NOT has_warranty) AS artigos_sem_garantia,
  COUNT(*) AS total_artigos,
  ROUND(100 * SAFE_DIVIDE(COUNTIF(has_warranty), COUNT(*)), 2)
    AS percentual_com_garantia
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
WHERE JOB_RUN_ID = (SELECT JOB_RUN_ID FROM ultima_execucao);

-- ================================================================
-- 5. Quais métodos de envio são oferecidos?
-- ================================================================
WITH ultima_execucao AS (
  SELECT JOB_RUN_ID
  FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
  ORDER BY JOB_RUN DESC, dt_carga DESC
  LIMIT 1
)
SELECT
  shipping_mode,
  logistic_type,
  free_shipping,
  local_pick_up,
  store_pick_up,
  COUNT(*) AS quantidade_publicacoes,
  ROUND(
    100 * SAFE_DIVIDE(COUNT(*), SUM(COUNT(*)) OVER ()),
    2
  ) AS percentual_publicacoes
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
WHERE JOB_RUN_ID = (SELECT JOB_RUN_ID FROM ultima_execucao)
GROUP BY
  shipping_mode,
  logistic_type,
  free_shipping,
  local_pick_up,
  store_pick_up
ORDER BY quantidade_publicacoes DESC;

-- ================================================================
-- Validação adicional: execuções armazenadas na tabela histórica
-- ================================================================
SELECT
  JOB_RUN_ID,
  JOB_RUN,
  dt_carga,
  source_mode,
  source_origin,
  is_synthetic,
  COUNT(*) AS quantidade_registros
FROM `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
GROUP BY
  JOB_RUN_ID,
  JOB_RUN,
  dt_carga,
  source_mode,
  source_origin,
  is_synthetic
ORDER BY JOB_RUN DESC;
