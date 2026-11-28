"""
Cliente responsable de la comunicación con las APIs de Mercado Libre.
"""

import requests

from src.config_loader import ConfigLoader
from src.logger import setup_logger


logger = setup_logger(__name__)


class MercadoLibreAPI:

    def __init__(self):

        self.config_loader = ConfigLoader()

        endpoints_config = (
            self.config_loader.load_endpoints()
        )

        settings = (
            self.config_loader.load_settings()
        )

        self.base_url = (
            endpoints_config["base_url"]
        )

        self.timeout = (
            settings["api"]["timeout"]
        )

    def search_products(
        self,
        site_id: str,
        product_name: str,
        limit: int,
        offset: int
    ) -> dict:
        """
        Busca publicaciones de un producto.
        """

        endpoint = (
            self.config_loader
            .get_endpoint("search")
            .format(site_id=site_id)
        )

        url = f"{self.base_url}{endpoint}"

        params = {
            "q": product_name,
            "limit": limit,
            "offset": offset
        }

        logger.info(
            f"Buscando publicaciones para: "
            f"{product_name}"
        )

        response = requests.get(
            url,
            params=params,
            timeout=self.timeout
        )

        logger.info(
            f"URL ejecutada: {response.url}"
        )

        logger.info(
            f"Status Code: {response.status_code}"
        )

        if response.status_code != 200:

            logger.error(
                f"Error API Mercado Libre: "
                f"{response.text}"
            )

            response.raise_for_status()

        return response.json()

    def get_item_detail(
        self,
        item_id: str
    ) -> dict:
        """
        Obtiene el detalle completo de una publicación.
        """

        endpoint = (
            self.config_loader
            .get_endpoint("item_detail")
            .format(item_id=item_id)
        )

        url = f"{self.base_url}{endpoint}"

        logger.info(
            f"Obteniendo detalle del ítem: "
            f"{item_id}"
        )

        response = requests.get(
            url,
            timeout=self.timeout
        )

        logger.info(
            f"Status Code: {response.status_code}"
        )

        if response.status_code != 200:

            logger.error(
                f"Error API Mercado Libre: "
                f"{response.text}"
            )

            response.raise_for_status()

        return response.json()

    def get_currencies(self):
        """
        Obtiene las monedas disponibles.
        """

        endpoint = (
            self.config_loader
            .get_endpoint("currencies")
        )

        url = f"{self.base_url}{endpoint}"

        logger.info(
            "Consultando monedas disponibles"
        )

        response = requests.get(
            url,
            timeout=self.timeout
        )

        logger.info(
            f"Status Code: {response.status_code}"
        )

        if response.status_code != 200:

            logger.error(
                f"Error API Mercado Libre: "
                f"{response.text}"
            )

            response.raise_for_status()

        return response.json()

    def get_currency_conversion(
        self,
        from_currency: str,
        to_currency: str,
        amount: float
    ) -> dict:
        """
        Obtiene la conversión entre monedas.
        """

        endpoint = (
            self.config_loader
            .get_endpoint("currency_conversion")
        )

        url = f"{self.base_url}{endpoint}"

        params = {
            "from": from_currency,
            "to": to_currency,
            "amount": amount
        }

        logger.info(
            f"Convirtiendo "
            f"{from_currency} a {to_currency}"
        )

        response = requests.get(
            url,
            params=params,
            timeout=self.timeout
        )

        logger.info(
            f"Status Code: {response.status_code}"
        )

        if response.status_code != 200:

            logger.error(
                f"Error API Mercado Libre: "
                f"{response.text}"
            )

            response.raise_for_status()

        return response.json()