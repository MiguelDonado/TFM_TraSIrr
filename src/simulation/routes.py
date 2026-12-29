"""
Route alternatives per OD pair, computed once before training.

compute_routes returns a RouteSet: for each (origin, dest) a list of k
different routes (each a list of edge ids). Route 0 is always the free-flow
shortest path, computed with duarouter. The rest depend on
config.route_method:

- "janux" (default): sends many distracted drivers from origin to dest and
  keeps k of the routes they used. JanuX does not guarantee that the shortest
  path is one of them, that is why we compute it separately.
- "duarouter" (used in the thesis): re-runs duarouter with edge weights
  perturbed by a random factor, one run per seed, until every OD has k
  different routes or the seeds run out. So k is a maximum, not a guarantee.

If config.custom_od_pairs is set, the routes given there are used as is.
"""

import os
import subprocess
import tempfile
from itertools import islice

import janux
import networkx as nx
import numpy as np

from config.config import config
from config.paths import UNDESIRED_ROUTE_FILE
from domain import RouteSet
from utils.od_routes import parse_route


def compute_routes(
    unique_ods, seed, k=None, method=None, beta=None, random_factor=None
):
    """
    Input:
        unique_ods: list of (origin, dest) pairs, in a fixed order
        seed: to obtain the same routes every time
        k: routes per OD (default config.n_routes_per_OD)
        method: "janux" or "duarouter" (default config.route_method)
        beta: only for janux, how distracted the drivers are
              (default config.janux_beta)
        random_factor: only for duarouter, how much the edge weights are
                       perturbed (default config.random_factor)
    Output:
        RouteSet mapping (origin, dest) -> list of k routes, each a list of
        edge ids. An OD can have fewer than k (see _janux_routes and
        _duarouter_routes). Empty RouteSet if duarouter finds no route.
    """
    # 0. Manage default arguments
    k = k if k is not None else config.n_routes_per_OD
    method = method if method is not None else config.route_method
    beta = beta if beta is not None else config.janux_beta
    random_factor = (
        random_factor if random_factor is not None else config.random_factor
    )

    # 1. Hand-written routes
    if config.custom_od_pairs:
        return RouteSet(_custom_routes())

    # 2. Computed routes
    if method == "janux":
        return RouteSet(_janux_routes(unique_ods, seed, k, beta))
    if method == "duarouter":
        return RouteSet(_duarouter_routes(unique_ods, seed, k, random_factor))
    raise ValueError(f"Unknown route_method: {method} (janux or duarouter)")


def _custom_routes():
    """
    Output: dict (origin, dest) -> routes, taken as is from
            config.custom_od_pairs (hand-written routes)
    """
    return {
        (pair["origin"], pair["destination"]): pair["routes"]
        for pair in config.custom_od_pairs
    }


##########
# JANUX
##########
def _janux_routes(unique_ods, seed, k, beta):
    """
    Input:  unique_ods, seed, k, beta (see compute_routes)
    Output: dict (origin, dest) -> list of k routes. If fewer than k routes
            exist for an OD, all of them. Empty if duarouter finds no route.
    Logic:
        1. Compute the shortest path of every OD with duarouter.
        2. For every OD, compute k routes with JanuX, and make sure that the
           shortest path is one of them, at index 0.
    """
    # 1. Shortest path of every OD (duarouter)
    with tempfile.TemporaryDirectory() as tmpdir:
        shortest_paths = _compute_shortest_paths(unique_ods, tmpdir)
    if not shortest_paths:
        return {}

    # 2. K routes of every OD (janux)
    network = _build_janux_network()

    routes_by_od = {}
    for (origin, dest), shortest_path in shortest_paths.items():
        # 2.1. Check that k routes exist (if not, JanuX would never stop)
        n_routes = _count_routes(network, origin, dest, k)
        if n_routes < k:
            print(f"WARNING: only {n_routes} routes exist from {origin} to {dest}")
        # 2.2. Generate the routes (JanuX)
        janux_routes = _run_janux(network, origin, dest, n_routes, seed, beta)
        # 2.3. Make sure that route 0 is the shortest path
        routes_by_od[(origin, dest)] = _add_shortest_path(
            janux_routes, shortest_path, n_routes
        )

    return routes_by_od


def _add_shortest_path(janux_routes, shortest_path, k):
    """
    Input:  janux_routes, list of k routes of one OD; shortest_path of that
            OD (list of edge ids); k
    Output: list of k routes, where route 0 is the shortest path
    Logic:  if the shortest path is already one of the JanuX routes, move it
            to the beginning. If not, add it at the beginning and drop the
            last JanuX route.
    """
    alternatives = [route for route in janux_routes if route != shortest_path]
    return [shortest_path] + alternatives[: k - 1]


def _build_janux_network():
    """
    Output: config.network as the graph that JanuX needs, with the free-flow
            travel time of each edge
    Logic:  JanuX asks for three files (connections, edges, and lengths and
            speeds), but the .net.xml already contains everything.
    """
    return janux.build_digraph(
        connection_file=config.network,
        edge_file=config.network,
        route_file=config.network,
    )


def _count_routes(network, origin, dest, k):
    """
    Input:  network (from _build_janux_network), origin, dest, k
    Output: number of different routes (without loops) that JanuX can find from
            origin to dest, counting up to k
    Logic:  JanuX always goes straight to dest when it is the next edge. So, from
            the edges connected to dest, we remove all the options except dest.
            Otherwise, we would count routes that JanuX can never find, and it
            would never stop looking for them.
            shortest_simple_paths: gives back a generator that allow us to get the
            k shortest-paths.
            islice: ask for only k paths
    Example: origin A and dest D are next to each other. From A, a driver can go
            to D or to B, so the network has two routes: A -> D and A -> B -> D.
            JanuX always takes A -> D. If we asked it for 2 routes, it would
            never stop. Removing the option A -> B, we count only 1.
    """
    # Copy: the original network is still needed to generate the routes
    network = network.copy()
    for edge in list(network.predecessors(dest)):
        for next_edge in list(network.successors(edge)):
            if next_edge != dest:
                network.remove_edge(edge, next_edge)

    routes = nx.shortest_simple_paths(network, origin, dest)
    return len(list(islice(routes, k)))


def _run_janux(network, origin, dest, k, seed, beta):
    """
    Input:  network (from _build_janux_network), origin, dest, k, seed, beta
    Output: list of k different routes (each a list of edge ids)
    Logic:  JanuX accepts several origins and destinations, but it computes
            the routes of all their combinations, and we only want those of
            our OD pairs. Therefore, we call it once per OD pair.
            It keeps sending drivers until it finds k different routes: if
            they do not exist, it never stops. That is why we check it
            before, with _count_routes.
    """
    routes = janux.extended_generator(
        network,
        origins=[origin],
        destinations=[dest],
        number_of_paths=k,
        random_seed=seed,
        beta=beta,
        num_samples=config.janux_num_samples,
        # The default ("time") counts edges instead of travel time
        weight="travel_time",
        allow_loops=False,
        # Make the drivers more distracted only if, after sending all of them,
        # there are still fewer than k different routes
        adaptive=True,
        tolerate_num_iterations=config.janux_num_samples,
        verbose=False,
    )
    # JanuX identifies the OD pairs by position: (0, 0) is the only one here
    return [list(route) for route in routes[(0, 0)]]


def _compute_shortest_paths(unique_ods, tmpdir):
    """
    Input:  unique_ods, list of (origin, dest) pairs; tmpdir, folder for the
            temporary files
    Output: dict (origin, dest) -> free-flow shortest path (list of edge
            ids). Empty if duarouter finds no route.
    Logic:  write one trip per OD, and run duarouter without perturbation
            (one route per trip, in the same order).
    """
    trips_file = os.path.join(tmpdir, "trips.xml")
    routes_file = os.path.join(tmpdir, "routes.xml")
    _write_trips(trips_file, unique_ods)

    shortest_paths = _run_duarouter(
        trips_file, routes_file, random_factor=1.0, seed=config.seed
    )
    if not shortest_paths:
        return {}

    return dict(zip(unique_ods, shortest_paths))


##########
# DUAROUTER (method used in the thesis)
##########
def _duarouter_routes(unique_ods, seed, k, random_factor):
    """
    Input:  unique_ods, seed, k, random_factor (see compute_routes)
    Output: dict (origin, dest) -> list of up to k routes. Empty if duarouter
            finds no route.
    Logic:
        1. Sample one duarouter seed per attempt.
        2. Compute the shortest path of every OD: it is route 0.
        3. For each seed, run duarouter with perturbed edge weights and keep
           any new route, until every OD has k routes.
    """
    # 1. One seed per attempt
    rng = np.random.default_rng(seed)
    seeds = rng.integers(0, 100000, size=config.max_attempts)

    with tempfile.TemporaryDirectory() as tmpdir:
        # 2. Shortest path of every OD
        shortest_paths = _compute_shortest_paths(unique_ods, tmpdir)
        routes_by_od = {od: [path] for od, path in shortest_paths.items()}

        # 3. Alternative routes
        _fill_alternative_routes(routes_by_od, tmpdir, seeds, k, random_factor)

    return routes_by_od


def _fill_alternative_routes(routes_by_od, tmpdir, seeds, k, random_factor):
    """
    Input:  routes_by_od, dict (origin, dest) -> list of routes, already
            holding the shortest path; tmpdir, folder for the temporary
            files; seeds; k; random_factor
    Output: None. routes_by_od is modified in place.
    Logic:  one duarouter run per seed with perturbed weights; a route is
            added to its OD only if it is new and the OD has fewer than k.
            Stops early once every OD has k routes.
    """
    trips_file = os.path.join(tmpdir, "trips.xml")
    routes_file = os.path.join(tmpdir, "routes.xml")
    _write_trips(trips_file, routes_by_od)

    for seed in seeds:
        if all(len(routes) >= k for routes in routes_by_od.values()):
            break

        new_routes = _run_duarouter(trips_file, routes_file, random_factor, seed)
        for routes, new_route in zip(routes_by_od.values(), new_routes):
            if new_route not in routes and len(routes) < k:
                routes.append(new_route)


##########
# SHARED HELPERS
##########
def _run_duarouter(trips_file, routes_file, random_factor, seed):
    """
    Input:  trips_file (one trip per OD), routes_file (where duarouter
            writes), random_factor, seed
    Output: list with one route (list of edge ids) per trip, in trip order
    Logic:  run the duarouter CLI on config.network, then parse its output.
            random_factor 1.0 means no perturbation (pure shortest path).
    """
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
        "--weights.random-factor",
        str(random_factor),
        "--seed",
        str(seed),
        "--no-step-log",
    ]
    subprocess.run(cmd, check=True)
    UNDESIRED_ROUTE_FILE.unlink(missing_ok=True)

    return parse_route(routes_file)


def _write_trips(file_path, unique_ods):
    """
    Input:  file_path, unique_ods
    Output: None. Writes a SUMO trips XML with one trip per OD, all
            departing at 0 (departure time does not matter for routing).
    Goal:   give duarouter, as a file, the OD pairs whose routes it has to
            compute.
    """
    with open(file_path, "w") as f:
        f.write("<routes>\n")
        for i, (origin, destination) in enumerate(unique_ods):
            f.write(
                f"""\t<trip id="t{i}" from="{origin}" to="{destination}" depart="0"/>\n"""
            )
        f.write("</routes>\n")
