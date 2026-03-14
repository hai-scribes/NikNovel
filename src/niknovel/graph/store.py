"""Knowledge graph store wrapping NetworkX DiGraph."""
from __future__ import annotations

import networkx as nx


class WorldGraph:
    """In-memory knowledge graph backed by NetworkX."""

    def __init__(self) -> None:
        self.graph: nx.DiGraph = nx.DiGraph()
        self.metadata: dict[str, object] = {}

    @property
    def node_count(self) -> int:
        return int(self.graph.number_of_nodes())

    @property
    def edge_count(self) -> int:
        return int(self.graph.number_of_edges())

    def add_node(self, node_id: str, node_type: str, **properties: object) -> None:
        """Add a node with type and properties."""
        self.graph.add_node(node_id, node_type=node_type, **properties)

    def add_edge(self, source: str, target: str, edge_type: str, **properties: object) -> None:
        """Add a typed edge between two nodes."""
        self.graph.add_edge(source, target, edge_type=edge_type, **properties)

    def get_node(self, node_id: str) -> dict[str, object] | None:
        """Get node data, or None if not found."""
        if node_id in self.graph:
            return dict(self.graph.nodes[node_id])
        return None

    def has_node(self, node_id: str) -> bool:
        return bool(self.graph.has_node(node_id))

    def has_edge(self, source: str, target: str) -> bool:
        return bool(self.graph.has_edge(source, target))

    def nodes_by_type(self, node_type: str) -> list[str]:
        """Return all node IDs of a given type."""
        return [n for n, d in self.graph.nodes(data=True) if d.get("node_type") == node_type]
