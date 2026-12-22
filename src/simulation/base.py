"""
Simulator: the interface the day loop uses to turn decisions into trips.

Implementations: SumoSimulator (simulation/sumo_simulator.py) and
BPRSimulator (simulation/bpr_simulator.py: fast synthetic travel times, for
tests and quick checks).
The loop calls, once per day and in this order:

    trips = simulator.simulate_day(day, decisions)
    rows = simulator.outputs(day)     # extra rows for analysis, may be {}

Rules for implementations:
    - simulate_day receives a Decision for every agent and returns a
      TripResult only for the trips that finished.
    - outputs(day) refers to the day just simulated; a simulator with
      nothing extra to record returns {}.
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
        Output: extra rows for analysis by name (SUMO: aggregated,
                summary, vehroute, trips_info, edgedata), or {} if none
        """
