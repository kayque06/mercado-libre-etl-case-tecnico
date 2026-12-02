"""Teste integrado do pipeline em modo local reproduzível."""

from copy import deepcopy

import pandas as pd

import main as main_module
from src.config_loader import ConfigLoader


def test_run_pipeline_creates_five_hundred_rows(tmp_path, monkeypatch):
    original_load_settings = ConfigLoader.load_settings

    def load_test_settings(self):
        settings = deepcopy(original_load_settings(self))
        settings["source"].update({"mode": "file", "origin": "local"})
        settings["result"]["directory"] = str(tmp_path)
        settings["storage"]["load_to_bigquery"] = False
        return settings

    monkeypatch.setattr(ConfigLoader, "load_settings", load_test_settings)

    summary = main_module.run_pipeline()
    output = (
        tmp_path 
        / "latest"
        / "tb_publicaciones_mercado_libre.csv"
    )
    
    assert summary == {
        "extracted": 510,
        "transformed": 500,
        "loaded": 0,
    }
    assert output.exists()
    assert len(pd.read_csv(output)) == 500


def test_main_returns_zero_on_success(monkeypatch):
    monkeypatch.setattr(main_module, "run_pipeline", lambda: {})
    assert main_module.main() == 0
