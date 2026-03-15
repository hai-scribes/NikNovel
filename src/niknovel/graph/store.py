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

    def location_subgraph(self) -> "nx.Graph":
        """Undirected subgraph of LOCATION nodes + CONNECTED_TO edges."""
        location_ids = set(self.nodes_by_type("LOCATION"))
        subgraph = nx.Graph()
        for lid in location_ids:
            subgraph.add_node(lid, **dict(self.graph.nodes[lid]))
        for u, v, data in self.graph.edges(data=True):
            if data.get("edge_type") == "CONNECTED_TO" and u in location_ids and v in location_ids:
                subgraph.add_edge(u, v, **dict(data))
        return subgraph

    def characters_at_location(self, location_id: str) -> list[str]:
        """Return character IDs with LOCATED_AT edge to this location."""
        result: list[str] = []
        for char_id in self.nodes_by_type("CHARACTER"):
            if self.graph.has_edge(char_id, location_id):
                edge_data = self.graph.edges[char_id, location_id]
                if edge_data.get("edge_type") == "LOCATED_AT":
                    result.append(char_id)
        return result

    def get_connection_weight(self, loc_a: str, loc_b: str, weight: str = "travel_hours") -> float:
        """Get edge weight between two connected locations."""
        if self.graph.has_edge(loc_a, loc_b):
            return float(self.graph.edges[loc_a, loc_b].get(weight, 24.0))
        if self.graph.has_edge(loc_b, loc_a):
            return float(self.graph.edges[loc_b, loc_a].get(weight, 24.0))
        return 24.0
