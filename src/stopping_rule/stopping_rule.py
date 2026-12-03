"""
Stopping rule for the BM multi-agent training loop.

The loop terminates when either condition is met:
  1. max_episodes is reached.
  2. The mean L1 policy change across post-warm-up agents falls below
     tolerance_stopping_rule for k_no_change consecutive episodes.

Policy change metric
--------------------
At each episode, the L1 norm of (current_policy - previous_policy) is
computed per agent, then averaged across post-warm-up agents:

    mean_policy_change = mean( ||p_t - p_{t-1}||_1 )

L1 norm was chosen because it measures the total probability mass
redistributed across routes — a natural unit for a probability vector.
KL-divergence was considered but requires smoothing to handle zero
probabilities on unvisited routes.

Why mean, not max
-----------------
In a multi-agent setting taking the max across agents was too restrictive
and convergence was never declared. The mean tolerates a small number
of still-adapting agents while the majority have stabilised.

Warm-up (episodes)
-------------------
Policy change is not evaluated during the minimum warm-up period of agents. All agents
start with a uniform policy and do not learn yet, so the L1 change is
uninformative until after warm-up + 1 episodes.

Post-warm-up agents (simulation time)
--------------------------------------
Separately, only agents whose departure_time falls after config.warm_up_time
count towards mean_policy_change. Agents departing during that window exist
only to load traffic onto the network before the measurement period and are
not part of the demand being studied, so their (uninformative) policy shifts
would otherwise dilute the convergence signal. Each BMAgent carries a
post_warm_up flag (computed in utils.generate_agents.generate_agents when
the agent list is built, passed through by agents.factory.initialize_agents)
for this purpose; create_policies_dict() filters on it, so policies_history
only ever contains post-warm-up agents.
"""

import numpy as np
import pandas as pd

from config.config import config
from config.paths import BM_STATE_PATHS

##########
# Policy stability (Stopping rule)
##########

def stopping_rule(marl_convergence_dict, episode):
    # Algorithm-specific
    # 1. Bush-Mosteller
    if config.algorithm == "BM":
        should_stop, mean_policy_change = _check_bm_marl_convergence(marl_convergence_dict, episode)
        if mean_policy_change:
            marl_convergence_dict["policy_change_history"].append({"episode": episode, "mean_policy_change": mean_policy_change})
        # Store evolution of convergence criteria when the training ends
        # (it converged, or it reached the last episode)
        if should_stop or episode == config.max_episodes:
            df_policy_change = pd.DataFrame(marl_convergence_dict["policy_change_history"])
            df_policy_change.to_parquet(BM_STATE_PATHS.convergence_metric)
    return should_stop
        

##################
# HELPER FUNCTIONS
##################

def _check_bm_marl_convergence(marl_convergence_dict, episode):

    # Get the mean policy change across post-warm-up agents
    mean_policy_change = _compute_mean_policy_change(marl_convergence_dict["policies_history"], episode)

    # Skip warm-up
    if mean_policy_change is None:
        return False, None

    # Update counter
    if mean_policy_change < config.tolerance_stopping_rule:
        marl_convergence_dict["no_change_count"] += 1
    else:
        marl_convergence_dict["no_change_count"] = 0

    # Log
    print(f"Mean policy change: {mean_policy_change}")
    print(f"No change count: {marl_convergence_dict["no_change_count"]}")

    # Check convergence
    converged = marl_convergence_dict["no_change_count"] >= config.k_no_change

    if converged:
        print(f"Converged at episode {episode}")

    return converged, mean_policy_change


def create_policies_dict(agents):
    """
    Creates a dictionary with the ids of post-warm-up agents as keys
    and their current policies as values.

    Warm-up agents (agent.post_warm_up is False) are excluded here, which is
    what keeps them out of policies_history and therefore out of the
    stopping rule's convergence signal.

    BM-specific: reads each agent's probability vector p directly. The L1
    metric and tolerance_stopping_rule are calibrated for probabilities, so
    another algorithm will need its own convergence signal.
    """
    policies_dict = {agent.id: agent.p for agent in agents.values() if agent.post_warm_up}
    return policies_dict


def _compute_mean_policy_change(policies_history, episode):
    """
    Computes the mean L1 policy change
    between consecutive episodes across post-warm-up agents.

    The L1 norm measures the total probability mass
    shift in the policy vector.
    """

    # Skip warm-up episodes (uniform distrib)
    # +1: Because on the episode we start to learn, we still use uniform distrib
    if episode <= config.warm_up + 1:
        return None

    current_policies = policies_history[-1]
    previous_policies = policies_history[-2]

    policy_changes = [
        np.linalg.norm(current_policies[agent] - previous_policies[agent], ord=1)
        for agent in current_policies
    ]
    return np.mean(policy_changes)
