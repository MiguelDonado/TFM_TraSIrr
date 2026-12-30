"""
Prepare the data used by an analysis's R scripts.

Usage:
  python scripts/run_analysis.py <analysis>   e.g. memory_level

  With a memory limit (if the pull goes over 6G, Linux kills only this
  script, instead of the whole computer freezing):
  systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=0 python scripts/run_analysis.py <analysis>
    MemoryMax=6G      max RAM the script can use
    MemorySwapMax=0   don't spill into swap (otherwise the computer slows
                      down to a crawl instead of the script being killed)

  Docker: systemd-run only works when running the script locally, not
  inside the container (`docker compose exec app ...`), where it isn't
  available. To limit memory there, set a memory limit on the app service
  in docker-compose.yml instead (e.g. mem_limit: 6g).

<analysis> is the name of a folder under r/ (e.g. learning_rate, or any side analysis)
that contains a data.yaml spec. The spec says which MLflow runs to read,
which params to attach and which artifacts to pull. The combined files are
written to r/<analysis>/data/.

Each artifact is downloaded from every matching run and written to a single
parquet file, one run at a time, so the runs are never all in memory together.
params controls which MLflow params (e.g. seed, n_agents) are added as columns,
so each row in the combined file can be identified by the run (combination) it
came from. run_id is always added automatically.

----- data.yaml -----
  source: learning_rate          # study tag of the runs to read
  params: [seed, learning_rate]  # MLflow params added as columns (run_id is always added)
  artifacts:                     # local name -> artifact path inside each run
    bm_rgap: DUE/BM/R-gap/rgap.parquet
    bm_results:                  # long form, for per-artifact options
      path: agent_state/BM/results.parquet
      last_episode_only: true    # keep only each run's last episode

  For an analysis built on exactly one run (e.g. spatial_comparison_qualitative):
  single_run: true               # artifacts copied as-is; keys are local filenames (with extension)
  param_files:                   # write run params to text files
    network_stem.txt: network

----- Evaluation runs analyzed -----
Only runs tagged status = "active" are analyzed. A simulation run's status
tag goes through three states over its lifetime:

  (no tag)  — just performed by run_batch.py. Not yet analyzed: results
              haven't been checked in the MLflow UI yet, so they shouldn't
              be trusted into a report sight unseen.
  "active"  — manually promoted after reviewing the run's metrics in the
              MLflow UI and confirming they look right. Only active runs
              are pulled into analysis.
  "archived"— manually excluded, either because a newer sweep replaced it
              or because it was reviewed and rejected. Never analyzed.

The (no tag) -> "active" promotion is done by hand in the MLflow UI, on
purpose — it's the checkpoint where a run is actually looked at before
being trusted in a report. For a sweep already known to be final, it can
be skipped with run_batch.py --promote (runs become active when they finish).
The (no tag) -> "archived" is also done by hand in the MLflow UI.
The "active" -> "archived" and "archived" -> "no status" is bulk, via
scripts/manage_runs.py (or run_batch.py --archive-previous), since doing
that one run at a time in the UI is tedious for a full grid.

Runs logged with config_name = "development" (e.g. from a design_dev.yaml
sweep) are also excluded, so dev-scale runs never mix into the report.
"""

import re
import shutil
import sys
import tempfile
from pathlib import Path

import mlflow
import yaml
from mlflow import MlflowClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config.paths import BASE_DIR
from mlflow_tracking.load_mlflow_results import write_artifact_across_runs
from mlflow_tracking.utils import set_tracking_uri

EXPERIMENT_NAMES = ["Thesis"]
NAME_PATTERN = r"^[A-Za-z0-9_]+$"
SPEC_KEYS = {"source", "params", "artifacts", "single_run", "param_files"}


def run_analysis():
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/run_analysis.py <analysis>")
    analysis = sys.argv[1]

    spec = _load_spec(analysis)
    data_dir = BASE_DIR / "r" / analysis / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    if spec.get("single_run", False):
        _pull_single_run(spec, data_dir)
    else:
        _pull_multi_run(spec, data_dir)


def _load_spec(analysis: str) -> dict:
    """Read and validate r/<analysis>/data.yaml."""
    if not re.match(NAME_PATTERN, analysis):
        sys.exit(f"Invalid analysis name '{analysis}'. Use letters, digits and underscores only.")

    spec_path = BASE_DIR / "r" / analysis / "data.yaml"
    if not spec_path.exists():
        sys.exit(f"No data spec found at {spec_path}")

    with open(spec_path) as f:
        spec = yaml.safe_load(f)

    unknown = set(spec) - SPEC_KEYS
    if unknown:
        sys.exit(f"{spec_path}: unknown keys {sorted(unknown)}")
    missing = {"source", "artifacts"} - set(spec)
    if missing:
        sys.exit(f"{spec_path}: missing required keys {sorted(missing)}")
    if not re.match(NAME_PATTERN, spec["source"]):
        sys.exit(f"{spec_path}: invalid source '{spec['source']}'")
    return spec


def _build_filter(source: str) -> str:
    """Active production simulation runs tagged with the given study."""
    return (
        f"tags.study = '{source}' and tags.run_type = 'simulation' "
        "and tags.status = 'active' and params.config_name = 'production'"
    )


def _pull_multi_run(spec: dict, data_dir: Path) -> None:
    """Write each artifact of all the matching runs to a single parquet, run by run."""
    filter_string = _build_filter(spec["source"])
    for name, artifact in spec["artifacts"].items():
        if isinstance(artifact, str):
            artifact = {"path": artifact}
        write_artifact_across_runs(
            artifact_path=artifact["path"],
            filter_string=filter_string,
            experiment_names=EXPERIMENT_NAMES,
            params_to_attach=spec.get("params", []),
            output_path=data_dir / f"{name}.parquet",
            last_episode_only=artifact.get("last_episode_only", False),
        )


def _pull_single_run(spec: dict, data_dir: Path) -> None:
    """Copy each artifact of the single matching run as-is (any file type)."""
    filter_string = _build_filter(spec["source"])
    set_tracking_uri()
    runs = mlflow.search_runs(experiment_names=EXPERIMENT_NAMES, filter_string=filter_string)
    if runs.empty:
        raise ValueError(f"No runs found for filter: '{filter_string}'")
    if len(runs) > 1:
        raise ValueError(
            f"Expected exactly one run, found {len(runs)}. "
            "Archive the extra runs (tags.status = 'archived') before re-running."
        )
    run = runs.iloc[0]

    for filename, param in spec.get("param_files", {}).items():
        (data_dir / filename).write_text(run[f"params.{param}"])

    client = MlflowClient()
    with tempfile.TemporaryDirectory() as tmp_dir:
        for filename, artifact_path in spec["artifacts"].items():
            downloaded = client.download_artifacts(
                run_id=run["run_id"], path=artifact_path, dst_path=tmp_dir
            )
            shutil.copy2(downloaded, data_dir / filename)


if __name__ == "__main__":
    run_analysis()
