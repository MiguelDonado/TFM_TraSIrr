"""
BMPopulation: one Bush-Mosteller learner per agent, behind the Population
interface (population/base.py).

It gathers in one place everything that is specific to Bush-Mosteller:
    - creating the BMAgents (one seed per agent, heterogeneous memory draws)
    - choosing and learning in bulk
    - the L1 stopping rule
    - the rows of internal state
    - the debug trace of one agent
BMAgent itself (agents/bush_mosteller.py) holds the per-agent learning rule;
the golden test (tests/golden/bm_golden.py) pins its behaviour.

Input (constructor):
    cfg:    any object with the BM parameters as attributes (the global
            config in production, a SimpleNamespace in tests): seed,
            warm_up, learning_rate, memory_level, epsilon,
            heterogeneous_memory, memory_mean, memory_concentration,
            reliability_sensitivity, waiting_time_sensitivity,
            nonlinear_stimulus, stimulus_tau, tolerance_stopping_rule,
            k_no_change
    agents: list of AgentInfo, in a fixed order (agent i gets seed cfg.seed + i)
    routes: RouteSet (each agent learns over the routes of its OD)
    debug_agent_id: optional id whose full state is kept every day in
            self.debug_trace (for the JSON debug dump)

Departure: agents only choose the route; every Decision carries the agent's
fixed departure_time (until T2).

Does not import config or pandas, so the golden test can run it with numpy
only. Writing to disk (convergence parquet, debug JSON) is left to the
caller: see self.policy_change_history and self.debug_trace.
"""

import numpy as np

from agents.bush_mosteller import BMAgent
from domain import Decision
from population.base import Population


class BMPopulation(Population):
    def __init__(self, cfg, agents, routes, debug_agent_id=None):
        self.cfg = cfg
        self.agents = agents
        self.learners = self._create_learners(cfg, agents, routes)

        # Last decisions, needed by learn to know which route each agent took
        self._decisions = {}

        # Stopping rule state (was marl_convergence_dict)
        self._policies_history = []  # {agent_id: p} of post-warm-up agents, per day
        self._no_change_count = 0
        self._converged = False
        # [{"episode", "mean_policy_change"}], saved by the caller at the end
        self.policy_change_history = []

        # Debug trace of a single agent: [{"episode", **snapshot}], one per day
        self.debug_agent_id = debug_agent_id
        self.debug_trace = []

    ######################
    ### POPULATION API ###
    ######################

    def decide(self, day):
        """
        Input:  day (unused by BM: the policy p does not depend on the day)
        Output: {agent_id: Decision(fixed departure_time, route sampled from p)}
        """
        self._decisions = {
            agent.id: Decision(
                departure=agent.departure_time,
                route=int(self.learners[agent.id].select_action()),
            )
            for agent in self.agents
        }
        return self._decisions

    def learn(self, day, trips):
        """
        Input:  day; trips, {agent_id: TripResult}
        Output: None
        Logic (order matters: changing it changes the results the golden
        test checks):
            1. Store each post-warm-up agent's p BEFORE updating: the policy
               used today. (used by stopping rule)
            2. Update every learner with its travel and waiting time.
               KeyError if an agent's trip is missing (did not finish).
            3. Keep the debug agent's snapshot.
            4. Apply the stopping rule (mean L1 change of p).
        """
        self._policies_history.append(
            {
                agent.id: self.learners[agent.id].p.copy()
                for agent in self.agents
                if agent.post_warm_up
            }
        )

        for agent in self.agents:
            trip = trips[agent.id]
            self.learners[agent.id].update(
                self._decisions[agent.id].route,
                trip.travel_time,
                trip.waiting_time,
                day,                                # We pass the day only to know when the agent's warm-up is over, so it can start learning
            )

        if self.debug_agent_id is not None:
            self.debug_trace.append(
                {"episode": day, **self.learners[self.debug_agent_id].snapshot()}
            )

        self._apply_stopping_rule(day)

    def converged(self):
        """Output: True once the mean L1 change of p stayed below
        cfg.tolerance_stopping_rule for cfg.k_no_change consecutive days."""
        return self._converged

    def state(self, day):
        """
        Input:  day
        Output: internal-state rows (ET, PT, stimulus, p, ... per route) of
                post-warm-up agents, as returned by BMAgent.internal_state
        """
        return [
            row
            for agent in self.agents
            if agent.post_warm_up
            for row in self.learners[agent.id].internal_state(day)
        ]

    ########################
    ### HELPER FUNCTIONS ###
    ########################

    @staticmethod
    def _create_learners(cfg, agents, routes):
        """
        Output: {agent_id: BMAgent}
        Logic:  agent i gets seed cfg.seed + i so action draws are independent
                across agents. With heterogeneous memory, γ is drawn
                from Beta(a, b), a = mean·concentration,
                b = (1 − mean)·concentration, with one rng seeded by cfg.seed
                and drawn in agent order (reproducible).
        """
        rng = np.random.default_rng(cfg.seed)

        learners = {}
        for i, agent in enumerate(agents):
            if cfg.heterogeneous_memory:
                a = cfg.memory_mean * cfg.memory_concentration
                b = cfg.memory_concentration * (1 - cfg.memory_mean)
                gamma = rng.beta(a, b)
            else:
                gamma = cfg.memory_level

            learners[agent.id] = BMAgent(
                agent_id=agent.id,
                routes=routes[agent.od],
                seed=cfg.seed + i,
                warm_up=cfg.warm_up,
                beta=cfg.learning_rate,
                gamma=gamma,
                epsilon=cfg.epsilon,
                departure_time=agent.departure_time,
                post_warm_up=agent.post_warm_up,
                reliability_sensitivity=cfg.reliability_sensitivity,
                waiting_time_sensitivity=cfg.waiting_time_sensitivity,
                nonlinear_stimulus=cfg.nonlinear_stimulus,
                stimulus_tau=cfg.stimulus_tau,
            )
        return learners

    def _apply_stopping_rule(self, day):
        """
        Logic (was stopping_rule._check_bm_marl_convergence):
            - Skip the first cfg.warm_up + 1 days: p is still uniform (the
              agent starts learning on day warm_up + 1, with the uniform p).
            - mean_change: how much p changed since yesterday, on average over
              the post-warm-up agents: mean of ||p_today − p_yesterday||_1.
              p_today is the p used today to choose the route, i.e. before
              learning from today's trip. The same for p_yesterday.
            - Count consecutive days with mean_change below tolerance;
              converged when the count reaches cfg.k_no_change.
        """
        if day <= self.cfg.warm_up + 1:
            return

        current = self._policies_history[-1]
        previous = self._policies_history[-2]
        mean_change = np.mean(
            [np.linalg.norm(current[i] - previous[i], ord=1) for i in current]
        )

        self.policy_change_history.append(
            {"episode": day, "mean_policy_change": mean_change}
        )

        if mean_change < self.cfg.tolerance_stopping_rule:
            self._no_change_count += 1
        else:
            self._no_change_count = 0

        print(f"Mean policy change: {mean_change}")
        print(f"No change count: {self._no_change_count}")

        self._converged = self._no_change_count >= self.cfg.k_no_change
        if self._converged:
            print(f"Converged at episode {day}")
