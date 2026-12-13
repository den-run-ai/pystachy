"""Shortest paths using an explicit compact adjacency representation.

# Pystachy port: adapted from Imre examples/road_routing.py at
# c5e6864ecae47d18ca3159eaf44efbc90569741b (MIT; upstream/LICENSE-MIT).
# Replace nested lists/retained tuples with PairRows and traverse stable edge IDs.
# Reserve the advertised arc count; check the DIMACS header, endpoints, weights
# and final count. The heap and route relaxation algorithm are unchanged.
"""

import sys

from pair_rows import PairRows
from upstream.route_planner import heap_pop, heap_push


def load_graph(path: str) -> PairRows:
    graph = PairRows(0)
    expected = -1
    with open(path, encoding="utf-8") as source:
        for line in source:
            if line.startswith("p "):
                columns = line.split()
                if expected != -1 or len(columns) != 4 or columns[1] != "sp":
                    raise ValueError("expected one DIMACS sp header")
                nodes = int(columns[2])
                expected = int(columns[3])
                if nodes < 0 or expected < 0:
                    raise ValueError("negative graph size")
                graph = PairRows(nodes + 1, expected)
            elif line.startswith("a "):
                columns = line.split()
                if expected == -1 or len(columns) != 4:
                    raise ValueError("arc before header or malformed arc")
                origin = int(columns[1])
                target = int(columns[2])
                weight = int(columns[3])
                if origin < 1 or origin >= graph.rows() or target < 1 or target >= graph.rows():
                    raise ValueError("arc endpoint outside graph")
                if weight < 0:
                    raise ValueError("negative arc weight")
                if graph.count() == expected:
                    raise ValueError("too many arcs")
                graph.append(origin, target, weight)
            elif not line.startswith("c") and line.strip():
                raise ValueError("unknown DIMACS record")
    if expected == -1 or graph.count() != expected:
        raise ValueError("missing header or arcs")
    return graph


def distance(graph: PairRows, start: int, end: int) -> int:
    if start < 1 or start >= graph.rows() or end < 1 or end >= graph.rows():
        raise ValueError("query endpoint outside graph")
    best = [-1] * graph.rows()
    best[start] = 0
    nodes = [start]
    costs = [0]
    while nodes:
        cost = costs[0]
        node = heap_pop(nodes, costs)
        if node == end:
            return cost
        if cost == best[node]:
            edge = graph.first_edge(node)
            while edge != -1:
                neighbor, weight = graph.pair(edge)
                candidate = cost + weight
                if best[neighbor] == -1 or candidate < best[neighbor]:
                    best[neighbor] = candidate
                    heap_push(nodes, costs, neighbor, candidate)
                edge = graph.next_edge(edge)
    return -1


def main() -> None:
    graph = load_graph(sys.argv[1])
    if len(sys.argv) == 2:
        print(f"{graph.rows() - 1} {graph.count()}")
    for pair in sys.argv[2:]:
        endpoints = pair.split(",")
        if len(endpoints) != 2:
            raise ValueError("query needs two endpoints")
        print(distance(graph, int(endpoints[0]), int(endpoints[1])))


if __name__ == "__main__":
    main()
