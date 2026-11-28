"""
Responsable de cargar y disponibilizar
las configuraciones de la aplicación.
"""

import json
from pathlib import Path


class ConfigLoader:

    def __init__(self):
        self.config_path = Path("config")

    def load_settings(self):
        """
        Carga las configuraciones generales del ETL.
        """
        file_path = self.config_path / "settings.json"

        with open(file_path, encoding="utf-8") as file:
            return json.load(file)

    def load_products(self):
        """
        Carga la lista de productos configurados.
        """
        file_path = self.config_path / "products.json"

        with open(file_path, encoding="utf-8") as file:
            return json.load(file)

    def load_endpoints(self):
        """
        Carga la configuración de endpoints.
        """
        file_path = self.config_path / "endpoints.json"

        with open(file_path, encoding="utf-8") as file:
            return json.load(file)

    def get_enabled_products(self):
        """
        Retorna únicamente los productos habilitados.
        """

        products = self.load_products()["products"]

        return [
            product
            for product in products
            if product["enabled"]
        ]

    def get_endpoint(
        self,
        endpoint_name: str
    ):
        """
        Retorna un endpoint específico.
        """

        endpoints = self.load_endpoints()

        return (
            endpoints["endpoints"]
            [endpoint_name]
        )