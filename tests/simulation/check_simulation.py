"""
Runs a small/big simulation (config.yaml) and checks that the results don't change.

Usage: python tests/simulation/check_simulation.py small|small_duarouter|big|no_convergence
If the model changes on purpose, update the EXPECTED values.
"""
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from config.paths import BM_DUE_PATHS

# Expected results of each simulation
EXPECTED = {
    "small": {"episodes": 56, "rgap_pct": -2.78109},
    # Routes of the thesis (duarouter, 8 routes per OD)
    "small_duarouter": {"episodes": 91, "rgap_pct": -1.84031},
    "big": {"episodes": 62, "rgap_pct": 5.72414},
    # In the past I got an error when not converging cuz a file was not created and when logging to MLflow it raised the error of parquet file non existing
    # Check that now it works (parquet file is created and hence the whole pipeline works)
    "no_convergence": {"episodes": 30, "rgap_pct":  1.51095}
}

name = sys.argv[1]
expected = EXPECTED[name]

# 1. Run the simulation (check=True: fail if it crashes)
subprocess.run(
    [sys.executable, "src/main.py", f"tests/simulation/{name}.yaml"], cwd=ROOT, check=True
)

# 2. Get the results of the last episode
# use_threads=False: pyarrow's threads sometimes crash Python when it exits (exit code 134)
last = pd.read_parquet(BM_DUE_PATHS.rgap, use_threads=False).iloc[-1]
episodes = int(last["episode"])
rgap_pct = round(last["rgap"], 5)

# 3. Compare them with the expected ones
print(f"Episodes: {episodes} (expected {expected["episodes"]})")
print(f"R-gap %:  {rgap_pct} (expected {expected["rgap_pct"]})")
if episodes != expected["episodes"] or rgap_pct != expected["rgap_pct"]:
    # It produces an exit code 1. 
    # Github looks at that code, and mark the test as failed
    sys.exit("FAIL: the results changed")
print("OK")
