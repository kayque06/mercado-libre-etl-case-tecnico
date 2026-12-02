-- BigQuery: histórico de publicações processadas pelo ETL.
-- Os campos analíticos aparecem primeiro.
-- Os campos técnicos e de auditoria ficam no final.

CREATE SCHEMA IF NOT EXISTS
  `mercado-libre-etl-case.mercado_libre_etl`;

CREATE TABLE IF NOT EXISTS
  `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
(
  -- Publicação e vendedor
  item_id STRING NOT NULL,
  title STRING,
  seller_id INT64,
  site_id STRING,
  condition STRING,

  -- Produto pesquisado
  configured_product_id STRING,
  configured_product_line STRING,
  configured_product_variant STRING,
  search_query STRING,

  -- Vendas e preços
  sold_quantity INT64,
  price FLOAT64,
  currency_id STRING,
  conversion_rate FLOAT64,
  price_usd FLOAT64,

  -- Garantia
  has_warranty BOOL,
  warranty_type STRING,
  warranty_time STRING,

  -- Logística
  shipping_mode STRING,
  logistic_type STRING,
  free_shipping BOOL,
  local_pick_up BOOL,
  store_pick_up BOOL,

  -- Auditoria e origem do ETL
  JOB_RUN_ID STRING NOT NULL,
  JOB_RUN DATETIME NOT NULL,
  dt_carga DATETIME NOT NULL,
  source_origin STRING,
  is_synthetic BOOL
)
PARTITION BY DATE(dt_carga)
CLUSTER BY
  configured_product_id,
  seller_id,
  JOB_RUN_ID
OPTIONS (
  description = 'Histórico de snapshots das publicações processadas pelo ETL do case Mercado Livre'
);