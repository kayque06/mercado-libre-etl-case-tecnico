"""
Configuración centralizada de logging.
"""

import logging
from typing import Final

from src.constants import (
    LOG_FORMAT,
    LOG_LEVEL,
)


LOGGER_PROPAGATE: Final[bool] = False


def setup_logger(
    name: str
) -> logging.Logger:
    """
    Crea y retorna un logger configurado.

    Evita la creación de handlers duplicados cuando
    el mismo módulo es importado más de una vez.
    """

    logger = logging.getLogger(
        name
    )

    logger.setLevel(
        LOG_LEVEL
    )

    logger.propagate = (
        LOGGER_PROPAGATE
    )

    if logger.handlers:
        return logger

    console_handler = (
        logging.StreamHandler()
    )

    console_handler.setLevel(
        LOG_LEVEL
    )

    formatter = logging.Formatter(
        LOG_FORMAT
    )

    console_handler.setFormatter(
        formatter
    )

    logger.addHandler(
        console_handler
    )

    return logger