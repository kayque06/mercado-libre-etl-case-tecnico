"""Testes de snapshots locais e carga opcional no BigQuery."""

import json
from copy import deepcopy
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src.config_loader import ConfigLoader
from src.exceptions import DataLoadError
from src.load import Loader


def sample_dataframe(run_id="run-001"):
    return pd.DataFrame([
        {
            "JOB_RUN_ID": run_id,
            "JOB_RUN": pd.Timestamp("2026-12-01 10:00:00"),
            "dt_carga": pd.Timestamp("2026-12-01 10:00:05"),
            "source_mode": "file",
            "source_origin": "local",
            "http_integration": False,
            "is_synthetic": True,
            "item_id": "MLA-DEMO-001",
        }
    ])


def test_save_csv_creates_latest_snapshot_and_manifest(tmp_path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["result"]["directory"] = str(tmp_path)

    paths = Loader(settings).save_csv(sample_dataframe())

    assert paths["latest"].exists()
    assert paths["snapshot"].exists()
    assert paths["manifest"].exists()
    assert len(pd.read_csv(paths["latest"])) == 1
    assert len(pd.read_csv(paths["snapshot"])) == 1

    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    assert manifest["job_run_id"] == "run-001"
    assert manifest["row_count"] == 1
    assert manifest["source_origin"] == "local"


def test_two_runs_create_two_snapshots_and_one_latest(tmp_path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["result"]["directory"] = str(tmp_path)
    loader = Loader(settings)

    first = loader.save_csv(sample_dataframe("run-001"))
    second = loader.save_csv(sample_dataframe("run-002"))

    assert first["snapshot"].exists()
    assert second["snapshot"].exists()
    assert first["snapshot"] != second["snapshot"]
    assert len(list((tmp_path / "snapshots").glob("*.csv"))) == 2
    assert len(list((tmp_path / "runs").glob("*.json"))) == 2
    assert len(list((tmp_path / "latest").glob("*.csv"))) == 1


def test_load_skips_bigquery_when_disabled(tmp_path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["result"]["directory"] = str(tmp_path)
    settings["storage"]["load_to_bigquery"] = False
    client = MagicMock()

    result = Loader(settings, client=client).load(sample_dataframe())

    assert result["loaded"] == 0
    assert result["paths"]["snapshot"].exists()
    client.load_table_from_dataframe.assert_not_called()


def test_load_uses_configured_bigquery_table(tmp_path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["result"]["directory"] = str(tmp_path)
    settings["storage"]["load_to_bigquery"] = True
    job = MagicMock()
    job.output_rows = 1
    client = MagicMock()
    client.load_table_from_dataframe.return_value = job

    result = Loader(settings, client=client).load(sample_dataframe())

    assert result["loaded"] == 1
    job.result.assert_called_once()
    assert client.load_table_from_dataframe.call_args.args[1] == (
        f"{settings['storage']['project_id']}."
        f"{settings['storage']['dataset_id']}."
        f"{settings['storage']['table_id']}"
    )


def test_empty_dataframe_is_rejected(tmp_path):
    settings = deepcopy(ConfigLoader().load_settings())
    settings["result"]["directory"] = str(tmp_path)

    with pytest.raises(DataLoadError, match="Não existem registros"):
        Loader(settings).save_csv(pd.DataFrame())
