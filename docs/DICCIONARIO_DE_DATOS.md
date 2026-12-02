# Diccionario de datos

## Visión general

**Tabla:** `mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre`

**Granularidad:** una fila por publicación y por ejecución.

**Clave lógica:** `JOB_RUN_ID + item_id`.

> Los datos utilizados en la demostración son sintéticos y no representan información oficial de Mercado Libre.

## Publicación

| Campo       | Tipo   | Nulo | Descripción 
| `item_id`   | STRING |  No  | Identificador de la publicación dentro del snapshot. 
| `title`     | STRING |  Sí  | Título de la publicación. 
| `seller_id` | INT64  |  Sí  | Identificador del vendedor. 
| `site_id`   | STRING |  Sí  | Sitio consultado. El caso utiliza `MLA`. 
| `condition` | STRING |  Sí  | Condición del artículo. La salida conserva únicamente `new`. 

------------

## Producto y búsqueda

| Campo                         | Tipo      | Nulo  | Descripción 
| `configured_product_id`       | STRING    | Sí    | Identificador interno definido en `products.json`. 
| `configured_product_line`     | STRING    | Sí    | Línea configurada del producto. 
| `configured_product_variant`  | STRING    | Sí    | Variante o modelo buscado. 
| `search_query`                | STRING    | Sí    | Texto enviado al endpoint de búsqueda. 

------------

## Ventas y precios

| Campo             | Tipo      | Nulo  | Descripción 
| `sold_quantity`   | INT64     | Sí    | Cantidad vendida informada. `NULL` significa no informado, no cero. 
| `price`           | FLOAT64   | Sí    | Precio en la moneda original. 
| `currency_id`     | STRING    | Sí    | Moneda original del precio. 
| `conversion_rate` | FLOAT64   | Sí    | Tasa aplicada a la conversión. 
| `price_usd`       | FLOAT64   | Sí    | Precio convertido a dólares. 

Regla principal: price_usd = price × conversion_rate

------------

## Garantía

| Campo             | Tipo      | Nulo  | Descripción 
| `has_warranty`    | BOOL      | No    | Indica si la publicación posee garantía. 
| `warranty_type`   | STRING    | Sí    | Tipo de garantía.
| `warranty_time`   | STRING    | Sí    | Plazo de garantía. 

Cuando `has_warranty = false`, los campos de tipo y plazo pueden permanecer nulos.

------------

## Logística

| Campo             | Tipo      | Nulo  | Descripción 
| `shipping_mode`   | STRING    | Sí    | Modalidad de envío. 
| `logistic_type`   | STRING    | Sí    | Tipo logístico. 
| `free_shipping`   | BOOL      | No    | Indica envío gratuito. 
| `local_pick_up`   | BOOL      | No    | Indica retiro local. 
| `store_pick_up`   | BOOL      | No    | Indica retiro en tienda. 

Los campos booleanos se normalizan con `false` cuando la opción no está informada.

------------

## Auditoría del ETL

| Campo             | Tipo      | Nulo  | Descripción 
| `JOB_RUN_ID`      | STRING    | No    | UUID único de la ejecución y del snapshot. 
| `JOB_RUN`         | DATETIME  | No    | Inicio de la ejecución en UTC. 
| `dt_carga`        | DATETIME  | No    | Momento en que los datos quedaron preparados para persistencia. 
| `source_origin`   | STRING    | Sí    | Origen: `official`, `mock` o `local`. 
| `is_synthetic`    | BOOL      | No    | Identifica datos sintéticos. 

Los campos técnicos se ubican al final para priorizar la lectura analítica.

------------

## Reglas de calidad

- 120 vendedores distintos.
- Solo publicaciones con `condition = new`.
- Un único `JOB_RUN_ID`, `JOB_RUN` y `dt_carga` por ejecución.
- Sin duplicados para la combinación `JOB_RUN_ID + item_id`.
- Cobertura de conversión a USD del 100 % en el dataset final.

## Decisiones de diseño

- Se utilizó una tabla desnormalizada para simplificar las consultas del caso.
- Los valores nulos se mantienen cuando representan información no disponible.
- `source_origin` e `is_synthetic` garantizan transparencia sobre la procedencia.
- La inteligencia artificial se utilizó como apoyo para revisar alternativas, ampliar pruebas y organizar la documentación. Las decisiones y validaciones finales fueron realizadas durante la implementación.

## Limitaciones

- Los datos son sintéticos.
- La API mock no es una fuente oficial.
- Las métricas no representan el marketplace real.
- El volumen demuestra funcionalidad, no rendimiento productivo.
