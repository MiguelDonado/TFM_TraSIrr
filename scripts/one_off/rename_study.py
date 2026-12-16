"""
Rename a study in MLflow: change the study tag of all its runs.

Used to replace the RQ numbers with concept names (e.g. RQ1 -> rational).
Only the study tag changes. Runs of any status (active, archived, no tag)
are renamed. The old research_question tag, if any, is left in place.

Remember to also rename r/<study>/, experiments/<study>/ and the source key
of every r/<analysis>/data.yaml that reads the study.

Usage:
  python scripts/one_off/rename_study.py <old> <new>           dry run (lists the runs)
  python scripts/one_off/rename_study.py <old> <new> --apply   actually rename
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

import mlflow
from mlflow import MlflowClient

from mlflow_tracking.utils import set_tracking_uri


def _find_runs(study):
    return mlflow.search_runs(
        experiment_names=["Thesis"], filter_string=f"tags.study = '{study}'"
    )


def rename_study():
    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    if len(args) != 2:
        sys.exit("Usage: python scripts/one_off/rename_study.py <old> <new> [--apply]")
    old, new = args
    for study in (old, new):
        if not re.match(r"^[A-Za-z0-9_]+$", study):
            sys.exit(f"Invalid study name '{study}'. Use letters, digits and underscores only.")
    apply = "--apply" in sys.argv

    set_tracking_uri()

    # 1. Stop if the new name is taken: the runs of both studies would get mixed
    if not _find_runs(new).empty:
        sys.exit(f"There are already runs with study = {new}. Nothing changed.")

    # 2. Show the runs that would be renamed
    runs = _find_runs(old)
    if runs.empty:
        print(f"No runs found with study = {old}.")
        return
    print(f"{len(runs)} run(s) to rename from {old} to {new}:")
    for _, run in runs.iterrows():
        print(f"  {run['run_id']}  status={run.get('tags.status')}")

    if not apply:
        print("\nDry run — no changes made. Re-run with --apply to rename them.")
        return

    # 3. Change the tag
    client = MlflowClient()
    for run_id in runs["run_id"]:
        client.set_tag(run_id, "study", new)
    print(f"\nRenamed {len(runs)} run(s).")


if __name__ == "__main__":
    rename_study()
