"""
Utilities for programmatically recovering artifact data from multiple MLflow runs.

Typical workflow
----------------
1. Run batch experiments via scripts/run_batch.py (many simulation runs,
   each with different hyperparameters).
2. Use write_artifact_across_runs() to pull one artifact file from every
   matching run into a single parquet file, one run at a time.
3. That file would be used by R analysis scripts to answer a research question
   across the full parameter space.

MLflow API layers used
----------------------
mlflow (high-level)    — search_runs() returns a DataFrame of run metadata
MlflowClient (low-level) — download_artifacts() retrieves the actual files
                           from the artifact store
"""

import tempfile
from pathlib import Path

import mlflow
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from mlflow import MlflowClient

from mlflow_tracking.utils import set_tracking_uri

"""
Two layers of MLflow:
    - High-level API (mlflow): Returns pandas DataFrames
    - Low-level API (MlflowClient): You get access to the underlying tracking store

"""


def write_artifact_across_runs(
    artifact_path: str,
    filter_string: str,
    experiment_names: list[str],
    params_to_attach: list[str],
    output_path: Path,
    last_episode_only: bool = False,
    episode_col: str = "episode",
) -> None:
    """
    Download one artifact file from every matching MLflow run and write all of
    them to a single parquet file, with the run's relevant params as columns.

    The runs are processed one by one: read a run, write it to the output file,
    and free it before reading the next one.

    Parameters
    -----------
    artifact_path : str
        Path of the artifact *within* the run's artifact store, e.g.
        "DUE/BM/R-gap/refined_rgap.parquet".
        (Mirrors the directory structure logged by _log_mlflow_artifacts.)
    filter_string : str
        MLflow search filter, e.g. "tags.run_type = 'simulation'" or "tags.study = 'memory_level'"
    experiment_names : list[str]
        Experiments to search
    params_to_attach: list[str]
        Which logged params to add as columns to the output file.
        run_id is always added.
    output_path : Path
        Parquet file to write, e.g. r/memory_level/data/bm_rgap.parquet.
        It is only replaced once all the runs have been written.
    last_episode_only : bool
        If True, keep only the rows of each run's artifact whose
        `episode_col` equals that run's max episode.
        Use this for per-episode artifacts (BM_results, actions, rewards,
        rgap, ...) when the analysis doesn't need the other episodes.
    episode_col : str
        Column name identifying the episode, used only when
        `last_episode_only` is True.
    """
    # It is necessary, to tell Mlflow the location of our database
    # where it should search the runs
    set_tracking_uri()

    runs = mlflow.search_runs(
        experiment_names=experiment_names, filter_string=filter_string
    )

    if runs.empty:
        raise ValueError(f"No runs found for filter: '{filter_string}'")

    # Create the MLflow client needed to download artifacts
    client = MlflowClient()

    # Write to a temporary file, and rename it at the end. So if something fails
    # halfway, the output file of the previous execution is still there
    tmp_output_path = output_path.with_name(output_path.name + ".tmp")

    # writer is the object that will keep the parquet file open, so we can write piece by piece
    # Here, we do not open the parquet file yet, cuz we need to know the columns and their types
    writer = None

    try:
        # Iterate over runs
        for _, run in runs.iterrows():
            # Data in PyArrow table format
            table = _read_run_artifact(client, run["run_id"], artifact_path)

            # pc: PyArrow compute. Module with functions that we can use to
            # efficiently compute things with a PyArrow table.
            if last_episode_only:
                last_episode = pc.max(table[episode_col])
                table = table.filter(pc.equal(table[episode_col], last_episode))

            table = _add_column(table, "run_id", run["run_id"])

            # Add columns for each of the params to attach
            for param in params_to_attach:
                table = _add_column(table, param, run.get(f"params.{param}"))

            if writer is None:
                # Open Parquet file in the first run, once we already know the schema
                writer = pq.ParquetWriter(tmp_output_path, table.schema)

            # All the runs go to the same file, so they need the same columns and types
            if not table.schema.equals(writer.schema):
                raise ValueError(
                    f"Run {run['run_id']}: the columns of '{artifact_path}' are "
                    f"different from the ones of the previous runs.\n"
                    f"Expected:\n{writer.schema.to_string(show_schema_metadata=False)}\n"
                    f"Found:\n{table.schema.to_string(show_schema_metadata=False)}"
                )

            # Write data of a particular run into the parquet file 
            writer.write_table(table)

        # The file is not complete until it is closed
        writer.close()
        # Renames the temporary file to its final name
        tmp_output_path.replace(output_path)
    finally:
        # Only does something if there was an error: close and delete the
        # incomplete file
        if writer is not None:
            writer.close()
        tmp_output_path.unlink(missing_ok=True)


def _read_run_artifact(client: MlflowClient, run_id: str, artifact_path: str) -> pa.Table:
    """
    Download the artifact of one run (parquet or json file) and return it as a
    PyArrow table, which is the type that ParquetWriter needs.
    """
    # The downloaded file is deleted when the "with" block ends
    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = client.download_artifacts(
            run_id=run_id,
            path=artifact_path,
            # destination path
            dst_path=tmp_dir,
        )

        # If json: JSON -> Pandas object -> PyArrow Table 
        if local_path.endswith(".json"):
            return pa.Table.from_pandas(pd.read_json(local_path), preserve_index=False)
        # If Parquet: Parquet -> PyArrow Table
        return pq.read_table(local_path)


def _add_column(table: pa.Table, name: str, value: str | None) -> pa.Table:
    """Add a text column with the same value in every row (replaces it if it exists)."""
    if name in table.column_names:
        table = table.drop_columns([name])
    return table.append_column(name, pa.repeat(pa.scalar(value, pa.string()), len(table)))
