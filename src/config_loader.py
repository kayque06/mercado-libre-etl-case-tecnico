"""Carrega e valida os arquivos de configuração do ETL."""

import json
from pathlib import Path
from urllib.parse import urlparse

from src.constants import ALLOWED_SOURCE_MODES
from src.exceptions import ConfigurationError


class ConfigLoader:
    """Centraliza a leitura das configurações utilizadas pelo pipeline."""

    REQUIRED_SECTIONS = (
        "source",
        "api",
        "extraction",
        "currency",
        "storage",
        "result",
    )
    ALLOWED_ORIGINS = {"official", "mock", "local"}

    def __init__(self):
        self.project_root = Path(__file__).resolve().parent.parent
        self.config_path = self.project_root / "config"

    def _load(self, file_name):
        path = self.config_path / file_name
        try:
            content = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError as error:
            raise ConfigurationError(f"Arquivo não encontrado: {path}") from error
        except json.JSONDecodeError as error:
            raise ConfigurationError(f"JSON inválido: {path}") from error

        if not isinstance(content, dict):
            raise ConfigurationError(f"{file_name} deve conter um objeto JSON")
        return content

    def load_settings(self):
        settings = self._load("settings.json")

        missing = [
            section
            for section in self.REQUIRED_SECTIONS
            if not isinstance(settings.get(section), dict)
        ]
        if missing:
            raise ConfigurationError(
                f"Seções obrigatórias ausentes ou inválidas: {', '.join(missing)}"
            )

        source = settings["source"]
        mode = source.get("mode")
        origin = source.get("origin")

        if mode not in ALLOWED_SOURCE_MODES:
            raise ConfigurationError("source.mode deve ser api ou file")
        if origin not in self.ALLOWED_ORIGINS:
            raise ConfigurationError("source.origin deve ser official, mock ou local")
        if (mode, origin) not in {
            ("api", "official"),
            ("api", "mock"),
            ("file", "local"),
        }:
            raise ConfigurationError(
                "Combinação inválida: use api/official, api/mock ou file/local"
            )
        if settings["extraction"].get("page_size") != 50:
            raise ConfigurationError("extraction.page_size deve ser 50")

        return settings

    def load_products(self):
        content = self._load("products.json")
        products = content.get("products")
        if not isinstance(products, list) or not products:
            raise ConfigurationError("products.json deve conter uma lista não vazia")
        return content

    def load_endpoints(self):
        content = self._load("endpoints.json")
        base_urls = content.get("base_urls")
        endpoints = content.get("endpoints")

        if not isinstance(base_urls, dict) or not isinstance(endpoints, dict):
            raise ConfigurationError("endpoints.json deve conter base_urls e endpoints")

        source = self.load_settings()["source"]
        if source["mode"] == "file":
            return {"base_url": None, "endpoints": endpoints}

        origin = source["origin"]
        base_url = str(base_urls.get(origin, "")).strip().rstrip("/")
        parsed_url = urlparse(base_url)
        is_https = parsed_url.scheme == "https"
        is_local_mock = (
            origin == "mock"
            and parsed_url.scheme == "http"
            and parsed_url.hostname in {"127.0.0.1", "localhost"}
        )

        if not base_url:
            raise ConfigurationError(f"base_url não configurada para {origin}")
        if not is_https and not is_local_mock:
            raise ConfigurationError(
                "APIs públicas devem usar HTTPS; HTTP é permitido apenas no mock local"
            )

        return {"base_url": base_url, "endpoints": endpoints}

    def get_enabled_products(self):
        return [
            product
            for product in self.load_products()["products"]
            if product.get("enabled")
        ]
