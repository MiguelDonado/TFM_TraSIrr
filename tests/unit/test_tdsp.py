"""
Checks that time-dependent link cost table is correctly computed, with a small example calculated by hand.
They are the input of the shortest paths, which are then used by the R-gap.

Usage: python tests/unit/test_tdsp.py

Example: 3 edges (A, B, C), 3 time intervals of 30 s (0, 1, 2), 4 drivers

    driver | departs | exits each edge | travel times
       1   |   10    | A: 30,  B: 45   | A: 20, B: 15
       2   |   20    | A: 60,  B: 85   | A: 40, B: 25
       3   |   95    | A: 145, B: 180  | A: 50, B: 35  (after the last interval, so it counts in interval 2)
       4   |    0    | C: 18           | C: 18

    Average travel time, by the interval in which the driver enters the edge:
    edge | interval 0       | interval 1 | interval 2
     A   | (20+40)/2 = 30   |  missing   | 50
     B   | missing          |  15        | (25+35)/2 = 30
     C   | 18               |  missing   | missing

    Missing values (free flow: A = 10, B = 12, C = 8. Density threshold = 40):
    A, interval 1: density 50, congested     -> last known value = 30
    B, interval 0: density 50, but no value before -> free flow  = 12
    C, interval 1: density 5, not congested  -> free flow        = 8
    C, interval 2: no density data (empty)   -> free flow        = 8
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
# Importing rgap.py also runs config.py, which needs a yaml in the command line.
# So act as if we had passed one. Any yaml works, because the R-gap formula doesn't use it
sys.argv = ["test_tdsp.py", str(ROOT / "tests/simulation/small.yaml")]

from DUE_convergence import tdsp

# The example uses intervals of 30 s, whatever the yaml says
tdsp.config.time_interval = 30
EDGES = ["A", "B", "C"]

agents = pd.DataFrame({"id": ["1", "2", "3", "4"], "departure_time": [10, 20, 95, 0]})
vehroute = pd.DataFrame(
    [
        ("1", "A", 30.0), ("1", "B", 45.0),
        ("2", "A", 60.0), ("2", "B", 85.0),
        ("3", "A", 145.0), ("3", "B", 180.0),
        ("4", "C", 18.0),
    ],
    columns=["vehicle_id", "edge", "exit_times"],
).assign(episode=1)
intervals = pd.DataFrame({"interval": [0, 1, 2]})
# Text, because that is how they are read from the SUMO file
density = pd.DataFrame(
    [(0, "B", "50"), (1, "A", "50"), (1, "C", "5"), (2, "A", "50")],
    columns=["interval", "edge", "density"],
).assign(episode=1, entered="0")
free_flow = pd.DataFrame({"edge": EDGES, "free_flow_travel_time": [10.0, 12.0, 8.0]})

# The functions read their inputs from files, so use a temporary folder
with TemporaryDirectory() as folder:
    folder = Path(folder)
    tdsp.TIMES_INTERVAL = folder / "intervals.parquet"
    tdsp.FREE_FLOW_TRAVEL_TIMES = folder / "free_flow.parquet"
    agents.to_parquet(folder / "agents.parquet")
    vehroute.to_parquet(folder / "vehroute.parquet")
    density.to_parquet(folder / "density.parquet")
    intervals.to_parquet(tdsp.TIMES_INTERVAL)
    free_flow.to_parquet(tdsp.FREE_FLOW_TRAVEL_TIMES)

    df_edges = tdsp._compute_edge_travel_times(folder / "vehroute.parquet", folder / "agents.parquet")
    averages = tdsp._build_full_grid(df_edges, EDGES)
    filled = tdsp._fill_missing_travel_times(
        averages, folder / "density.parquet", EDGES, threshold_density=40
    )

# One list per edge, with its travel time in intervals 0, 1 and 2
filled = filled.sort_values("time_interval")
result = {edge: filled.loc[filled["edge"] == edge, "travel_time"].tolist() for edge in EDGES}
# Each edge has a list with its average travel time, one number per time interval (0,1,2)
# "A": [30.0, 30.0, 50.0] means that entering A during interval 0 takes 30 s, during interval 1 takes 30 s, and during interval 2 takes 50 s.
expected = {"A": [30.0, 30.0, 50.0], "B": [12.0, 15.0, 30.0], "C": [18.0, 8.0, 8.0]}

print(f"Travel times: {result}")
print(f"Expected:     {expected}")
if result != expected:
    sys.exit("FAIL: the travel times of the edges are wrong")
print("OK")
