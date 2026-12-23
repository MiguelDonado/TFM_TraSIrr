"""
BPRSimulator: fast synthetic travel times, without SUMO.

Second implementation of the Simulator interface (simulation/base.py), next
to SumoSimulator. Each OD pair is treated as an isolated set of parallel
routes: the travel time of a route depends only on how many agents of that
OD chose it today (no shared links between ODs, no time of day). Useful for
tests (the golden test runs on it) and for checking a population in seconds
before spending hours of SUMO.

Input (constructor):
    agents:    list of AgentInfo; the order fixes the order of random draws
    routes:    RouteSet; only the number of routes per OD is used
    free_flow: {od: list of free-flow travel times, one per route} (seconds)
    capacity:  {od: capacity}, the load at which a route is "full" (same
               for every route of the OD)
    seed:      seed for numpy's default_rng (int or sequence of ints)
    noise_sigma, waiting_share, bpr_alpha, bpr_beta: see Logic
Output (per day):
    simulate_day(day, decisions) -> {agent_id: TripResult} for every agent
    outputs(day) -> {} (nothing extra to record)

Logic of one day. The more agents choose a route, the longer it takes:
    For each OD pair:
    1. Count how many agents chose each route (load).
    2. Compute the travel time of each route with the BPR function:
           route_tt = free_flow · (1 + bpr_alpha · (load / capacity)^bpr_beta)
    For each agent of the OD pair:
    3. Travel time: the one of its route, with some random noise:
           tt = route_tt · LogNormal(0, noise_sigma)
    4. Waiting time: a random share of its delay:
           wt = max(0, tt − free_flow) · U(waiting_share)

Example: 20 agents and 2 routes, so the capacity is 10 agents per route.
    Route 0: free_flow 300 s, 15 agents -> 528 s
    Route 1: free_flow 345 s,  5 agents -> 348 s
Route 0 is shorter when empty, but it ends up slower because of congestion.

Do not change the order of the random draws (OD by OD, agent by agent, first
the noise and then the waiting time). Otherwise, each agent would get different
random numbers and the golden test would fail.

Every trip finishes (it is only a formula, nobody gets stuck), so no agent is
ever missing.
Does not import config or pandas: the golden test (CI) runs with numpy only.
"""

import numpy as np

from domain import TripResult
from simulation.base import Simulator


class BPRSimulator(Simulator):
    def __init__(
        self,
        agents,
        routes,
        free_flow,
        capacity,
        seed,
        noise_sigma=0.1,
        waiting_share=(0.2, 0.6),
        bpr_alpha=0.15,
        bpr_beta=4,
    ):
        self.free_flow = {od: np.asarray(ff, dtype=float) for od, ff in free_flow.items()}
        self.capacity = capacity
        self.n_routes = {od: len(routes[od]) for od in self.free_flow}
        self.rng = np.random.default_rng(seed)
        self.noise_sigma = noise_sigma
        self.waiting_share = waiting_share
        self.bpr_alpha = bpr_alpha
        self.bpr_beta = bpr_beta

        # Agents grouped by OD, keeping first-appearance order of ODs and
        # agents order inside each OD
        self.members = {}
        for agent in agents:
            self.members.setdefault(agent.od, []).append(agent.id)

    def simulate_day(self, day, decisions):
        """
        Input:  day (unused: every day has the same network); decisions,
                {agent_id: Decision} for every agent
        Output: {agent_id: TripResult} for every agent
        """
        results = {}
        for od, ids in self.members.items():
            free_flow = self.free_flow[od]
            chosen = np.array([decisions[i].route for i in ids])
            load = np.bincount(chosen, minlength=self.n_routes[od])
            route_tt = free_flow * (
                1 + self.bpr_alpha * (load / self.capacity[od]) ** self.bpr_beta
            )

            for agent_id, r in zip(ids, chosen):
                tt = route_tt[r] * self.rng.lognormal(0.0, self.noise_sigma)
                wt = max(0.0, tt - free_flow[r]) * self.rng.uniform(*self.waiting_share)
                departure = float(decisions[agent_id].departure)
                results[agent_id] = TripResult(
                    agent_id=agent_id,
                    departure=departure,
                    arrival=departure + float(tt),
                    travel_time=float(tt),
                    waiting_time=float(wt),
                )
        return results

    def outputs(self, day):
        """Output: {} (BPR has no extra files to record)."""
        return {}
