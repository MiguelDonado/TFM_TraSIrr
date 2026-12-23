"""
save_environment_files: write the static description of a run under
data/environment/ and data/od_matrix/, once before training.

Read later by DUE convergence (aggregation.py, rgap.py, tdsp.py) and by the
R analysis. Routes come from simulation.routes.compute_routes.

Files:
    OD_ROUTES            od_routes.parquet: origin | dest | route_id | step | edge
    AGENTS_OD            agents_od.parquet: post-warm-up agents only (what DUE
                         convergence joins and reads)
    AGENTS_OD_ALL        agents_od_all.parquet: every agent, warm-up included
                         (debug only, read by nothing)
    OD_MATRIX_INTERVALS  post-warm-up trips per (interval, origin, destination),
                         interval = departure_time // config.time_interval; the
                         interval width is in the file name
    OD_MATRIX_TOTAL      post-warm-up trips per (origin, destination)
"""

from collections import Counter

import pandas as pd

from config.config import config
from config.paths import (
    AGENTS_OD,
    AGENTS_OD_ALL,
    OD_MATRIX_DIR,
    OD_MATRIX_INTERVALS,
    OD_MATRIX_TOTAL,
    OD_ROUTES,
)
from utils.od_routes import od_routes_to_rows


def save_environment_files(agents, od_routes):
    """
    Input:  agents, list of dicts {id, origin, destination, departure_time,
            post_warm_up} from generate_agents; od_routes, dict
            (origin, dest) -> list of routes (RouteSet.by_od)
    Output: None. Writes the files listed in the module docstring.
    """
    pd.DataFrame(od_routes_to_rows(od_routes)).to_parquet(OD_ROUTES, engine="pyarrow")

    post_warm_up_agents = [a for a in agents if a["post_warm_up"]]
    pd.DataFrame(agents).to_parquet(AGENTS_OD_ALL, engine="pyarrow")
    pd.DataFrame(post_warm_up_agents).to_parquet(AGENTS_OD, engine="pyarrow")

    _write_od_matrix(post_warm_up_agents)


def _write_od_matrix(agents):
    """
    Input:  agents, post-warm-up agents (list of dicts)
    Output: None. Writes OD_MATRIX_INTERVALS (per time interval) and
            OD_MATRIX_TOTAL (whole run).
    """
    # Clear stale files from previous runs (filename encodes config.time_interval,
    # so runs with a different config.time_interval leave old files behind)
    for f in OD_MATRIX_DIR.glob("*"):
        f.unlink()

    df = pd.DataFrame(
        [(a["origin"], a["destination"], a["departure_time"]) for a in agents],
        columns=["origin", "destination", "departure_time"],
    )
    df["interval"] = (df["departure_time"] // config.time_interval).astype(int)

    # interval | origin | destination | count
    grouped = (
        df.groupby(["interval", "origin", "destination"])
        .size()
        .reset_index(name="count")
    )
    interval_path = OD_MATRIX_INTERVALS.with_name(
        f"{OD_MATRIX_INTERVALS.stem}_{config.time_interval}s{OD_MATRIX_INTERVALS.suffix}"
    )
    grouped.to_csv(interval_path, index=False)

    counts = Counter((a["origin"], a["destination"]) for a in agents)
    total_df = pd.DataFrame(
        [(o, d, c) for (o, d), c in counts.items()],
        columns=["origin", "destination", "count"],
    )
    total_df.to_csv(OD_MATRIX_TOTAL, index=False)
