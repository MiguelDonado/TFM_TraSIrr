"""
Data exchanged between the modules of the day loop.

These are plain values with no behaviour: the logic lives in the modules
that produce or consume them (population, simulator, record). Keeping data
and logic apart means a new population (RNN) or a new simulator (BPR,
TraCI) only has to agree on these shapes, not on each other's internals.

  AgentInfo   — who an agent is: identity, OD pair, traits. Fixed for the
                whole run. Built once from utils.generate_agents.
  RouteSet    — the k alternative routes of every OD pair, computed once
                before the loop.
  Decision    — what an agent does on one day: departure time and route
                index. Produced by the population, consumed by the
                simulator.
  TripResult  — what happened to that agent on that day. Produced by the
                simulator, consumed by the population and the record.

The route travels as an index into RouteSet[od], not as an edge list: it is
what the learner outputs, it is what the actions table stores, and it lets
agents of the same OD pair be compared directly.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentInfo:
    id: str
    origin: str
    destination: str
    departure_time: int
    # Whether the agent departs after the SUMO network warm-up window
    # (simulation time). Warm-up agents only load the network: they are
    # excluded from the stopping rule and from every per-agent output.
    post_warm_up: bool

    @property
    def od(self) -> tuple[str, str]:
        return (self.origin, self.destination)


@dataclass(frozen=True)
class RouteSet:
    # Same dictionary we had before in scen.od_routes, now stored inside this class:
    # {(origin, destination) -> list of routes}, each route a list of edge ids
    by_od: dict

    # Special method that tells Python what the square brackets do on this class:
    # whatever we write inside them is the OD pair to select from the dictionary,
    # to get its routes.
    def __getitem__(self, od):
        return self.by_od[od]


@dataclass(frozen=True)
class Decision:
    departure: int  # departure time, seconds of simulation time
    route: int  # index into RouteSet[agent.od]


@dataclass(frozen=True)
class TripResult:
    agent_id: str
    departure: float
    arrival: float
    travel_time: float
    waiting_time: float
