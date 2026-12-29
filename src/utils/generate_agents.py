"""
Generates the agent list (OD pairs + departure times) from a network.

Four entry points are provided depending on the use case:

demand_from_file() → (agents, unique_ods)
    Reads the agents (OD pair and departure time) from config.agents_file
    instead of generating them. The number of agents is the one in the file,
    and the demand is the same for every seed.

demand_from_count(n_agents) → (agents, unique_ods)
    Generates the agent list for a fixed, pre-determined agent count.
    agents      — list of dicts with keys: id, origin, destination,
                  departure_time, post_warm_up
    unique_ods  — unique (origin, dest) pairs in the OD pool, needed by
                  simulation.routes.compute_routes to compute k alternative routes

generate_agents — runs randomTrips internally on every call to produce a
    fresh OD sample for the requested warmup/post-warmup agent counts.
    Used by demand_from_count and by the sensitivity tools under
    src/tools/sensitivity/ that sweep a single parameter (e.g.
    min_distance_factor) while holding demand fixed.


build_od_space + generate_agents_from_od_space — used by the congestion metric
    sensitivity sweep (plot_congestion_metric.py), where the same OD pool must
    be shared across all demand levels for a given seed. build_od_space runs
    randomTrips once and returns the restricted OD counter; subsequent calls to
    generate_agents_from_od_space sample from that counter without re-invoking
    randomTrips, ensuring that higher demand levels are strict supersets of lower
    ones (nested demand structure).

    Without this, each demand level was generated independently, so the 1700- and
    1800-vehicle scenarios had entirely unrelated route distributions. For example,
    1700 vehicles might send 800 through a bottleneck and 900 elsewhere, while 1800
    vehicles might send only 500 through the same bottleneck and 1300 elsewhere —
    producing a lower congestion metric at higher demand, breaking monotonicity.

    Unlike generate_agents, these agent dicts do NOT carry post_warm_up —
    this path feeds CongestionSimulator only, which never reads that key.

Network reset (disruption)
--------------------------
When config.degradation_start_episode > 0, generate_agents() resets the
live network file (config.network) to config.network_normal before doing
anything else. This is the earliest point config.network is read anywhere
in the pipeline (demand generation runs before route computation),
so it guarantees a clean "normal" starting state regardless of how the
previous run on this config ended (including a crash mid-degradation).

Custom OD pairs (config.custom_od_pairs)
------------------------------------------
When config.custom_od_pairs is non-empty (toy networks / manual OD control),
generate_ods skips randomTrips entirely and samples agents
directly from the hand-picked (origin, destination, count) list — see
generate_ods_custom. count is a weight, not an exact allocation:
sample_ods normalizes the counts across pairs and draws n_agents total
from that distribution, the same way it would from randomTrips-derived
counts — it does not guarantee exactly `count` agents land on that pair.
The exact alternative routes for each pair (also given in
config.custom_od_pairs) are consumed separately, by simulation.routes.compute_routes,
which likewise skips the route search when this config field is set.

"""

import csv
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter

import numpy as np
from lxml import etree

from config.config import config
from utils.network import compute_diagonal_network


def demand_from_count(n_agents):
    """Generate agents directly from a fixed agent count."""

    demand_warmup = int(n_agents * config.warm_up_time / config.end_time)
    demand_post_warmup = n_agents - demand_warmup
    agents, unique_ods = generate_agents(demand_warmup, demand_post_warmup)
    return agents, unique_ods


def demand_from_file():
    """
    Read the agents from config.agents_file, instead of generating them.

    Output: agents and unique_ods, same format as generate_agents
    Logic:
        1. Read the agents (config.agents_file) and the edges (config.od_file).
        2. Sort the agents by departure time, so agent_1 is the first to depart.
        3. Translate the origin and destination of each agent into edges.
        4. Get the unique OD pairs, needed to compute the routes.
    """
    # Disruption: start with the normal network (same as in generate_agents)
    if config.degradation_start_episode > 0:
        shutil.copy(config.network_normal, config.network)

    # 1. Read the files
    with open(config.agents_file, newline="") as f:
        agents_csv = list(csv.DictReader(f))
    with open(config.od_file) as f:
        edges = json.load(f)

    # 2. Sort by departure time (seconds from the start of the simulation)
    agents_csv.sort(key=lambda agent: int(agent["start_time"]))

    # 3. Build the agents
    agents = []
    for i, agent in enumerate(agents_csv):
        departure_time = int(agent["start_time"])
        agents.append(
            {
                "id": f"agent_{i+1}",
                "origin": edges["origins"][int(agent["origin"])],
                "destination": edges["destinations"][int(agent["destination"])],
                "departure_time": departure_time,
                "post_warm_up": departure_time >= config.warm_up_time,
            }
        )

    # 4. Unique OD pairs. dict.fromkeys removes the duplicates and keeps the order
    # (a set would also remove them, but it does not keep the order)
    unique_ods = list(
        dict.fromkeys((agent["origin"], agent["destination"]) for agent in agents)
    )
    return agents, unique_ods


def generate_agents(
    n_agents_warmup, n_agents_post_warmup, min_distance_factor=None
):

    # Reproducibility
    # rng: This object is used to sample ODs for the agents from the restricted OD space
    # and to sample the departure times.
    # Is generated inside generate_agents, to ensure the generating agent process gives
    # the same results when calling it with the same demand and config.seed. 
    # That is the expected behavior, because when computing the congestion metric, 
    # we expect that for the same demand we obtain the same congestion metric.
    # If the rng object were initialized outside the function, then if we are using the 
    # same rng for different demand generations, is gonna be on a diferent state each time,
    # and hence results would not be identical
    rng = np.random.default_rng(config.seed)
    if min_distance_factor is None:
        min_distance_factor = config.min_distance_factor

    if config.degradation_start_episode > 0:
        shutil.copy(config.network_normal, config.network)

    n_agents = n_agents_warmup + n_agents_post_warmup

    agents = []
    od_pairs, unique_ods = generate_ods(
        n_agents, n_agents_post_warmup, rng, min_distance_factor
    )
    departure_times = generate_departure_times(
        n_agents_warm_up= n_agents_warmup,
        n_agents_post_warm_up= n_agents_post_warmup, 
        rng=rng
    )
    for i in range(n_agents):
        origin, dest = od_pairs[i]
        departure_time = departure_times[i]
        agents.append(
            {
                "id": f"agent_{i+1}",
                "origin": origin,
                "destination": dest,
                "departure_time": departure_time,
                "post_warm_up": departure_time >= config.warm_up_time
            }
        )
    return agents, unique_ods


def generate_ods(
    n_agents, n_agents_post_warmup, rng, min_distance_factor
):

    if config.custom_od_pairs:
        return generate_ods_custom(n_agents, rng)

    # Number of trips used to generate the OD space. By default, the demand of the run.
    n_trips = n_agents_post_warmup
    # Same OD space at every demand: use the reference demand instead (its post-warm-up part)
    if config.od_reference_agents > 0:
        reference = config.od_reference_agents
        n_trips = reference - int(reference * config.warm_up_time / config.end_time)

    with tempfile.TemporaryDirectory() as tmpdir:
        trips_file = os.path.join(tmpdir, "trips.xml")
        # Generate random ods for agents
        generate_random_trips(
            n_trips, trips_file, min_distance_factor, config.seed
        )
        # OD space
        od_space = parse_ods(trips_file)
        # Restricted/bounded OD space
        restricted_od_space_counter = restrict_od_space(
            od_space, config.max_size_od_space, n_trips
        )
        # Sample ods for all the agents from the restricted OD space
        od_pairs, unique_ods = sample_ods(
            restricted_od_space_counter,
            n_agents,
            rng,
        )
    return (od_pairs, unique_ods)

def generate_ods_custom(n_agents, rng):
    """
    Build the OD pool directly from config.custom_od_pairs instead of
    sampling from randomTrips output. No route-diversity screen: the caller
    picked these pairs (and their routes, consumed later by
    simulation.routes.compute_routes) by hand.
    """
    od_space_counter = [
        ((pair["origin"], pair["destination"]), pair["count"])
        for pair in config.custom_od_pairs
    ]
    return sample_ods(od_space_counter, n_agents, rng)

def generate_random_trips(
    n_agents_post_warmup, output_file, min_distance_factor, seed
):
    """
    Generate random trips for the requested number of agents.

    Notes
    -----
    randomTrips.py attempts to find a valid origin–destination pair that
    satisfies the specified constraints (e.g., minimum distance). For each
    requested trip, it performs at most `--maxtries` random attempts.

    If no valid trip is found within `--maxtries` attempts, that trip is
    discarded. Consequently, the total number of generated trips may be
    smaller than the requested number of agents.

    During testing, the limiting factor was not the availability of distinct
    origin–destination pairs, but rather that some valid trips were not found
    within the default limit of 100 random attempts due to the rejection
    sampling process (especially when using a fringe factor). Therefore,
    `--maxtries` was increased to 1000 to reduce the number of discarded trips.

    Rejection sampling process:
    1. Randomly propose a candidate
    2. Check whether it satisfies the required constraints
    3. Accepting it if it does: otherwise rejecting it and trying again
    """

    assert (
        min_distance_factor <= 0.95
    ), f"lower min_distance_factor, otherwise no valid OD pairs will be found"

    min_distance = int(min_distance_factor * compute_diagonal_network(config.network))

    config.min_distance = min_distance
    print(f"min_distance: {min_distance}\n")

    cmd = [
        "randomTrips.py",
        "-n",
        config.network,
        "-b",
        str(0),
        "-e",
        str(config.end_time),
        "-p",
        str((config.end_time - 0) / (n_agents_post_warmup)),
        "--fringe-factor",
        str(config.fringe_factor),
        "--min-distance",
        str(min_distance),
        "--seed",
        str(seed),
        "-o",
        output_file,
        "--maxtries",
        str(config.maxtries),
    ]

    subprocess.run(cmd, check=True)


def parse_ods(trips_file):
    tree = etree.parse(trips_file)
    origins = tree.xpath("//trip/@from")
    destinations = tree.xpath("//trip/@to")
    od_pairs = list(zip(origins, destinations))
    return od_pairs


def restrict_od_space(od_list, k, n_agents_post_warmup):
    """
    Make sure to restrict/bound the OD pool to <= k unique ODs
    """
    counter = Counter(od_list)

    generated_trips = sum(counter.values())
    distinct_ods = len(counter)

    print(f"{distinct_ods} different ods have been found")

    assert n_agents_post_warmup - 1 <= generated_trips <= n_agents_post_warmup + 1, (
        f"Expected {n_agents_post_warmup} generated trips, but only {generated_trips} "
        "were created. Some trips were discarded because randomTrips.py failed to "
        "find a valid origin–destination pair within --maxtries attempts, not "
        "necessarily because no feasible OD pair exists. Consider increasing "
        "--maxtries or relaxing the trip generation constraints."
    )
    print(
        f"{generated_trips} trips have been generated. They coincide with the specified n_agents_post_warmup"
    )

    # Limit pool to k ODs (e.g., most frequent)
    # .most_common() returns [(('A','B'), 3), (('C','D'), 2)]
    most_common = counter.most_common(k)
    return most_common


def sample_ods(od_space_counter, n_agents, rng):
    """
    Sample from a OD space counter object. That is [((A,B),3),((A,C),2)]
    It will receive the reduced OD space counter object
    """

    unique_ods = [od for od, _ in od_space_counter]
    counts = [count for _, count in od_space_counter]

    # Step 2: Probabilities within reduced pool
    total = sum(counts)
    probs = [c / total for c in counts]

    # Step 3: sample MANY agents from FEW ODs
    ods = rng.choice(len(unique_ods), size=n_agents, p=probs)
    ods = [unique_ods[i] for i in ods]
    return (ods, unique_ods)


def generate_departure_times(n_agents_warm_up, n_agents_post_warm_up, rng):

    # 1. Generate random departure times for warm_up agents
    departure_times_warm_up = rng.integers(
        0,
        config.warm_up_time,
        size=n_agents_warm_up,
    )

    # 2. Generate random departure times for post_warm_up agents
    departure_times_post_warm_up = rng.integers(
        config.warm_up_time,
        config.end_time,
        size=n_agents_post_warm_up,
    )

    departure_times = np.concatenate([departure_times_warm_up, departure_times_post_warm_up])
    departure_times = [int(departure_time) for departure_time in departure_times]
    # Sort departure times, to avoid problems in SUMO simulation and for clarity. The agent_1 should be the first to departure, the agent_2 the second...
    departure_times.sort()
    return departure_times


def build_od_space(n_agents_post_warmup, min_distance_factor=None, seed=None):
    if min_distance_factor is None:
        min_distance_factor = config.min_distance_factor
    seed = seed if seed is not None else config.seed
    with tempfile.TemporaryDirectory() as tmpdir:
        trips_file = os.path.join(tmpdir, "trips.xml")
        generate_random_trips(
            n_agents_post_warmup, trips_file, min_distance_factor, seed
        )
        od_space = parse_ods(trips_file)
        return restrict_od_space(
            od_space, config.max_size_od_space, n_agents_post_warmup
        )


def generate_agents_from_od_space(od_space_counter, n_agents, rng):
    od_pairs, unique_ods = sample_ods(od_space_counter, n_agents, rng)
    # No warm-up/post-warm-up split here: this path feeds CongestionSimulator
    # only, which never reads post_warm_up, so departure times are sampled
    # uniformly across the full simulation window.
    departure_times = rng.integers(0, config.end_time, size=n_agents)
    departure_times = sorted(int(t) for t in departure_times)
    agents = [
        {
            "id": f"agent_{i + 1}",
            "origin": od_pairs[i][0],
            "destination": od_pairs[i][1],
            "departure_time": departure_times[i],
        }
        for i in range(n_agents)
    ]
    return agents, unique_ods
