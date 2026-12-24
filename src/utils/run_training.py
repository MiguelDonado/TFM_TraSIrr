"""
Entry points for running training and single episodes.

orchestrate_training() builds the pieces, runs the day loop and saves the
results, then optionally checks DUE convergence. run_single_episode_BM()
runs one day without learning, useful for debugging outside training.

Pieces (T1 architecture):
    routes      simulation.routes.compute_routes finds the routes of each OD
                pair. Then utils.environment_files saves the static data of
                the run, i.e. what does not change between days (agents,
                routes, OD matrix)
    simulator   SumoSimulator: SUMO behind simulate_day / outputs. The
                disruption happens inside it.
    population  BMPopulation: Bush-Mosteller learners, their stopping rule
                and their internal state
    record      Record: what is kept each day and saved at the end
    loop        run_days: decide -> simulate -> learn -> record -> stop?

generate_agents() resets config.network to the normal network before
training starts (disruption).
"""

import copy
import json

import pandas as pd

from config.config import config
from config.paths import BM_STATE_PATHS
from domain import AgentInfo
from DUE_convergence.DUE_convergence import check_due_state_convergence
from loop import run_days
from population.bm import BMPopulation
from record import Record
from simulation.routes import compute_routes
from simulation.sumo_simulator import SumoSimulator
from utils.environment_files import save_environment_files

# Debug: dump this agent's full state (history, p, ET, PT, stimulus) after
# every episode to AGENT_DEBUG_TRACE, viewable in VS Code as a folding JSON
# tree like the debugger's Locals/Watch panel. Set to None to disable.
DEBUG_AGENT_ID = 'agent_1010' if config.n_agents == 2000 else 'agent_5'


def orchestrate_training(
    agents, unique_ods, k=None, due=True, duaIterate=False
):
    """
    Input:
        agents:     list of dicts from generate_agents
        unique_ods: list of (origin, destination) pairs
        k:          max routes per OD (default config.n_routes_per_OD)
        due:        if True, computes the R-gap of our algorithm (BM)
        duaIterate: if True, also executes duaIterate and computes its R-gap.
                    Only used if due is True
    Output: None. Writes all parquet files under data/.
    """
    if config.algorithm != "BM":
        raise ValueError(f"Unknown algorithm: {config.algorithm} (only BM)")

    # 0. Manage default arguments
    k = k if k is not None else config.n_routes_per_OD

    # 1. Routes + environment files
    routes = compute_routes(unique_ods, seed=config.seed, k=k)
    save_environment_files(agents, routes.by_od)
    # Convert the agents dictionaries into AgentInfo objects. We need both:
    # generate_agents and save_environment_files still work with dictionaries,
    # but Population, Simulator and Record use AgentInfo
    agent_infos = _to_agent_infos(agents)

    # 2. Pieces
    simulator = SumoSimulator(network=config.network, agents=agent_infos, routes=routes)
    population = BMPopulation(
        cfg=config, agents=agent_infos, routes=routes, debug_agent_id=DEBUG_AGENT_ID
    )
    # state_path: parquet with the internal state of the agents (BM: p, PT, ET...).
    # We pass it as an argument because it depends on the algorithm, so Record does
    # not need to know which one is used. The rest of the files are the same for all
    # the algorithms, so Record already knows their paths
    record = Record(agents=agent_infos, state_path=BM_STATE_PATHS.results)

    # -----------------------------
    # 3. TRAINING LOOP
    # -----------------------------
    run_days(population, simulator, record, max_days=config.max_episodes)

    # -----------------------------
    # 4. SAVE OUTPUT
    # -----------------------------
    record.save()
    _save_bm_outputs(population)

    # -----------------------------
    # 5. CHECK DUE convergence
    # -----------------------------
    if due:
        check_due_state_convergence(
            agents=agents,
            duaIterate=duaIterate,
        )


def run_single_episode_BM(agents, unique_ods, seed=None):
    """
    Input:  agents, unique_ods, seed (default config.seed)
    Output: None. Simulates day 1 with routes drawn from the uniform BM
            policy; nothing is learned or recorded.
    """
    seed = seed if seed is not None else config.seed

    # 1. Routes + environment files
    routes = compute_routes(unique_ods, seed=seed)
    save_environment_files(agents, routes.by_od)
    # Convert the agents dictionaries into AgentInfo objects. We need both:
    # generate_agents and save_environment_files still work with dictionaries,
    # but Population, Simulator and Record use AgentInfo
    agent_infos = _to_agent_infos(agents)

    # 2. Pieces (a copy of config so this seed does not leak into it)
    cfg = copy.copy(config)
    cfg.seed = seed
    simulator = SumoSimulator(network=config.network, agents=agent_infos, routes=routes)
    population = BMPopulation(cfg=cfg, agents=agent_infos, routes=routes)

    # 3. One day
    day = 1
    simulator.simulate_day(day, population.decide(day))


########################
### HELPER FUNCTIONS ###
########################


def _to_agent_infos(agents):
    """
    Input:  agents, list of dicts {id, origin, destination, departure_time,
            post_warm_up} from generate_agents
    Output: list of AgentInfo, same order (the order vehicles are written
            to the routes file and agent i gets seed + i)
    """
    return [AgentInfo(**agent) for agent in agents]


def _save_bm_outputs(population):
    """
    Input:  population, a BMPopulation after training
    Output: None. Writes the BM-specific files BMPopulation keeps in memory
            (it does not write to disk itself, so it stays numpy-only):
              - convergence metric parquet (mean L1 change of p per day)
              - debug trace JSON of DEBUG_AGENT_ID
    """
    pd.DataFrame(population.policy_change_history).to_parquet(
        BM_STATE_PATHS.convergence_metric
    )

    if population.debug_agent_id is not None:
        with open(BM_STATE_PATHS.agent_debug_trace, "w") as f:
            json.dump(population.debug_trace, f, indent=2)
