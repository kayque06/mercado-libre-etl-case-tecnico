/*
==========================================================
Tabla historica de publicaciones de Mercado Libre
==========================================================

Granularidad:
    Una fila por publicacion y ejecucion del proceso ETL.

Estrategia:
    Snapshot historico con carga append.

Particionamiento:
    snapshot_date.

Clustering:
    item_id,
    seller_id,
    configured_product_id,
    catalog_product_id.
*/

CREATE TABLE IF NOT EXISTS
`mercado-libre-etl-case.mercado_libre_etl.publicaciones`
(
    -- Auditoria y ejecucion
    job_run_id STRING NOT NULL,
    job_run TIMESTAMP NOT NULL,
    snapshot_date DATE NOT NULL,
    load_timestamp TIMESTAMP NOT NULL,

    -- Sitio de Mercado Libre
    site_id STRING NOT NULL,

    -- Clasificacion configurada en products.json
    configured_product_id STRING,
    configured_product_line STRING,
    configured_product_variant STRING,
    search_query STRING,

    -- Asociaciones con todas las busquedas coincidentes
    matched_product_ids ARRAY<STRING>,
    matched_product_lines ARRAY<STRING>,
    matched_product_variants ARRAY<STRING>,
    matched_search_queries ARRAY<STRING>,
    search_match_count INT64,

    -- Identificacion de la publicacion
    item_id STRING NOT NULL,
    parent_item_id STRING,
    title STRING,
    permalink STRING,
    category_id STRING,
    domain_id STRING,
    listing_type_id STRING,

    -- Catalogo y User Products
    catalog_product_id STRING,
    catalog_listing BOOL,
    user_product_id STRING,
    family_id STRING,
    family_name STRING,

    -- Estado de la publicacion
    item_status STRING,
    item_sub_status ARRAY<STRING>,
    item_tags ARRAY<STRING>,
    variation_count INT64,

    -- Producto detectado mediante atributos
    detected_brand STRING,
    detected_line STRING,
    detected_model STRING,
    item_condition STRING,
    grading STRING,

    -- Identificadores comerciales
    gtin STRING,
    mpn STRING,
    seller_sku STRING,

    -- Caracteristicas tecnicas
    internal_memory STRING,
    ram_memory STRING,
    color STRING,
    is_dual_sim BOOL,

    -- Vendedor
    seller_id INT64,
    seller_nickname STRING,
    seller_reputation_level STRING,
    seller_power_status STRING,
    seller_transactions_total INT64,
    seller_transactions_completed INT64,
    seller_transactions_canceled INT64,

    -- Ubicacion del vendedor
    seller_city STRING,
    seller_state STRING,
    seller_country STRING,

    -- Precios
    price NUMERIC,
    base_price NUMERIC,
    original_price NUMERIC,
    currency_id STRING,
    price_usd NUMERIC,
    conversion_rate NUMERIC,
    conversion_created_at TIMESTAMP,

    -- Garantia
    warranty_type STRING,
    warranty_time STRING,
    has_warranty BOOL,

    -- Informacion de envio
    shipping_mode STRING,
    logistic_type STRING,
    free_shipping BOOL,
    local_pick_up BOOL,
    store_pick_up BOOL,
    shipping_tags ARRAY<STRING>,

    -- Metricas comerciales
    sold_quantity INT64,

    -- Ciclo de vida de la publicacion
    start_time TIMESTAMP,
    stop_time TIMESTAMP,
    end_time TIMESTAMP,
    expiration_time TIMESTAMP,
    date_created TIMESTAMP,
    last_updated TIMESTAMP
)
PARTITION BY snapshot_date
CLUSTER BY
    item_id,
    seller_id,
    configured_product_id,
    catalog_product_id
OPTIONS (
    description = 'Snapshot historico de publicaciones encontradas mediante las APIs oficiales de Mercado Libre. Cada fila representa el estado conocido de una publicacion durante una ejecucion especifica del proceso ETL.',
    require_partition_filter = true
);


