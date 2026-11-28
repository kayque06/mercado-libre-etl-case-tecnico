CREATE TABLE publicaciones (

    -- Información del snapshot

    job_run TIMESTAMP,
    snapshot_date DATE,

    -- Producto monitoreado

    product_id STRING,
    product_name STRING,

    -- Publicación

    item_id STRING,
    titulo STRING,
    permalink STRING,

    -- Vendedor

    seller_id STRING,
    seller_nickname STRING,

    -- Precios

    precio NUMERIC,
    moneda STRING,
    precio_usd NUMERIC,

    -- Características del producto

    condicion STRING,
    garantia STRING,

    -- Información de envío

    shipping_mode STRING,

    -- Métricas comerciales

    sold_quantity INT64,

    -- Auditoría

    load_timestamp TIMESTAMP

);