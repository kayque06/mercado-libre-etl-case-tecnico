"""Carrega e valida os três arquivos de configuração."""

import json
from pathlib import Path
from src.constants import ALLOWED_SOURCE_MODES
from src.exceptions import ConfigurationError


class ConfigLoader:
    def __init__(self):
        self.project_root = Path(__file__).resolve().parent.parent
        self.config_path = self.project_root / "config"

    def _load(self, name):
        path = self.config_path / name
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise ConfigurationError(f"Arquivo não encontrado: {path}") from error
        except json.JSONDecodeError as error:
            raise ConfigurationError(f"JSON inválido: {path}") from error
        if not isinstance(content, dict):
            raise ConfigurationError(f"{name} deve conter um objeto JSON")
        return content

    def load_settings(self):
        settings = self._load("settings.json")
        for section in ("source", "api", "extraction", "currency", "storage", "result"):
            if section not in settings or not isinstance(settings[section], dict):
                raise ConfigurationError(f"Seção obrigatória ausente: {section}")
        mode = settings["source"].get("mode")
        if mode not in ALLOWED_SOURCE_MODES:
            raise ConfigurationError("source.mode deve ser api ou file")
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
        if not str(content.get("base_url", "")).startswith("https://"):
            raise ConfigurationError("base_url deve usar HTTPS")
        return content

    def get_enabled_products(self):
        return [p for p in self.load_products()["products"] if p.get("enabled")]
