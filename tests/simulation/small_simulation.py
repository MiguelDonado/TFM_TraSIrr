"""
Runs a small simulation (config.yaml) and checks that the results don't change.

Usage: python tests/simulation/small_simulation.py
If the model changes on purpose, update the EXPECTED values.
"""
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from config.paths import BM_DUE_PATHS

EXPECTED_EPISODES = 91
EXPECTED_RGAP_PCT = -1.84031

# 1. Run the simulation (check=True: fail if it crashes)
subprocess.run(
    [sys.executable, "src/main.py", "tests/simulation/config.yaml"], cwd=ROOT, check=True
)

# 2. Get the results of the last episode
last = pd.read_parquet(BM_DUE_PATHS.rgap).iloc[-1]
episodes = int(last["episode"])
rgap_pct = round(last["rgap"], 5)

# 3. Compare them with the expected ones
print(f"Episodes: {episodes} (expected {EXPECTED_EPISODES})")
print(f"R-gap %:  {rgap_pct} (expected {EXPECTED_RGAP_PCT})")
if episodes != EXPECTED_EPISODES or rgap_pct != EXPECTED_RGAP_PCT:
    # It produces an exit code 1. 
    # Github looks at that code, and mark the test as failed
    sys.exit("FAIL: the results changed")
print("OK")
