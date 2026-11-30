CREATE TABLE IF NOT EXISTS
`mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`
(
  JOB_RUN DATETIME NOT NULL,
  source_mode STRING,
  is_synthetic BOOL,
  site_id STRING,
  configured_product_id STRING,
  configured_product_line STRING,
  configured_product_variant STRING,
  search_query STRING,
  item_id STRING NOT NULL,
  title STRING,
  seller_id INT64,
  condition STRING,
  sold_quantity INT64,
  price NUMERIC,
  currency_id STRING,
  conversion_rate NUMERIC,
  price_usd NUMERIC,
  warranty_type STRING,
  warranty_time STRING,
  has_warranty BOOL,
  shipping_mode STRING,
  logistic_type STRING,
  free_shipping BOOL,
  local_pick_up BOOL,
  store_pick_up BOOL
);
