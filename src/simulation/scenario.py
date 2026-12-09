"""
Builds and owns the static environment shared across all training episodes.

Scenario is constructed once before the training loop and exposes two
data structures consumed every episode:
  self.agents    — list of dicts {id, origin, destination, departure_time,
                   post_warm_up}
  self.od_routes — {(origin, dest): [[edge, …], …]} with k route alternatives

Agents and unique_ods are generated externally (via utils.generate_agents)
and passed in.

Construction runs two steps automatically in __init__:
1. Routes       — delegated to simulation.routes.compute_routes (up to k
                  alternative routes per OD via perturbed duarouter runs)
2. Data files   — save agents, OD routes, free-flow link costs, OD matrix,
                  and time interval table to parquet files under data/.
                  Agents are saved twice: AGENTS_OD (post-warm-up only, used
                  by DUE convergence) and AGENTS_OD_ALL (every agent,
                  debug-only, read by nothing).

The SUMO config (.sumocfg, meandata) is written by SumoSimulator
(simulation/sumo_simulator.py) since T1 step 2c.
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
from simulation.routes import compute_routes
from utils.od_routes import od_routes_to_rows


class Scenario:
    def __init__(
        self,
        map,
        agents,
        unique_ods,
        seeds,
        k=None,
        random_factor=None,
    ):
        """
        Parameters:
        map: network file or .osm file
        agents: list of {id, origin, destination, departure_time} from demand calibration
        unique_ods: list of unique (origin, dest) pairs in the OD pool
        """
        self.network = map
        self.agents = agents
        self.unique_ods = unique_ods

        # (origin, dest) → routes. Computed in simulation/routes.py; kept here
        # as a plain dict until Scenario is removed (T1, step 3f)
        self.od_routes = compute_routes(
            unique_ods, seeds, k=k, random_factor=random_factor
        ).by_od
        self._save_scenario_data()

    def _save_scenario_data(self):
        self._save_od_routes()

        self._save_agents()

        post_warm_up_agents = [a for a in self.agents if a["post_warm_up"]]
        self._write_od_matrix(post_warm_up_agents)

    def _process_od_routes(self):
        """
        I want this format
        origin | dest | route_id | step | edge
        A         B      1          1       e1
        A         B      1          2       e5 ...
        """
        return od_routes_to_rows(self.od_routes)

    ########################
    ### HELPER FUNCTIONS ###
    ########################

    def _write_od_matrix(self, agents):

        # Clear stale files from previous runs (filename encodes config.time_interval,
        # so runs with a different config.time_interval leave old files behind)
        for f in OD_MATRIX_DIR.glob("*"):
            f.unlink()

        df = pd.DataFrame(
            [(a["origin"], a["destination"], a["departure_time"]) for a in agents],
            columns=["origin", "destination", "departure_time"],
        )

        df["interval"] = (df["departure_time"] // config.time_interval).astype(int)

        """
        interval	origin	destination	    count
        0	          A	          B	          5
        """
        grouped = (
            df.groupby(["interval", "origin", "destination"])
            .size()  # Counts how many rows on each group
            .reset_index(name="count")  # Resets index and creates column count
        )

        # Save all intervals in one file; the interval width is baked into the filename
        interval_path = OD_MATRIX_INTERVALS.with_name(
            f"{OD_MATRIX_INTERVALS.stem}_{config.time_interval}s{OD_MATRIX_INTERVALS.suffix}"
        )
        grouped.to_csv(interval_path, index=False)

        # Optional: total OD matrix (without intervals)
        counts = Counter((a["origin"], a["destination"]) for a in agents)

        total_df = pd.DataFrame(
            [(o, d, c) for (o, d), c in counts.items()],
            columns=["origin", "destination", "count"],
        )

        total_df.to_csv(OD_MATRIX_TOTAL, index=False)

    def _save_od_routes(self):
        processed_od_routes = self._process_od_routes()
        df = pd.DataFrame(processed_od_routes)
        df.to_parquet(OD_ROUTES, engine="pyarrow")

    def _save_agents(self):
        # Debug-only: every agent, including warm-up ones. Not read by any
        # pipeline code.
        df_all = pd.DataFrame(self.agents)
        df_all.to_parquet(AGENTS_OD_ALL, engine="pyarrow")

        # AGENTS_OD proper: post-warm-up only. This is what DUE convergence
        # (aggregation.py, rgap.py, tdsp.py) actually joins/reads.
        post_warm_up_agents = [a for a in self.agents if a["post_warm_up"]]
        df = pd.DataFrame(post_warm_up_agents)
        df.to_parquet(AGENTS_OD, engine="pyarrow")
