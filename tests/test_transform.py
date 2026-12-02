"""Testes da transformação pandas com 500 publicações finais."""

from copy import deepcopy
from unittest.mock import MagicMock

import pytest

from src.config_loader import ConfigLoader
from src.exceptions import DataTransformationError
from src.extract import Extractor
from src.transform import Transformer


def make_file_loader():
    real_loader = ConfigLoader()
    settings = deepcopy(real_loader.load_settings())
    settings["source"].update({"mode": "file", "origin": "local"})

    loader = MagicMock()
    loader.project_root = real_loader.project_root
    loader.load_settings.return_value = settings
    loader.get_enabled_products.return_value = real_loader.get_enabled_products()
    return loader


def transformed_dataframe():
    loader = make_file_loader()
    with Extractor(config_loader=loader) as extractor:
        extracted = extractor.extract()
    return Transformer(config_loader=loader).transform(extracted)


def test_transform_creates_five_hundred_new_publications():
    dataframe = transformed_dataframe()

    assert len(dataframe) == 500
    assert dataframe["item_id"].is_unique
    assert set(dataframe["condition"]) == {"new"}
    assert "MLA-DEMO-051" not in set(dataframe["item_id"])
    assert "MLA-DEMO-052" not in set(dataframe["item_id"])


def test_transform_creates_audit_fields():
    dataframe = transformed_dataframe()

    assert dataframe["JOB_RUN"].nunique() == 1
    assert set(dataframe["source_mode"]) == {"file"}
    assert set(dataframe["source_origin"]) == {"local"}
    assert set(dataframe["http_integration"]) == {False}
    assert set(dataframe["is_synthetic"]) == {True}


def test_transform_converts_ars_price_to_usd():
    dataframe = transformed_dataframe()
    item = dataframe.loc[dataframe["item_id"] == "MLA-DEMO-001"].iloc[0]

    assert item["price"] == 987_000
    assert item["conversion_rate"] == 0.001
    assert item["price_usd"] == 987


def test_transform_warranty_counts_match_fixture():
    dataframe = transformed_dataframe()

    assert int(dataframe["has_warranty"].sum()) == 300
    assert int((~dataframe["has_warranty"]).sum()) == 200


def test_transform_preserves_seller_distribution():
    dataframe = transformed_dataframe()
    counts = dataframe.groupby("seller_id")["item_id"].count().to_dict()

    assert counts == {
        1001: 44,
        1002: 44,
        1003: 41,
        1004: 40,
        1005: 43,
        1006: 40,
        1007: 43,
        1008: 40,
        1009: 41,
        1010: 43,
        1011: 43,
        1012: 38,
    }


def test_invalid_conversion_rate_raises_error():
    loader = make_file_loader()
    with Extractor(config_loader=loader) as extractor:
        extracted = extractor.extract()
    extracted["currency_conversion"]["rate"] = "inválida"

    with pytest.raises(DataTransformationError, match="Falha ao transformar"):
        Transformer(config_loader=loader).transform(extracted)
        
def test_transform_creates_audit_fields():
    dataframe = transformed_dataframe()

    assert dataframe["JOB_RUN_ID"].nunique() == 1
    assert dataframe["JOB_RUN_ID"].notna().all()

    assert dataframe["JOB_RUN"].nunique() == 1
    assert dataframe["JOB_RUN"].notna().all()

    assert dataframe["dt_carga"].nunique() == 1
    assert dataframe["dt_carga"].notna().all()

    assert (
        dataframe["dt_carga"].iloc[0]
        >= dataframe["JOB_RUN"].iloc[0]
    )

    assert set(dataframe["source_mode"]) == {
        "file"
    }

    assert set(dataframe["source_origin"]) == {
        "local"
    }

    assert set(dataframe["http_integration"]) == {
        False
    }

    assert set(dataframe["is_synthetic"]) == {
        True
    }
    
def test_each_transformer_creates_a_new_run_id():
    loader = make_file_loader()

    with Extractor(
        config_loader=loader
    ) as extractor:
        extracted = extractor.extract()

    first_dataframe = Transformer(
        config_loader=loader
    ).transform(
        extracted
    )

    second_dataframe = Transformer(
        config_loader=loader
    ).transform(
        extracted
    )

    first_run_id = first_dataframe[
        "JOB_RUN_ID"
    ].iloc[0]

    second_run_id = second_dataframe[
        "JOB_RUN_ID"
    ].iloc[0]

    assert first_run_id != second_run_id
