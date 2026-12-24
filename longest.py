"""find the longest shortest route between two articles."""

import numpy as np
from app.graph import Graph, ROOT

DATA_DIR = ROOT / "data"
HUB_ID = 331450  # a central article in this snapshot


def farthest(graph, page, reverse=False):
    distances = graph.distances(page, reverse)
    other = int(distances.argmax())
    start, end = (other, page) if reverse else (page, other)
    return int(distances[other]), start, end


def longest(graph):
    if not graph.size:
        return []
    hub = min(HUB_ID, graph.size - 1)
    to_hub = graph.distances(hub, reverse=True)
    from_hub = graph.distances(hub)
    best = (int(from_hub.max()), hub, int(from_hub.argmax()))

    # check targets the hub cannot reach by following their incoming links.
    for end in np.flatnonzero((from_hub < 0) & (np.diff(graph.incoming[0]) > 0)):
        best = max(best, farthest(graph, int(end), reverse=True))

    # going through the hub sets a maximum for the remaining pairs.
    limit = to_hub + int(from_hub.max())
    limit[to_hub < 0] = graph.size
    for start in np.argsort(limit)[::-1]:
        if limit[start] <= best[0]:
            break
        if graph.outgoing[0][start] != graph.outgoing[0][start + 1]:
            best = max(best, farthest(graph, int(start)))

    clicks, start, end = best
    return graph.run(start, end, graph.mask())[0] if clicks else []


if __name__ == "__main__":
    graph = Graph(DATA_DIR)
    route = longest(graph)
    if route:
        print(f"{len(route) - 1} clicks", *graph.titles.labels(route), sep="\n")
    else:
        print("no connected pair")
