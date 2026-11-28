"""
Pruebas automatizadas para la carga en BigQuery.

Las pruebas utilizan mocks y no realizan conexiones reales.
"""

from unittest.mock import MagicMock

import pandas as pd
import pytest
from google.api_core.exceptions import BadRequest
from google.cloud import bigquery

from src.exceptions import DataLoadError
from src.load import Loader
from src.transform import Transformer


@pytest.fixture
def mock_client() -> MagicMock:
    """
    Crea un cliente de BigQuery simulado.
    """

    return MagicMock()


@pytest.fixture
def loader(mock_client: MagicMock) -> Loader:
    """
    Crea un Loader con cliente simulado.
    """

    return Loader(
        project_id="test-project",
        dataset_id="test_dataset",
        table_id="publicaciones",
        load_strategy="append",
        client=mock_client,
    )


@pytest.fixture
def valid_dataframe() -> pd.DataFrame:
    """
    Crea un DataFrame minimo con todas las columnas esperadas.
    """

    columns = Transformer._output_columns()
    row = {
        column: None
        for column in columns
    }

    row.update({
        "job_run_id": "job-test-001",
        "job_run": pd.Timestamp("2026-11-28T12:00:00Z"),
        "snapshot_date": pd.Timestamp("2026-11-28").date(),
        "load_timestamp": pd.Timestamp("2026-11-28T12:01:00Z"),
        "site_id": "MLA",
        "item_id": "MLA100",
        "matched_product_ids": ["SGS24"],
        "matched_product_lines": ["Samsung Galaxy S24"],
        "matched_product_variants": ["Samsung Galaxy S24"],
        "matched_search_queries": ["Samsung Galaxy S24"],
        "item_sub_status": [],
        "item_tags": ["catalog_listing_eligible"],
        "shipping_tags": ["mandatory_free_shipping"],
    })

    return pd.DataFrame(
        [row],
        columns=columns,
    )


def test_loader_builds_full_table_id(loader: Loader) -> None:
    """
    Verifica el identificador completo de la tabla.
    """

    assert loader.full_table_id == (
        "test-project.test_dataset.publicaciones"
    )


def test_loader_schema_matches_transformer_columns(loader: Loader) -> None:
    """
    Verifica la consistencia entre transformacion y carga.
    """

    assert loader.expected_columns == Transformer._output_columns()
    assert len(loader.schema) == len(loader.expected_columns)


def test_loader_uses_append_and_explicit_schema(
    loader: Loader,
    mock_client: MagicMock,
    valid_dataframe: pd.DataFrame,
) -> None:
    """
    Verifica la configuracion del trabajo de carga.
    """

    job = MagicMock()
    job.output_rows = 1
    mock_client.load_table_from_dataframe.return_value = job

    loaded_rows = loader.load(valid_dataframe)

    assert loaded_rows == 1
    job.result.assert_called_once()

    args, kwargs = mock_client.load_table_from_dataframe.call_args

    assert args[1] == "test-project.test_dataset.publicaciones"
    assert list(args[0].columns) == loader.expected_columns

    job_config = kwargs["job_config"]
    assert isinstance(job_config, bigquery.LoadJobConfig)
    assert job_config.write_disposition == (
        bigquery.WriteDisposition.WRITE_APPEND
    )
    assert [field.name for field in job_config.schema] == (
        loader.expected_columns
    )


def test_empty_dataframe_does_not_call_bigquery(
    loader: Loader,
    mock_client: MagicMock,
) -> None:
    """
    Verifica que una carga vacia sea omitida.
    """

    dataframe = pd.DataFrame(
        columns=loader.expected_columns
    )

    loaded_rows = loader.load(dataframe)

    assert loaded_rows == 0
    mock_client.load_table_from_dataframe.assert_not_called()


def test_missing_column_raises_error(
    loader: Loader,
    valid_dataframe: pd.DataFrame,
) -> None:
    """
    Verifica el rechazo de columnas faltantes.
    """

    dataframe = valid_dataframe.drop(
        columns=["item_id"]
    )

    with pytest.raises(
        DataLoadError,
        match="faltantes=item_id",
    ):
        loader.load(dataframe)


def test_extra_column_raises_error(
    loader: Loader,
    valid_dataframe: pd.DataFrame,
) -> None:
    """
    Verifica el rechazo de columnas adicionales.
    """

    dataframe = valid_dataframe.copy()
    dataframe["unexpected_column"] = "value"

    with pytest.raises(
        DataLoadError,
        match="adicionales=unexpected_column",
    ):
        loader.load(dataframe)


def test_loader_reorders_dataframe_columns(
    loader: Loader,
    mock_client: MagicMock,
    valid_dataframe: pd.DataFrame,
) -> None:
    """
    Verifica que el orden recibido no altere el schema.
    """

    reversed_dataframe = valid_dataframe[
        list(reversed(valid_dataframe.columns))
    ]

    job = MagicMock()
    job.output_rows = 1
    mock_client.load_table_from_dataframe.return_value = job

    loader.load(reversed_dataframe)

    loaded_dataframe = (
        mock_client.load_table_from_dataframe.call_args.args[0]
    )

    assert list(loaded_dataframe.columns) == loader.expected_columns


def test_repeated_values_are_normalized(
    loader: Loader,
    mock_client: MagicMock,
    valid_dataframe: pd.DataFrame,
) -> None:
    """
    Verifica la normalizacion de columnas repetidas.
    """

    valid_dataframe.at[0, "matched_product_ids"] = None
    valid_dataframe.at[0, "shipping_tags"] = "single_tag"

    job = MagicMock()
    job.output_rows = 1
    mock_client.load_table_from_dataframe.return_value = job

    loader.load(valid_dataframe)

    loaded_dataframe = (
        mock_client.load_table_from_dataframe.call_args.args[0]
    )

    assert loaded_dataframe.at[0, "matched_product_ids"] == []
    assert loaded_dataframe.at[0, "shipping_tags"] == ["single_tag"]


def test_bigquery_error_is_converted_to_load_error(
    loader: Loader,
    mock_client: MagicMock,
    valid_dataframe: pd.DataFrame,
) -> None:
    """
    Verifica la conversion de errores de BigQuery.
    """

    mock_client.load_table_from_dataframe.side_effect = BadRequest(
        "Solicitud invalida"
    )

    with pytest.raises(
        DataLoadError,
        match="BigQuery rechazo",
    ):
        loader.load(valid_dataframe)


@pytest.mark.parametrize(
    "field_name, field_value",
    [
        ("project_id", ""),
        ("dataset_id", "   "),
        ("table_id", None),
    ],
)
def test_empty_bigquery_identifier_raises_error(
    mock_client: MagicMock,
    field_name: str,
    field_value,
) -> None:
    """
    Verifica identificadores obligatorios de BigQuery.
    """

    parameters = {
        "project_id": "test-project",
        "dataset_id": "test_dataset",
        "table_id": "publicaciones",
    }
    parameters[field_name] = field_value

    with pytest.raises(
        DataLoadError,
        match=field_name,
    ):
        Loader(
            **parameters,
            load_strategy="append",
            client=mock_client,
        )


def test_unsupported_load_strategy_raises_error(
    mock_client: MagicMock,
) -> None:
    """
    Verifica que solo se utilice la estrategia append.
    """

    with pytest.raises(
        DataLoadError,
        match="no esta habilitada",
    ):
        Loader(
            project_id="test-project",
            dataset_id="test_dataset",
            table_id="publicaciones",
            load_strategy="replace",
            client=mock_client,
        )
