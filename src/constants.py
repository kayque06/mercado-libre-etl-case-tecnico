"""
Constantes de la aplicación.
Centraliza valores reutilizados en múltiples módulos.
"""

# Condiciones de producto

NEW_CONDITION = "new"

# Configuración de logging

LOG_LEVEL = "INFO"

LOG_FORMAT = (
    "%(asctime)s | "
    "%(levelname)s | "
    "%(name)s | "
    "%(message)s"
)

# Campos de snapshot

SNAPSHOT_COLUMN = "snapshot_date"
JOB_RUN_COLUMN = "job_run"

# Formatos

DATE_FORMAT = "%Y-%m-%d"
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"