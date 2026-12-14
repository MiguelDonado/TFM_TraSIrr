"""
Already applied on 2026-12-14 (267 runs). Kept for reference.

One-time migration: copy each run's research_question tag into a new study
tag. The tag was renamed to study (it also covers side studies, not only
research questions); without this, runs logged before the rename would not
be found by run_analysis.py, manage_runs.py or run_batch.py --archive-previous.

The old research_question tag is left in place. Safe to run twice: runs that
already have a study tag are skipped.

Usage:
  python scripts/one_off/migrate_study_tag.py           dry run (lists what would change)
  python scripts/one_off/migrate_study_tag.py --apply   actually add the study tags
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

import mlflow
from mlflow import MlflowClient

from mlflow_tracking.utils import set_tracking_uri


def migrate():
    apply = "--apply" in sys.argv
    set_tracking_uri()

    # 1. All runs, then keep only those with a research_question tag
    runs = mlflow.search_runs(experiment_names=["Thesis"])
    # The tags.research_question column only exists if some run has that tag
    if "tags.research_question" not in runs.columns:
        print("No runs with a research_question tag: nothing to migrate.")
        return
    runs = runs[runs["tags.research_question"].notna()]

    # 2. Skip runs that already have a study tag (from a previous migration).
    # The tags.study column only exists once at least one run has that tag.
    if "tags.study" in runs.columns:
        runs = runs[runs["tags.study"].isna()]

    # 3. Show what would change, per study
    print(f"{len(runs)} run(s) to tag:")
    # Tells how many runs for each research question, we are going to tag
    print(runs["tags.research_question"].value_counts().to_string())

    if not apply:
        print("\nDry run — no changes made. Re-run with --apply to add the study tags.")
        return

    # 4. Copy the tag
    client = MlflowClient()
    for _, run in runs.iterrows():
        client.set_tag(run["run_id"], "study", run["tags.research_question"])
    print(f"\nTagged {len(runs)} run(s).")


if __name__ == "__main__":
    migrate()
