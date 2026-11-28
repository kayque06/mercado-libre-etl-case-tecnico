"""
Configuración centralizada de logging.
"""

import logging

from src.constants import LOG_FORMAT, LOG_LEVEL


def setup_logger(name: str) -> logging.Logger:
    """
    Crea y retorna un logger configurado.
    """

    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.setLevel(LOG_LEVEL)

        console_handler = logging.StreamHandler()

        console_handler.setFormatter(
            logging.Formatter(LOG_FORMAT)
        )

        logger.addHandler(console_handler)

    return logger