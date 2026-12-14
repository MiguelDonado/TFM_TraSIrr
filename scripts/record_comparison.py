"""
Record a side-by-side comparison video: same experiment, one parameter changed.

For each value of the parameter, one after another:
  1. Train: run src/main.py on experiments/base.yaml with the parameter set to
     that value (and duaIterate limited to 1 iteration, it is not needed here).
  2. Replay: open the last episode of that run in sumo-gui with
     scripts/replay_final_episode.py, highlighting one OD pair, so you can record it.
     The snapshots are prefixed with the parameter and value
     (e.g. learning_rate_0.3_snapshot_900s.png).
Then the next value is trained, so each replay always uses the files of the run just done.

The runs are logged to MLflow with research_question = "video", so they are
never mixed with the study runs used in the R analysis.

Usage (locally, sumo-gui is needed):
  python scripts/record_comparison.py --param learning.learning_rate --values 0.3 0.9 \
      --origin <origin edge> --destination <destination edge> --seed <seed>

--param is <section>.<name>, as in experiments/base.yaml.
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config.paths import BASE_DIR, EXPERIMENTS_TMP, ensure_dirs

BASE_CONFIG = BASE_DIR / "experiments" / "base.yaml"
REPLAY_SCRIPT = BASE_DIR / "scripts" / "replay_final_episode.py"


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--param", required=True, help="Parameter to vary, as <section>.<name> (e.g. learning.learning_rate)")
    parser.add_argument("--values", required=True, nargs="+", help="Values of the parameter (e.g. 0.3 0.9)")
    parser.add_argument("--origin", required=True, help="Origin edge of the OD pair to highlight")
    parser.add_argument("--destination", required=True, help="Destination edge of the OD pair to highlight")
    parser.add_argument("--seed", type=int, required=True, help="Seed for every run")
    return parser.parse_args()


def write_config(section, name, value, seed):
    """Copy of base.yaml with the parameter set to value; returns the temp file path."""
    with open(BASE_CONFIG) as f:
        config = yaml.safe_load(f)

    if name not in config.get(section, {}):
        sys.exit(f"{section}.{name} not found in {BASE_CONFIG}")

    config[section][name] = value
    config["randomness"]["seed"] = seed
    config["due_convergence"]["duaIterate_max_iterations"] = 1
    config["mode_and_flags"]["research_question"] = "video"

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", dir=EXPERIMENTS_TMP, delete=False) as tmp:
        yaml.dump(config, tmp, default_flow_style=False)
    return Path(tmp.name)


def main():
    args = parse_args()
    ensure_dirs()
    section, name = args.param.split(".")

    for raw_value in args.values:
        # converts each value you type on the command line from text into a proper number
        value = yaml.safe_load(raw_value)
        print(f"\n=== {name} = {value}: training ===")

        # 1. Train
        config_path = write_config(section, name, value, args.seed)
        try:
            result = subprocess.run([sys.executable, "src/main.py", config_path], cwd=BASE_DIR)
        finally:
            config_path.unlink()
        if result.returncode != 0:
            sys.exit(f"Training with {name} = {value} crashed, stopping.")

        # 2. Replay the last episode of this run, for recording
        print(f"\n=== {name} = {value}: replay ===")
        subprocess.run(
            [
                sys.executable, REPLAY_SCRIPT,
                "--origin", args.origin,
                "--destination", args.destination,
                "--snapshot-prefix", f"{name}_{value}_",
            ],
            cwd=BASE_DIR,
        )


if __name__ == "__main__":
    main()
