/*
==========================================================
Tabla historica de publicaciones de Mercado Libre
==========================================================

Granularidad:
    Una fila por publicacion y ejecucion del proceso ETL.

Estrategia:
    Snapshot historico con carga append.
*/

CREATE TABLE IF NOT EXISTS
`mercado-libre-etl-case.mercado_libre_etl.publicaciones`
(
    job_run_id STRING NOT NULL,
    job_run TIMESTAMP NOT NULL,
    snapshot_date DATE NOT NULL,
    load_timestamp TIMESTAMP NOT NULL,
    site_id STRING NOT NULL,

    configured_product_id STRING,
    configured_product_line STRING,
    configured_product_variant STRING,
    search_query STRING,
    matched_product_ids ARRAY<STRING>,
    matched_product_lines ARRAY<STRING>,
    matched_product_variants ARRAY<STRING>,
    matched_search_queries ARRAY<STRING>,
    search_match_count INT64,

    item_id STRING NOT NULL,
    parent_item_id STRING,
    title STRING,
    permalink STRING,
    category_id STRING,
    domain_id STRING,
    listing_type_id STRING,

    catalog_product_id STRING,
    catalog_match_found BOOL,
    catalog_match_method STRING,
    catalog_match_count INT64,
    catalog_search_product_id STRING,
    catalog_search_product_name STRING,
    catalog_search_status STRING,
    catalog_search_domain_id STRING,
    catalog_detected_brand STRING,
    catalog_detected_line STRING,
    catalog_detected_model STRING,
    catalog_gtin STRING,
    catalog_listing BOOL,
    user_product_id STRING,
    family_id STRING,
    family_name STRING,

    item_status STRING,
    item_sub_status ARRAY<STRING>,
    item_tags ARRAY<STRING>,
    variation_count INT64,
    detected_brand STRING,
    detected_line STRING,
    detected_model STRING,
    item_condition STRING,
    grading STRING,
    gtin STRING,
    mpn STRING,
    seller_sku STRING,
    internal_memory STRING,
    ram_memory STRING,
    color STRING,
    is_dual_sim BOOL,

    seller_id INT64,
    seller_nickname STRING,
    seller_reputation_level STRING,
    seller_power_status STRING,
    seller_transactions_total INT64,
    seller_transactions_completed INT64,
    seller_transactions_canceled INT64,
    seller_city STRING,
    seller_state STRING,
    seller_country STRING,

    price NUMERIC,
    base_price NUMERIC,
    original_price NUMERIC,
    currency_id STRING,
    price_usd NUMERIC,
    conversion_rate NUMERIC,
    conversion_created_at TIMESTAMP,

    warranty_type STRING,
    warranty_time STRING,
    has_warranty BOOL,
    shipping_mode STRING,
    logistic_type STRING,
    free_shipping BOOL,
    local_pick_up BOOL,
    store_pick_up BOOL,
    shipping_tags ARRAY<STRING>,
    sold_quantity INT64,

    start_time TIMESTAMP,
    stop_time TIMESTAMP,
    end_time TIMESTAMP,
    expiration_time TIMESTAMP,
    date_created TIMESTAMP,
    last_updated TIMESTAMP
)
PARTITION BY snapshot_date
CLUSTER BY item_id, seller_id, configured_product_id, catalog_product_id
OPTIONS (
    description = 'Snapshot historico de publicaciones y su asociacion con productos oficiales del catalogo de Mercado Libre.',
    require_partition_filter = true
);
