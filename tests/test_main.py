"""Teste integrado do pipeline em modo arquivo."""

from pathlib import Path

import pandas as pd

import main as main_module
from src.config_loader import ConfigLoader


def test_run_pipeline_creates_final_csv(tmp_path: Path, monkeypatch):
    original_load_settings = ConfigLoader.load_settings

    def load_settings_for_test(self):
        settings = original_load_settings(self)
        settings["result"]["directory"] = str(tmp_path)
        settings["storage"]["load_to_bigquery"] = False
        return settings

    monkeypatch.setattr(ConfigLoader, "load_settings", load_settings_for_test)

    summary = main_module.run_pipeline()
    result = tmp_path / "tb_publicaciones_mercado_libre.csv"

    assert summary == {"extracted": 13, "transformed": 12, "loaded": 0}
    assert result.exists()
    assert len(pd.read_csv(result)) == 12


def test_main_returns_zero_for_success(monkeypatch):
    monkeypatch.setattr(main_module, "run_pipeline", lambda: {})
    assert main_module.main() == 0
