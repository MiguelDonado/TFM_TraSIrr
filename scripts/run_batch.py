"""
Batch runner: runs the grid search for one or more studies back to back,
so a full sweep (e.g. RQ1-RQ4) can be kicked off before going to bed and
checked on in the morning.

A study is a set of simulations defined by experiments/<study, lowercased>/design.yaml.
A research question (RQ1, RQ2, ...) is one kind of study; a side study
(e.g. threshold_density) is another. Names may use letters, digits and
underscores.

The studies to run are given as CLI arguments; the design YAML for each is
assumed to live at experiments/<study, lowercased>/design.yaml (or
design_dev.yaml with --dev). For each study, every combination in its design
YAML's grid is written to a temp config and run through src/main.py.

Each run is tagged in MLflow with the study name. The tag key is still
"research_question" (kept so existing runs and filters keep working), even
when the study is not a research question.

Progress and subprocess output are logged (with timestamps) to both the
console and experiments/logs/<timestamp>.log. If a study fails, it's
recorded and the batch moves on to the next one rather than aborting the
whole night.

Usage:
  python scripts/run_batch.py RQ1 RQ2 threshold_density [--dev] [--promote]
                              [--archive-previous] [--shutdown]

Promoting runs
--------------
Only runs tagged status = "active" are analyzed (see run_analysis.py).

  --promote           each run tags itself status=active when it finishes
                      (crashed runs stay untagged). For sweeps you already
                      know are final, so they skip the manual promotion in
                      the MLflow UI.
  --archive-previous  at the start of each study, before any new run exists,
                      archive its currently active runs. Independent of
                      --promote. Not allowed with --dev.

Dev vs production configs
--------------------------
Each study has up to two design YAMLs under experiments/<study>/:

  design.yaml      — points at experiments/base.yaml (production scale:
                      simulation_time=3600, warm_up_time=300, n_agents=2000).
                      Used by default, for the real, overnight runs.

  design_dev.yaml  — points at experiments/base_dev.yaml, a copy of
                      base.yaml with simulation_time, warm_up_time and
                      n_agents scaled down ~10x. Same grid as design.yaml.
                      Used (pass --dev) to get a fast (minutes, not hours)
                      run during the day, just to build/debug the study's
                      analysis script (plot types, colors, axis ranges)
                      against real-shaped data before waiting on the
                      overnight production run. Not every study
                      has one — those are SKIPPED when --dev is passed.

  Note: dev-scale R-gap magnitude and convergence timing will differ
  somewhat from production (fewer agents, shorter horizon), so treat
  anything tuned against --dev output (axis ranges, thresholds) as
  provisional until re-checked against a production run.

Multi-seed evaluation
---------------------
For each study, every hyperparameter combination is evaluated across
multiple random seeds by including ``seed`` as an axis in the grid. This is
necessary because the simulation has several independent sources of randomness
— demand generation (randomTrips), RL exploration and action selection, and
SUMO's internal stochasticity — so a single seed can produce results that are
unusually good or bad purely by chance.
In particular, the experiments will be evaluated using 5 different seeds.

Results are summarised as mean ± standard deviation over seeds.
"""

import logging
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from itertools import product
from pathlib import Path

import mlflow
import yaml
from mlflow import MlflowClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config.paths import BASE_DIR, EXPERIMENTS_TMP, ensure_dirs
from mlflow_tracking.utils import set_tracking_uri

# 1. Create every directory the batch run needs (e.g. experiments/tmp) up
# front — on a fresh checkout/container these don't exist yet, and
# src/main.py (which would normally create them) only runs as a subprocess
# per combination, i.e. after _write_temp_config already needs EXPERIMENTS_TMP.
ensure_dirs()

# 2. One timestamped log file per batch run
logs_dir = BASE_DIR / "experiments" / "logs"
logs_dir.mkdir(parents=True, exist_ok=True)
log_path = logs_dir / f"{datetime.now():%Y%m%d_%H%M%S}.log"

# 2. Log to console and file simultaneously, timestamped per line
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler(log_path), logging.StreamHandler()],
)
log = logging.getLogger("run_batch")


def _load_design(path):
    # 1. Load YAML containing the grid of parameters
    with open(path) as f:
        design = yaml.safe_load(f)

    # 2. Store the path of the base config file. Resolved against BASE_DIR
    # so a path relative to the repo root works both natively and inside
    # the container (BASE_DIR / already-absolute-path just ignores BASE_DIR,
    # so this stays backward-compatible with any still-absolute entries).
    base_config_path = BASE_DIR / design["base_config"]

    # 3. From the design YAML select the grid of parameters
    grid = design["grid"]

    # 4. Flatten nested grid: [(section, param, [values]), ...]
    param_specs = [
        (section, param, values)
        for section, params in grid.items()
        for param, values in params.items()
    ]
    return base_config_path, param_specs


def _write_temp_config(base_config_path, param_specs, combination, study, promote):

    # 1. Load base config file
    with open(base_config_path) as f:
        config = yaml.safe_load(f)

    # 2. Update config values with the actual grid combination
    for (section, param, _), value in zip(param_specs, combination):
        config[section][param] = value

    # 3. Inject the study name so it is logged to MLflow. The config field
    # (and MLflow tag) is still called research_question, for every study.
    config["mode_and_flags"]["research_question"] = study
    # --promote: the run tags itself status=active once it finishes
    config["mode_and_flags"]["promote"] = promote

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", dir=EXPERIMENTS_TMP, delete=False
    ) as tmp:
        yaml.dump(config, tmp, default_flow_style=False)
        tmp_path = tmp.name
    return tmp_path


def _run_combination(tmp_path):
    # Stream src/main.py's output through the logger (console + file) rather
    # than letting it inherit the terminal directly, so every line lands in
    # the timestamped batch log.
    # -u: print immediately. Otherwise Python holds its prints until the end,
    # and the episode lines don't appear next to the SUMO output of their episode.
    process = subprocess.Popen(
        [sys.executable, "-u", "src/main.py", tmp_path],
        cwd=BASE_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    for line in process.stdout:
        log.info(line.rstrip())
    process.wait()
    return process.returncode


def _archive_active_runs(study):
    """Tag every active simulation run of the study as archived. Returns how many."""
    set_tracking_uri()
    runs = mlflow.search_runs(
        experiment_names=["Thesis"],
        filter_string=(
            f"tags.research_question = '{study}' and tags.run_type = 'simulation' "
            "and tags.status = 'active'"
        ),
    )
    client = MlflowClient()
    for run_id in runs["run_id"]:
        client.set_tag(run_id, "status", "archived")
    return len(runs)


def _run_study(study, design_path, promote):
    # 1. Extract grid combinations
    base_config_path, param_specs = _load_design(design_path)
    combinations = list(product(*[values for _, _, values in param_specs]))
    total = len(combinations)

    # 2. For each combination of parameters, run the simulation. Individual
    # combination failures don't abort the study — move on to
    # the next combination, same as before.
    failed = 0
    for i,combination in enumerate(combinations, start=1):
        combo_str = " | ".join(
            f"{section}.{param}={value}"
            for (section, param, _), value in zip(param_specs, combination)
        )
        log.info("--- [%d/%d] %s ---", i, total, combo_str)

        tmp_path = _write_temp_config(base_config_path, param_specs, combination, study, promote)
        try:
            # Exit code different from 0: the simulation crashed
            if _run_combination(tmp_path) != 0:
                failed += 1
                log.info("CRASHED: combination %d of %d (%s)", i, total, combo_str)
        finally:
            Path(tmp_path).unlink()

    # 3. If some combination crashed, tell main(), so the batch summary says FAILED
    if failed:
        raise RuntimeError(f"{failed} of {total} combinations crashed")


def main():
    # 1. Studies to run tonight are passed as CLI args, e.g.
    # `python scripts/run_batch.py RQ1 RQ2 threshold_density`
    studies = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    if not studies:
        sys.exit(
            "Usage: python scripts/run_batch.py <study> [<study> ...] "
            "[--dev] [--promote] [--archive-previous] [--shutdown]"
        )
    for study in studies:
        if not re.match(r"^[A-Za-z0-9_]+$", study):
            sys.exit(f"Invalid study name '{study}'. Use letters, digits and underscores only (e.g. RQ3, threshold_density).")

    dev = "--dev" in sys.argv
    promote = "--promote" in sys.argv
    archive_previous = "--archive-previous" in sys.argv
    if dev and archive_previous:
        sys.exit("--archive-previous can't be used with --dev: dev runs never become active, "
                 "so it would archive the final runs without replacing them.")

    # 2. Track outcome of each study to print a summary at the end
    results = []

    for study in studies:
        design_name = "design_dev.yaml" if dev else "design.yaml"
        design_path = BASE_DIR / "experiments" / study.lower() / design_name
        log.info("=== %s ===", study)

        # 3. Skip studies whose design YAML hasn't been written yet
        if not design_path.exists():
            log.info("SKIPPED: %s not found", design_path)
            results.append((study, "SKIPPED"))
            continue

        try:
            # Archive the previous final runs before any new run exists, so the
            # new ones can't be archived by mistake. Inside the try: if MLflow
            # fails here, the study is marked FAILED and not run.
            if archive_previous:
                n = _archive_active_runs(study)
                log.info("Archived %d previously active run(s) of %s", n, study)
            _run_study(study, design_path, promote)
            status = "OK"
        except Exception as e:
            log.exception("FAILED: %s", study)
            status = f"FAILED ({e})"

        # 4. Record outcome and move on to the next study,
        # even on failure, so one bad run doesn't block the rest of the batch
        log.info("%s: %s", study, status)
        results.append((study, status))

    # 5. Final summary of the whole batch
    log.info("=== Batch summary ===")
    for study, status in results:
        log.info("%s: %s", study, status)

    # 6. Shutdown computer
    if "--shutdown" in sys.argv:
        log.info("Batch complete. Shutting down computer in 1 minute...")
        subprocess.run(["shutdown", "-h", "+1"])


if __name__ == "__main__":
    main()