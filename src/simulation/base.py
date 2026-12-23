"""
Simulator: the interface the day loop uses to turn decisions into trips.

Implementations: SumoSimulator (simulation/sumo_simulator.py) and
BPRSimulator (simulation/bpr_simulator.py: fast synthetic travel times, for
tests and quick checks).
The loop calls, once per day and in this order:

    trips = simulator.simulate_day(day, decisions)
    sim_outputs = simulator.outputs(day)

What each one returns:
    - simulate_day: the info the population uses to learn, one TripResult per
      agent (travel time, waiting time...).
    - outputs: the other additional info of that day. It is not needed to
      learn, only to store it in parquets for later analysis. In the case of
      SUMO, it is the additional info each simulation produces (network state
      per second, density of each edge...). BPRSimulator has no additional
      info, so it returns an empty dictionary {}.

Rules for implementations:
    - simulate_day receives a Decision for every agent and returns a
      TripResult only for the trips that finished.
    - outputs(day) returns the additional info of the day just simulated:
        * SumoSimulator: e.g. {"edgedata": [{"edge": "e1", "density": 12.5}]}
        * BPRSimulator: {}, it only computes travel and waiting times
    - Modules here must not import config or pandas at load time: the
      golden test (CI) runs with numpy only.

Abstract Base Class: implementations inherit from Simulator
(class SumoSimulator(Simulator)). If one forgets a method, Python raises
TypeError when the object is created, not halfway through a run. Rule: this
class holds only abstract methods and their documentation, no shared code,
so the interface stays small.
"""

from abc import ABC, abstractmethod

from domain import Decision, TripResult


class Simulator(ABC):
    @abstractmethod
    def simulate_day(
        self, day: int, decisions: dict[str, Decision]
    ) -> dict[str, TripResult]:
        """
        Input:  day, starting at 1; decisions, {agent_id: Decision}
        Output: {agent_id: TripResult} for the trips that finished
        """

    @abstractmethod
    def outputs(self, day: int) -> dict:
        """
        Input:  day just simulated
        Output: additional info to store for later analysis, not used to
                learn. Dictionary with one entry per parquet (SUMO:
                aggregated, summary, vehroute, trips_info, edgedata), or {}
                if the simulator has none
        """
