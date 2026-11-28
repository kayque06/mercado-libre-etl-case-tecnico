"""
Constantes compartidas por los módulos de la aplicación.

Este archivo centraliza valores técnicos que no deben
estar distribuidos en diferentes partes del código.
"""

# Configuración de logging

LOG_LEVEL = "INFO"

LOG_FORMAT = (
    "%(asctime)s | "
    "%(levelname)s | "
    "%(name)s | "
    "%(message)s"
)


# Encabezados HTTP

AUTHORIZATION_HEADER = "Authorization"

BEARER_TOKEN_PREFIX = "Bearer"

CONTENT_TYPE_HEADER = "Content-Type"

JSON_CONTENT_TYPE = "application/json"


# Códigos HTTP

HTTP_OK = 200

HTTP_BAD_REQUEST = 400

HTTP_UNAUTHORIZED = 401

HTTP_FORBIDDEN = 403

HTTP_NOT_FOUND = 404

HTTP_TOO_MANY_REQUESTS = 429

HTTP_INTERNAL_SERVER_ERROR = 500

# Códigos HTTP temporales

HTTP_BAD_GATEWAY = 502

HTTP_SERVICE_UNAVAILABLE = 503

HTTP_GATEWAY_TIMEOUT = 504


# Configuración de reintentos HTTP

RETRYABLE_HTTP_STATUS_CODES = (
    HTTP_TOO_MANY_REQUESTS,
    HTTP_INTERNAL_SERVER_ERROR,
    HTTP_BAD_GATEWAY,
    HTTP_SERVICE_UNAVAILABLE,
    HTTP_GATEWAY_TIMEOUT,
)

RETRYABLE_HTTP_METHODS = frozenset({
    "GET",
})

# Estrategias de carga

LOAD_STRATEGY_APPEND = "append"

ALLOWED_LOAD_STRATEGIES = {
    LOAD_STRATEGY_APPEND
}


# Proveedores de almacenamiento

STORAGE_PROVIDER_BIGQUERY = "bigquery"

ALLOWED_STORAGE_PROVIDERS = {
    STORAGE_PROVIDER_BIGQUERY
}


# Modelos de datos

DATA_MODEL_SNAPSHOT = "snapshot"

ALLOWED_DATA_MODELS = {
    DATA_MODEL_SNAPSHOT
}


# Sitios habilitados

SITE_ID_ARGENTINA = "MLA"

ALLOWED_SITE_IDS = {
    SITE_ID_ARGENTINA
}


# Condiciones de los artículos

ITEM_CONDITION_NEW = "new"

ITEM_CONDITION_USED = "used"

ITEM_CONDITION_REFURBISHED = "refurbished"


# Identificadores de atributos

ATTRIBUTE_BRAND = "BRAND"

ATTRIBUTE_LINE = "LINE"

ATTRIBUTE_MODEL = "MODEL"

ATTRIBUTE_ITEM_CONDITION = "ITEM_CONDITION"

ATTRIBUTE_GTIN = "GTIN"

ATTRIBUTE_MPN = "MPN"

ATTRIBUTE_SELLER_SKU = "SELLER_SKU"

ATTRIBUTE_GRADING = "GRADING"

ATTRIBUTE_INTERNAL_MEMORY = "INTERNAL_MEMORY"

ATTRIBUTE_RAM_MEMORY = "RAM_MEMORY"

ATTRIBUTE_COLOR = "COLOR"

ATTRIBUTE_IS_DUAL_SIM = "IS_DUAL_SIM"


# Identificadores de términos de venta

SALE_TERM_WARRANTY_TYPE = "WARRANTY_TYPE"

SALE_TERM_WARRANTY_TIME = "WARRANTY_TIME"


# Valores sin garantía

NO_WARRANTY_VALUES = {
    "sem garantia",
    "sin garantía",
    "sin garantia",
    "no warranty"
}


# Columnas de auditoría

JOB_RUN_ID_COLUMN = "job_run_id"

JOB_RUN_COLUMN = "job_run"

SNAPSHOT_DATE_COLUMN = "snapshot_date"

LOAD_TIMESTAMP_COLUMN = "load_timestamp"


# Formatos de fecha y hora

DATE_FORMAT = "%Y-%m-%d"

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"