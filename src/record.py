"""
Record: what is kept from each simulated day, and where it is saved.

Replaces experiment.prepare_data / accumulate_results / save_processed_data.
It does not parse SUMO files or know the learning model: it receives
already-built rows and only filters, accumulates and saves them.

Input (constructor):
    agents:     list of AgentInfo; their post_warm_up flag decides which
                agents are kept in the per-agent streams
    state_path: parquet for the population's internal state (BM:
                BM_STATE_PATHS.results); None if the population records none
Per day:
    add_day(day, decisions, trips, state, sim_outputs)
At the end:
    save()  -> one parquet per stream under data/ (paths in config.paths)

Streams (one list of rows each, one parquet each):
    aggregated  network-level statistics per day (not filtered)
    edgedata    per edge and time interval        (not filtered)
    vehroute    per vehicle and edge               (post-warm-up only)
    trips_info  per vehicle trip                   (post-warm-up only)
    fcd         sampled vehicle positions          (post-warm-up only)
    actions     route chosen by each agent         (post-warm-up only)
    rewards     travel time of each agent          (post-warm-up only)
    state       population internal state          (as given: the
                population already returns post-warm-up rows only)

Why filter: warm-up agents only load the network and are not part of the
demand studied, so nothing downstream (DUE convergence, plots) has to
filter them again. aggregated and edgedata have no agent dimension and must
include all traffic to stay physically correct.
"""

import pandas as pd

from config.paths import (
    ACTIONS,
    EDGEDATA_PARQUET,
    FCD_PARQUET,
    REWARDS,
    STATISTICS_PARQUET,
    TRIPS_INFO_PARQUET,
    VEHROUTE_PARQUET,
)

STREAM_PATHS = {
    "aggregated": STATISTICS_PARQUET,
    "vehroute": VEHROUTE_PARQUET,
    "trips_info": TRIPS_INFO_PARQUET,
    "fcd": FCD_PARQUET,
    "edgedata": EDGEDATA_PARQUET,
    "actions": ACTIONS,
    "rewards": REWARDS,
}


class Record:
    def __init__(self, agents, state_path=None):
        self.post_warm_up_ids = {a.id for a in agents if a.post_warm_up}
        self.state_path = state_path
        self.streams = {name: [] for name in STREAM_PATHS}
        self.streams["state"] = []

    def add_day(self, day, decisions, trips, state, sim_outputs):
        """
        Input:
            day
            decisions:   {agent_id: Decision} from Population.decide
            trips:       {agent_id: TripResult} from Simulator.simulate_day
            state:       rows from Population.state
            sim_outputs: dict from Simulator.outputs (SUMO only; {} if the
                         simulator has no extra outputs)
        Output: None. Appends the day's rows to every stream.
        """
        if "aggregated" in sim_outputs:
            self.streams["aggregated"].append(sim_outputs["aggregated"])
        if "edgedata" in sim_outputs:
            self.streams["edgedata"].extend(sim_outputs["edgedata"])
        for name in ("vehroute", "trips_info", "fcd"):
            if name in sim_outputs:
                self.streams[name].extend(self._post_warm_up(sim_outputs[name]))

        self.streams["actions"].extend(
            {"episode": day, "agent_id": agent_id, "action": decision.route}
            for agent_id, decision in decisions.items()
            if agent_id in self.post_warm_up_ids
        )
        self.streams["rewards"].extend(
            {"episode": day, "agent_id": agent_id, "reward": trip.travel_time}
            for agent_id, trip in trips.items()
            if agent_id in self.post_warm_up_ids
        )
        self.streams["state"].extend(state)

    def save(self):
        """
        Output: None. Writes one parquet per stream. fcd is compressed with
                zstd (it is the largest) and its vehicle_id stored as a
                category; state is written only if a state_path was given.
                A stream with no rows (e.g. the SUMO streams when the
                simulator is BPRSimulator) is written as an empty parquet,
                so no file from a previous run is left behind looking current.
        """
        for name, path in STREAM_PATHS.items():
            df = pd.DataFrame(self.streams[name])
            if name == "fcd":
                if "vehicle_id" in df:
                    df["vehicle_id"] = df["vehicle_id"].astype("category")
                df.to_parquet(path, compression="zstd", compression_level=9)
            else:
                df.to_parquet(path, engine="pyarrow")

        if self.state_path is not None:
            pd.DataFrame(self.streams["state"]).to_parquet(
                self.state_path, engine="pyarrow"
            )

    def _post_warm_up(self, rows):
        """Keep only rows whose vehicle_id is a post-warm-up agent."""
        return [row for row in rows if row["vehicle_id"] in self.post_warm_up_ids]
