# CI: how the R-gap is checked

The R-gap is computed in 3 steps. Each one is checked:

| Step | Who computes it | How it is checked |
|---|---|---|
| 1. Driver trips → link cost table | Our code (`tdsp.py`) | `tests/unit/test_tdsp.py`: small example calculated by hand |
| 2. Link cost table → shortest paths | `duarouter` (SUMO) | No example calculated by hand, because `duarouter` does the computation. The small simulation runs it |
| 3. Shortest paths + real travel times → R-gap | Our code (`rgap.py`) | `tests/unit/test_rgap.py`: small example calculated by hand |

The link cost table is time-dependent: it has the average travel time of each link in each time interval, with the missing values already filled.
