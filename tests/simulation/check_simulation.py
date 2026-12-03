"""
Runs a small/big simulation (config.yaml) and checks that the results don't change.

Usage: python tests/simulation/check_simulation.py small|big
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
    "small": {"episodes": 91, "rgap_pct": -1.84031},
    "big": {"episodes": 80, "rgap_pct": 2.70757},
}

name = sys.argv[1]
expected = EXPECTED[name]

# 1. Run the simulation (check=True: fail if it crashes)
subprocess.run(
    [sys.executable, "src/main.py", f"tests/simulation/{name}.yaml"], cwd=ROOT, check=True
)

# 2. Get the results of the last episode
last = pd.read_parquet(BM_DUE_PATHS.rgap).iloc[-1]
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
