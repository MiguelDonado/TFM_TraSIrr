"""
Checks that the R-gap formula is correct, with a small example calculated by hand.

Usage: python tests/unit/test_rgap.py

Example: 1 OD pair, 2 routes (A, B), 2 time intervals (1, 2), 3 drivers

    driver | interval | route | travel time | shortest path
       1   |    1     |   A   |     30      |      10
       2   |    1     |   B   |     10      |      10
       3   |    2     |   A   |     30      |      20

    R-gap = (total time - total shortest time) / total shortest time
    Interval 1: (40 - 20) / 20 = 100 %
    Interval 2: (30 - 20) / 20 = 50 %
    Total:      (70 - 40) / 40 = 75 %
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
# Importing rgap.py also runs config.py, which needs a yaml in the command line.
# So act as if we had passed one. Any yaml works, because the R-gap formula doesn't use it
sys.argv = ["test_rgap.py", str(ROOT / "tests/simulation/small.yaml")]

from DUE_convergence.rgap import _compute_redefined_rgap, _compute_rgap

# One row per interval and route
# flow: drivers on that route, demand: drivers of the OD pair in that interval
df = pd.DataFrame(
    [
        # interval, path, flow, cost, min_cost, demand
        (1, "A", 1, 30, 10, 2),
        (1, "B", 1, 10, 10, 2),
        (2, "A", 1, 30, 20, 1),
    ],
    columns=["time_interval", "path", "flow", "cost", "min_cost", "demand"],
).assign(episode=1, origin="O", destination="D")

# The functions save the result in a file, so use a temporary folder
with TemporaryDirectory() as folder:
    file = Path(folder) / "rgap.parquet"

    _compute_rgap(df, file)
    total = pd.read_parquet(file)["rgap"].tolist()

    _compute_redefined_rgap(df, file)
    by_interval = pd.read_parquet(file)["refined_rgap"].tolist()

print(f"Total R-gap %:       {total} (expected [75.0])")
print(f"R-gap % by interval: {by_interval} (expected [100.0, 50.0])")
if total != [75.0] or by_interval != [100.0, 50.0]:
    sys.exit("FAIL: the R-gap formula is wrong")
print("OK")
