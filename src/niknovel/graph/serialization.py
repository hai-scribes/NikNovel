"""Graph serialization to/from JSON."""
from __future__ import annotations

import json
from pathlib import Path

import networkx as nx
from networkx.readwrite import json_graph

from niknovel.graph.store import WorldGraph


def save_graph(world_graph: WorldGraph, path: Path) -> None:
    """Serialize a WorldGraph to JSON file."""
    data = json_graph.node_link_data(world_graph.graph)
    data["metadata"] = world_graph.metadata
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def load_graph(path: Path) -> WorldGraph:
    """Deserialize a WorldGraph from JSON file."""
    with open(path) as f:
        data = json.load(f)

    wg = WorldGraph()
    metadata = data.pop("metadata", {})
    wg.graph = json_graph.node_link_graph(data, directed=True)
    wg.metadata = metadata
    return wg
