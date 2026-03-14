"""Graph query utilities."""
from __future__ import annotations

from typing import Set

import networkx as nx

from niknovel.graph.store import WorldGraph


def entities_within_hops(graph: WorldGraph, start_nodes: list[str], max_hops: int) -> set[str]:
    """Return all node IDs reachable within max_hops from any start node."""
    result: set[str] = set()
    for start in start_nodes:
        if start not in graph.graph:
            continue
        # BFS to max_hops in undirected view
        undirected = graph.graph.to_undirected()
        lengths = nx.single_source_shortest_path_length(undirected, start, cutoff=max_hops)
        result.update(lengths.keys())
    return result


def character_knows_secret(graph: WorldGraph, character_id: str, secret_id: str) -> bool:
    """Check if a character has a KNOWS edge to a secret."""
    return bool(
        graph.graph.has_edge(character_id, secret_id)
        and graph.graph.edges[character_id, secret_id].get("edge_type") == "KNOWS"
    )
