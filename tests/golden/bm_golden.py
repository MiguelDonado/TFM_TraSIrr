"""
Golden (characterization) reference for Bush-Mosteller through the real loop.

Freezes the CURRENT behavior so later refactors can prove they change
nothing. It does not prove BM is correct, only that its behavior hasn't
changed.

How it works
-------------
Runs the production pieces, with a fast synthetic simulator instead of SUMO:

    run_days(BMPopulation(...), BPRSimulator(...), recorder, N_EPISODES)

so it covers BMAgent (the learning rule), BMPopulation (creating agents,
drawing heterogeneous γ, decide / learn) and run_days (the order of the
calls). Fast (seconds), fully deterministic, numpy only (CI installs only
numpy). The recorder reads what happened through the public interfaces:
routes from the decisions, p from Population.state.

Synthetic simulator (simulation/bpr_simulator.py)
--------------------------------------------------
Agents are split into OD groups (2, 4 and 8 routes). Within a group, each
route has a free-flow time and the travel time grows with its load (BPR):

    tt_r = ff_r · (1 + 0.15 · (load_r / cap)^4) · noise
    wt   = (tt_r - ff_r) · U(0.2, 0.6)        (part of the delay spent stopped)

with ff_r = 300 · (1 + 0.15 · r) and cap = agents in the group / routes.

Scenarios
---------
baseline                γ=1 (perfect memory) without Bounded Rationality extensions
fast_learning           high learning rate, low memory, without Bounded Rationality
                        extensions. To exercise the:
                        the old_chosen >= 0.999 branch of _penalise_chosen
heterogeneous_memory    per-agent γ ~ Beta(1, 1), drawn by BMPopulation
                        (memory_mean 0.5, memory_concentration 2)
reliability_waiting     θ, φ > 0 (risk-averse and waiting-time averse drivers)
nonlinear               nonlinear response

Recorded per scenario: the route chosen by every agent each episode, and
every agent's p after each update (NaN-padded to 8 routes)

Reference history
-----------------
T1 step 3g (2026-12-11): the test moved from its own loop and environment
to run_days + BMPopulation + BPRSimulator. Four scenarios kept their arrays
unchanged (proof that BM behaves the same). heterogeneous_memory was
re-recorded: the old test drew γ itself, from the same rng as the
environment, so it never exercised the production γ draw; now BMPopulation
draws it, exactly as in production. The previous reference is kept in the
TFM vault (bm_golden_antes_3g.npz).

Usage
-----
Two modes.
1) Only when you want to change the reference, e.g. after an intended change to the model
    python tests/golden/bm_golden.py            record the reference (overwrites)
2) Compares the new results against it.
    python tests/golden/bm_golden.py --verify   recompute and compare, up to 1e-8

Reference file
--------------
It is a NumPy .npz file. Basically a zip of named arrays:
               Key                    │           Shape           │                                          Content                                          │
├──────────────────────────────────────────┼───────────────────────────┼───────────────────────────────────────────────────────────────────────────────────────────┤
│ baseline__actions                        │ (100 episodes, 60 agents) │ route each agent chose each episode                                                       │
├──────────────────────────────────────────┼───────────────────────────┼───────────────────────────────────────────────────────────────────────────────────────────┤
│ baseline__p                              │ (100, 60, 8)              │ each agent's probabilities after each update (NaN where an agent has fewer than 8 routes) │
├──────────────────────────────────────────┼───────────────────────────┼───────────────────────────────────────────────────────────────────────────────────────────┤
... same for the other scenarios
... meta                                    metadata
"""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from domain import AgentInfo, RouteSet
from loop import run_days
from population.bm import BMPopulation
from simulation.bpr_simulator import BPRSimulator

GOLDEN_FILE = Path(__file__).with_name("bm_golden.npz")

N_EPISODES = 100
WARM_UP = 10
EPSILON = 1e-8
MASTER_SEED = 2026
MAX_ROUTES = 8

# (n_routes, n_agents) per OD group
OD_GROUPS = [(2,20), (4,20), (8,20)]

SCENARIOS = {
    "baseline": dict(beta=0.3, gamma=1.0, theta=0.0, phi=0.0, nonlinear=False, tau=0.0),
    "fast_learning": dict(beta=0.8, gamma=0.5, theta=0.0, phi=0.0, nonlinear=False, tau=0.0),
    "heterogeneous_memory": dict(beta=0.3, gamma="beta(1,1)", theta=0.0, phi=0.0, nonlinear=False, tau=0.0),
    "reliability_waiting": dict(beta=0.3, gamma=0.8, theta=1.0, phi=0.5, nonlinear=False, tau=0.0),
    "nonlinear": dict(beta=0.3, gamma=0.8, theta=0.5, phi=0.2, nonlinear=True, tau=0.1),
}


def _build_network():
    """
    Output: agents (list of AgentInfo, all post-warm-up), routes (RouteSet),
            free_flow and capacity per OD for BPRSimulator.
            One OD per group; agents numbered agent_0, agent_1, ... in group order.
    """
    agents, routes, free_flow, capacity = [], {}, {}, {}
    i = 0
    for g, (n_routes, n_agents) in enumerate(OD_GROUPS):
        od = (f"origin_{g}", f"destination_{g}")
        routes[od] = list(range(n_routes))
        free_flow[od] = 300.0 * (1 + 0.15 * np.arange(n_routes))
        capacity[od] = n_agents / n_routes
        for _ in range(n_agents):
            agents.append(AgentInfo(f"agent_{i}", od[0], od[1], 0, True))
            i += 1
    return agents, RouteSet(routes), free_flow, capacity


def _cfg(params):
    """BM parameters as BMPopulation expects them (the global config in production)."""
    heterogeneous = params["gamma"] == "beta(1,1)"
    return SimpleNamespace(
        seed=MASTER_SEED,
        warm_up=WARM_UP,
        learning_rate=params["beta"],
        memory_level=None if heterogeneous else params["gamma"],
        epsilon=EPSILON,
        heterogeneous_memory=heterogeneous,
        # Beta(1, 1): a = mean · concentration = 1, b = (1 − mean) · concentration = 1
        memory_mean=0.5,
        memory_concentration=2.0,
        reliability_sensitivity=params["theta"],
        waiting_time_sensitivity=params["phi"],
        nonlinear_stimulus=params["nonlinear"],
        stimulus_tau=params["tau"],
        # Never stop early: always N_EPISODES days
        tolerance_stopping_rule=0.01,
        k_no_change=10**9,
    )


class _Recorder:
    """
    Stands in for Record (which needs pandas). Same add_day signature.
    Keeps, per day, the route of every agent (from the decisions) and its p
    after the update (from Population.state, one row per agent and route).
    """

    def __init__(self, agent_ids):
        self.position = {agent_id: k for k, agent_id in enumerate(agent_ids)}
        self.actions = []
        self.p = []

    def add_day(self, day, decisions, trips, state, sim_outputs):
        self.actions.append([decisions[a].route for a in self.position])
        p = np.full((len(self.position), MAX_ROUTES), np.nan)
        for row in state:
            p[self.position[row["agent_id"]], row["route_id"]] = row["p"]
        self.p.append(p)


def run_scenario(index, params):
    agents, routes, free_flow, capacity = _build_network()

    population = BMPopulation(_cfg(params), agents, routes)
    simulator = BPRSimulator(
        agents, routes, free_flow, capacity, seed=[MASTER_SEED, index]
    )
    recorder = _Recorder([a.id for a in agents])

    run_days(population, simulator, recorder, N_EPISODES)

    actions_log = np.array(recorder.actions, dtype=np.int64)
    p_log = np.array(recorder.p)
    return actions_log, p_log

def run_all():
    results = {}
    for index, (name, params) in enumerate(SCENARIOS.items()):
        actions_log, p_log = run_scenario(index, params)
        results[f"{name}__actions"] = actions_log
        results[f"{name}__p"] = p_log
    return results

def _git_commit():
    out = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    )
    return out.stdout.strip()

def record():
    results = run_all()
    meta = dict(
        commit=_git_commit(),
        n_episodes=N_EPISODES,
        warm_up=WARM_UP,
        master_seed=MASTER_SEED,
        od_groups=OD_GROUPS,
        scenarios=SCENARIOS,
    )
    np.savez_compressed(GOLDEN_FILE, meta=np.array(json.dumps(meta)), **results)
    print(f"Recorded {len(SCENARIOS)} scenarios to {GOLDEN_FILE.resolve()}")

def verify():
    golden = np.load(GOLDEN_FILE)
    results = run_all()
    # Different processors can round the last decimals differently, so allow a tiny difference
    failures = [key for key, value in results.items() if not np.allclose(value, golden[key], rtol=0, atol=1e-8, equal_nan=True)]
    if failures:
        print(f"FAIL: {len(failures)} arrays differ from the golden reference:")
        for key in failures:
            print(f"  {key}")
        sys.exit(1)
    print(f"OK: all {len(results)} arrays match the golden reference (up to 1e-8)")

if __name__ == "__main__":
    verify() if "--verify" in sys.argv else record()
