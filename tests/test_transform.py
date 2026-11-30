"""Testes da transformação final por publicação."""

import pytest

from src.exceptions import DataTransformationError
from src.extract import Extractor
from src.transform import Transformer


def transformed_dataframe():
    with Extractor() as extractor:
        extracted = extractor.extract()
    return Transformer().transform(extracted)


def test_transform_creates_twelve_new_publications():
    dataframe = transformed_dataframe()

    assert len(dataframe) == 12
    assert dataframe["item_id"].is_unique
    assert set(dataframe["condition"]) == {"new"}
    assert "MLA-DEMO-013" not in set(dataframe["item_id"])


def test_transform_creates_expected_columns():
    dataframe = transformed_dataframe()

    expected = {
        "JOB_RUN",
        "source_mode",
        "is_synthetic",
        "item_id",
        "seller_id",
        "sold_quantity",
        "price",
        "price_usd",
        "has_warranty",
        "shipping_mode",
        "logistic_type",
    }
    assert expected.issubset(dataframe.columns)


def test_transform_converts_ars_price_to_usd():
    dataframe = transformed_dataframe()
    first = dataframe.loc[dataframe["item_id"] == "MLA-DEMO-001"].iloc[0]

    assert first["price"] == 1_150_000
    assert first["conversion_rate"] == 0.001
    assert first["price_usd"] == 1_150


def test_transform_warranty_counts_match_fixture():
    dataframe = transformed_dataframe()

    assert int(dataframe["has_warranty"].sum()) == 7
    assert int((~dataframe["has_warranty"]).sum()) == 5


def test_transform_preserves_seller_distribution():
    dataframe = transformed_dataframe()

    counts = dataframe.groupby("seller_id")["item_id"].count().to_dict()
    assert counts == {1001: 4, 1002: 3, 1003: 3, 1004: 2}


def test_invalid_conversion_rate_raises_error():
    with Extractor() as extractor:
        extracted = extractor.extract()
    extracted["currency_conversion"]["rate"] = "inválida"

    with pytest.raises(DataTransformationError):
        Transformer().transform(extracted)
