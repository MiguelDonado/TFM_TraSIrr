"""
Route alternatives per OD pair, computed once before training.

compute_routes returns a RouteSet: for each (origin, dest) a list of up to k
routes (each a list of edge ids). The first route is the free-flow shortest
path; the rest come from re-running duarouter with edge weights perturbed by
a random factor, one run per seed, until every OD has k distinct routes or
the seeds run out. So k is a maximum, not a guarantee.

If config.custom_od_pairs is set, the routes given there are used as is.

This logic used to live inside Scenario.compute_k_routes; it was moved here
unchanged so that route generation does not depend on SUMO's per-day runs.
"""

import os
import subprocess
import tempfile

from config.config import config
from config.paths import UNDESIRED_ROUTE_FILE
from domain import RouteSet
from utils.od_routes import parse_route


def compute_routes(unique_ods, seeds, k=None, random_factor=None):
    """
    Input:
        unique_ods: list of (origin, dest) pairs, in a fixed order
        seeds: one duarouter seed per attempt to find an alternative route
        k: maximum routes per OD (default config.n_routes_per_OD)
        random_factor: duarouter --weights.random-factor
                       (default config.random_factor)
    Output:
        RouteSet mapping (origin, dest) -> list of up to k routes, each a
        list of edge ids. Empty RouteSet if duarouter finds no route.
    Logic:
        1. If config.custom_od_pairs is set, return those routes directly.
        2. Write one trip per OD to a temporary trips file.
        3. Run duarouter without perturbation: the free-flow shortest path
           becomes route 0 of every OD.
        4. For each seed, run duarouter again with perturbed edge weights
           and keep any new distinct route, until every OD has k routes.
    """
    k = k if k is not None else config.n_routes_per_OD
    random_factor = (
        random_factor if random_factor is not None else config.random_factor
    )

    if config.custom_od_pairs:
        return RouteSet(_custom_routes(unique_ods))

    with tempfile.TemporaryDirectory() as tmpdir:
        trips_file = os.path.join(tmpdir, "trips.xml")
        routes_file = os.path.join(tmpdir, "routes.xml")

        _write_trips(trips_file, unique_ods)

        # Free-flow shortest path first (random factor 1.0 = no perturbation)
        best_routes = _run_duarouter(trips_file, routes_file, random_factor=1.0)
        if not best_routes:
            return RouteSet({})

        routes_per_od = [[r] for r in best_routes]
        _fill_alternative_routes(
            routes_per_od, trips_file, routes_file, seeds, k, random_factor
        )

        UNDESIRED_ROUTE_FILE.unlink(missing_ok=True)

        return RouteSet(dict(zip(unique_ods, routes_per_od)))


def _custom_routes(unique_ods):
    """
    Input:  unique_ods, list of (origin, dest) pairs
    Output: dict (origin, dest) -> routes, taken as is from
            config.custom_od_pairs (hand-written routes for toy networks)
    Logic:  index config.custom_od_pairs by OD, then keep only unique_ods
            in their order.
    """
    routes_by_od = {
        (pair["origin"], pair["destination"]): pair["routes"]
        for pair in config.custom_od_pairs
    }
    return {od: routes_by_od[od] for od in unique_ods}


def _fill_alternative_routes(
    routes_per_od, trips_file, routes_file, seeds, k, random_factor
):
    """
    Input:  routes_per_od, one list of routes per OD (same order as the
            trips file), already holding the shortest path; seeds; k;
            random_factor
    Output: None. routes_per_od is modified in place.
    Logic:  one duarouter run per seed with perturbed weights; a route is
            added to its OD only if it is new and the OD has fewer than k.
            Stops early once every OD has k routes.
    """
    for seed in seeds:
        if all(len(rlist) >= k for rlist in routes_per_od):
            break

        new_routes = _run_duarouter(
            trips_file, routes_file, random_factor=random_factor, seed=seed
        )
        if not new_routes:
            continue

        for i, route in enumerate(new_routes):
            if route not in routes_per_od[i] and len(routes_per_od[i]) < k:
                routes_per_od[i].append(route)


def _run_duarouter(trips_file, routes_file, random_factor, seed=None):
    """
    Input:  trips_file (one trip per OD), routes_file (where duarouter
            writes), random_factor, seed (default config.seed)
    Output: list with one route (list of edge ids) per trip, in trip order
    Logic:  run the duarouter CLI on config.network, then parse its output.
            random_factor 1.0 means no perturbation (pure shortest path).
    """
    seed = seed if seed is not None else config.seed

    cmd = [
        "duarouter",
        "-n",
        config.network,
        "--route-files",
        trips_file,
        "-o",
        routes_file,
        "--routing-threads",
        str(config.n_threads),
        "--routing-algorithm",
        config.routing_algorithm,
        # --max-alternatives does not seem to produce more than one route,
        # kept just in case
        "--max-alternatives",
        "1",
        "--weights.random-factor",
        str(random_factor),
        "--seed",
        str(seed),
        "--no-step-log",
    ]
    subprocess.run(cmd, check=True)

    return parse_route(routes_file)


def _write_trips(file_path, unique_ods):
    """
    Input:  file_path, unique_ods
    Output: None. Writes a SUMO trips XML with one trip per OD, all
            departing at 0 (departure time does not matter for routing).
    """
    with open(file_path, "w") as f:
        f.write("<routes>\n")
        for i, (origin, destination) in enumerate(unique_ods):
            f.write(
                f"""\t<trip id="t{i}" from="{origin}" to="{destination}" depart="0"/>\n"""
            )
        f.write("</routes>\n")
