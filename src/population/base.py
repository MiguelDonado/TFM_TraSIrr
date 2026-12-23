"""
Population: the interface the day loop uses to talk to whoever decides.

A population holds every agent and its learning model. The loop does not
know whether behind it there is one Bush-Mosteller learner per agent
(BMPopulation), a single network shared by all agents (RNNPopulation, later)
or anything else: it only calls the four methods below, once per day, in
this order:

    decisions = population.decide(day)          # 1. what each agent does
    trips = simulator.simulate_day(day, decisions)
    population.learn(day, trips)                # 2. learn from the result
    rows = population.state(day)                # 3. internal state to record
    if population.converged(): stop             # 4. own stopping rule

Why a population and not one object per agent (the old Learner contract):
an RNN shares one network across agents, which does not fit "one object per
agent". A population covers both cases.

Rules for implementations:
    - decide must return a Decision for every agent (the simulator raises
      KeyError otherwise). Departure is part of the decision: today the
      population sets each agent's fixed departure_time; with departure
      choice (T2) it sets the one the agent chooses.
    - learn receives only the trips that finished (see SumoSimulator). If an
      agent does not reach its destination, it is missing from trips, and each
      algorithm must handle it. BMPopulation already raises an error (KeyError).
      Missing agents are not frequent: SUMO runs until every vehicle arrives.
      Teleports do not produce missing agents: SUMO puts the vehicle back
      further along its route, so it still finishes its trip.
    - Modules here must not import config or pandas at load time: the
      golden test (CI) runs with numpy only.

Abstract Base Class: implementations inherit from Population
(class BMPopulation(Population)). If one forgets a method, Python raises
TypeError when the object is created, not halfway through a run. Rule: this
class holds only abstract methods and their documentation, no shared code,
so the interface stays small.
"""

from abc import ABC, abstractmethod

from domain import Decision, TripResult


class Population(ABC):
    @abstractmethod
    def decide(self, day: int) -> dict[str, Decision]:
        """
        Input:  day, starting at 1
        Output: {agent_id: Decision(departure, route)} for every agent
        """

    @abstractmethod
    def learn(self, day: int, trips: dict[str, TripResult]) -> None:
        """
        Input:  day; trips, {agent_id: TripResult} for the trips that
                finished that day (output of Simulator.simulate_day)
        Output: None. Updates the learning model.
        """

    @abstractmethod
    def converged(self) -> bool:
        """
        Output: True when the population's own stopping rule says to stop
                (BM: mean L1 change of p below tolerance for k days).
                Called after learn, so it can use that day's update.
        """

    @abstractmethod
    def state(self, day: int) -> list[dict]:
        """
        Input:  day
        Output: rows of internal state to record for that day, only for
                post-warm-up agents (warm-up agents are background traffic
                and are not analysed). BM: ET, PT, stimulus, p per agent.
                Empty list if the model has nothing to record.
        """
