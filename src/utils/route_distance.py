"""
Distance between two SUMO routes, based on the length of the edges they share.

Jaccard similarity: J(A,B) = L_AB / (L_A + L_B - L_AB)
Jaccard distance:   d(A,B) = 1 - J(A,B)

    L_A, L_B: length of each route
    L_AB:     length of the edges in both routes

    d = 0: the routes have the same edges
    d = 1: the routes have no edge in common

Example: A and B are 1000 m long each, and they share 800 m
    in both: 800 m, in at least one: 1000 + 1000 - 800 = 1200 m
    d = 1 - 800 / 1200 = 0.33

The order of the edges is not taken into account. The junctions are not counted either,
because a route only contains its normal edges.
"""


def jaccard_distance(route_a: list[str], route_b: list[str], net) -> float:
    """
    route_a, route_b: lists of edge ids
    net: network loaded with sumolib.net.readNet(). It is not the path of the file, so that
         comparing many routes doesn't read the file every time.
    """
    edges_a = set(route_a)
    edges_b = set(route_b)

    # edges_a & edges_b: edges in both routes
    shared_length = _total_length(edges_a & edges_b, net)
    # edges_a | edges_b: edges in at least one route. A set has no duplicates, so the
    # shared edges are counted only once and we don't need to subtract L_AB
    total_length = _total_length(edges_a | edges_b, net)

    return 1 - shared_length / total_length


def _total_length(edges: set[str], net) -> float:
    """
    Return the total length of the edges in meters
    """
    return sum(net.getEdge(edge).getLength() for edge in edges)
