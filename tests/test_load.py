"""Testes da gravação do resultado e carga opcional."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd

from src.config_loader import ConfigLoader
from src.load import Loader


def settings_for_tmp_path(tmp_path: Path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["result"]["directory"] = str(tmp_path)
    settings["storage"]["load_to_bigquery"] = False
    return settings


def test_save_csv_creates_final_file(tmp_path: Path):
    settings = settings_for_tmp_path(tmp_path)
    dataframe = pd.DataFrame([{"item_id": "MLA1", "price_usd": 100.0}])

    path = Loader(settings).save_csv(dataframe)

    assert path == tmp_path / "tb_publicaciones_mercado_libre.csv"
    assert path.exists()
    assert len(pd.read_csv(path)) == 1


def test_load_saves_csv_without_bigquery(tmp_path: Path):
    settings = settings_for_tmp_path(tmp_path)
    dataframe = pd.DataFrame([{"item_id": "MLA1"}])
    client = MagicMock()

    loaded = Loader(settings, client=client).load(dataframe)

    assert loaded == 0
    client.load_table_from_dataframe.assert_not_called()


def test_load_uses_configured_bigquery_table(tmp_path: Path):
    settings = settings_for_tmp_path(tmp_path)
    settings["storage"]["load_to_bigquery"] = True
    dataframe = pd.DataFrame([{"item_id": "MLA1"}])
    job = MagicMock()
    job.output_rows = 1
    client = MagicMock()
    client.load_table_from_dataframe.return_value = job

    loaded = Loader(settings, client=client).load(dataframe)

    assert loaded == 1
    job.result.assert_called_once()
    assert client.load_table_from_dataframe.call_args.args[1] == (
        "mercado-libre-etl-case.mercado_libre_etl."
        "tb_publicaciones_mercado_libre"
    )
