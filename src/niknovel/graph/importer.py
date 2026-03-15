"""Import YAML world files into a WorldGraph."""
from __future__ import annotations

import warnings
from pathlib import Path
from typing import List

from ruamel.yaml import YAML

from niknovel.graph.store import WorldGraph
from niknovel.models.character import Character
from niknovel.models.connection import Connection
from niknovel.models.event import WorldEvent
from niknovel.models.faction import Faction
from niknovel.models.location import Location
from niknovel.models.narrative import ActBoundary, ForeshadowSeed, StoryConfig, TensionThread
from niknovel.models.secret import Secret


class ImportError(Exception):
    """Raised when YAML import fails validation."""


class WorldImporter:
    """Imports YAML files from a world directory into a WorldGraph."""

    def __init__(self, world_dir: Path) -> None:
        self.world_dir = world_dir
        self.yaml = YAML()
        self._all_node_ids: set[str] = set()

    def import_world(self) -> WorldGraph:
        """Import the entire world directory into a graph."""
        graph = WorldGraph()
        dangling_refs: list[str] = []

        # 1. World metadata
        self._import_world_yaml(graph)

        # 2. Locations (before characters, so we can check location refs)
        location_ids = self._import_locations(graph)

        # 2b. Connections (explicit connection data with distances/travel hours)
        self._import_connections(graph, location_ids)

        # 2c. Auto-layout fallback for locations without coordinates
        self._auto_layout(graph)

        # 3. Characters
        character_ids = self._import_characters(graph, location_ids, dangling_refs)

        # 4. Factions
        self._import_factions(graph, character_ids)

        # 5. Timeline
        self._import_timeline(graph, character_ids, location_ids)

        # 6. Secrets
        self._import_secrets(graph, character_ids)

        # 7. Story config (narrative structure)
        self._import_story_config(graph)

        # Warn about dangling references
        for ref in dangling_refs:
            warnings.warn(f"Dangling reference: {ref}", UserWarning, stacklevel=2)

        return graph

    def _import_world_yaml(self, graph: WorldGraph) -> None:
        """Import world.yaml as a WORLD root node."""
        world_file = self.world_dir / "world.yaml"
        if not world_file.exists():
            return

        data = self.yaml.load(world_file)
        if data is None:
            return

        graph.add_node(
            "world",
            node_type="WORLD",
            name=data.get("name", ""),
            era=data.get("era", ""),
            description=data.get("description", ""),
            regions=data.get("regions", []),
        )
        graph.metadata = dict(data)

    def _import_locations(self, graph: WorldGraph) -> set[str]:
        """Import location YAML files. Returns set of location IDs."""
        location_ids: set[str] = set()
        loc_dir = self.world_dir / "locations"
        if not loc_dir.exists():
            return location_ids

        # First pass: create all location nodes
        locations: list[Location] = []
        for yaml_file in sorted(loc_dir.glob("*.yaml")):
            data = self.yaml.load(yaml_file)
            if data is None:
                continue
            try:
                loc = Location(**data)
            except Exception as e:
                raise ImportError(f"Validation error in {yaml_file}: {e}") from e

            graph.add_node(
                loc.id,
                node_type="LOCATION",
                name=loc.name,
                description=loc.description,
                region=loc.region,
                x=loc.x,
                y=loc.y,
                terrain=loc.terrain,
                icon=loc.icon,
            )
            location_ids.add(loc.id)
            self._all_node_ids.add(loc.id)
            locations.append(loc)

        # Second pass: create CONNECTED_TO edges
        for loc in locations:
            for connected_id in loc.connected_location_ids:
                if connected_id in location_ids:
                    graph.add_edge(loc.id, connected_id, edge_type="CONNECTED_TO")

        return location_ids

    def _import_connections(self, graph: WorldGraph, location_ids: set[str]) -> None:
        """Import connections.yaml with distances and travel hours."""
        conn_file = self.world_dir / "connections.yaml"
        if not conn_file.exists():
            # Infer defaults from existing CONNECTED_TO edges
            for u, v, data in list(graph.graph.edges(data=True)):
                if data.get("edge_type") == "CONNECTED_TO":
                    graph.graph.edges[u, v]["distance"] = 1.0
                    graph.graph.edges[u, v]["travel_hours"] = 24.0
            return

        raw = self.yaml.load(conn_file)
        if not raw or not isinstance(raw, list):
            return

        # Track which edges got explicit data
        explicit_edges: set[tuple[str, str]] = set()

        for conn_data in raw:
            try:
                conn = Connection(**conn_data)
            except Exception as e:
                raise ImportError(f"Validation error in connections.yaml: {e}") from e

            if conn.from_location not in location_ids or conn.to_location not in location_ids:
                continue

            # Update or create forward edge
            if not graph.has_edge(conn.from_location, conn.to_location):
                graph.add_edge(
                    conn.from_location, conn.to_location, edge_type="CONNECTED_TO",
                )
            graph.graph.edges[conn.from_location, conn.to_location]["distance"] = conn.distance
            graph.graph.edges[conn.from_location, conn.to_location]["travel_hours"] = conn.travel_hours
            graph.graph.edges[conn.from_location, conn.to_location]["terrain"] = conn.terrain
            explicit_edges.add((conn.from_location, conn.to_location))

            if conn.bidirectional:
                if not graph.has_edge(conn.to_location, conn.from_location):
                    graph.add_edge(
                        conn.to_location, conn.from_location, edge_type="CONNECTED_TO",
                    )
                graph.graph.edges[conn.to_location, conn.from_location]["distance"] = conn.distance
                graph.graph.edges[conn.to_location, conn.from_location]["travel_hours"] = conn.travel_hours
                graph.graph.edges[conn.to_location, conn.from_location]["terrain"] = conn.terrain
                explicit_edges.add((conn.to_location, conn.from_location))

        # Fill defaults for edges without explicit connection data
        for u, v, data in list(graph.graph.edges(data=True)):
            if data.get("edge_type") == "CONNECTED_TO" and (u, v) not in explicit_edges:
                graph.graph.edges[u, v].setdefault("distance", 1.0)
                graph.graph.edges[u, v].setdefault("travel_hours", 24.0)

    def _auto_layout(self, graph: WorldGraph) -> None:
        """Auto-layout locations that have default (0,0) coordinates."""
        import math

        location_ids = graph.nodes_by_type("LOCATION")
        if not location_ids:
            return

        # Check if any location needs auto-layout
        needs_layout = [
            lid for lid in location_ids
            if graph.graph.nodes[lid].get("x", 0.0) == 0.0
            and graph.graph.nodes[lid].get("y", 0.0) == 0.0
        ]
        if not needs_layout:
            return

        # Simple circular layout for locations without coordinates
        n = len(needs_layout)
        for i, lid in enumerate(sorted(needs_layout)):
            angle = 2 * math.pi * i / n
            graph.graph.nodes[lid]["x"] = 500.0 + 400.0 * math.cos(angle)
            graph.graph.nodes[lid]["y"] = 500.0 + 400.0 * math.sin(angle)

    def _import_characters(
        self, graph: WorldGraph, location_ids: set[str], dangling_refs: list[str]
    ) -> set[str]:
        """Import character YAML files. Returns set of character IDs."""
        character_ids: set[str] = set()
        char_dir = self.world_dir / "characters"
        if not char_dir.exists():
            return character_ids

        for yaml_file in sorted(char_dir.glob("*.yaml")):
            data = self.yaml.load(yaml_file)
            if data is None:
                continue
            try:
                char = Character(**data)
            except Exception as e:
                raise ImportError(f"Validation error in {yaml_file}: {e}") from e

            graph.add_node(
                char.id,
                node_type="CHARACTER",
                name=char.name,
                traits=list(char.traits),
                emotional_state=char.emotional_state,
                backstory=char.backstory,
                goals=list(char.goals),
                voice_style=char.voice_style,
            )
            character_ids.add(char.id)
            self._all_node_ids.add(char.id)

            # LOCATED_AT edge
            if char.location_id:
                if char.location_id in location_ids:
                    graph.add_edge(char.id, char.location_id, edge_type="LOCATED_AT")
                else:
                    dangling_refs.append(f"{char.id} references location {char.location_id}")

        return character_ids

    def _import_factions(self, graph: WorldGraph, character_ids: set[str]) -> None:
        """Import faction YAML files."""
        fac_dir = self.world_dir / "factions"
        if not fac_dir.exists():
            return

        for yaml_file in sorted(fac_dir.glob("*.yaml")):
            data = self.yaml.load(yaml_file)
            if data is None:
                continue
            try:
                faction = Faction(**data)
            except Exception as e:
                raise ImportError(f"Validation error in {yaml_file}: {e}") from e

            graph.add_node(
                faction.id,
                node_type="FACTION",
                name=faction.name,
                description=faction.description,
                goals=list(faction.goals),
            )
            self._all_node_ids.add(faction.id)

            # MEMBER_OF edges
            for member_id in faction.member_ids:
                if member_id in character_ids:
                    graph.add_edge(member_id, faction.id, edge_type="MEMBER_OF")

    def _import_timeline(
        self, graph: WorldGraph, character_ids: set[str], location_ids: set[str]
    ) -> None:
        """Import timeline.yaml events."""
        timeline_file = self.world_dir / "timeline.yaml"
        if not timeline_file.exists():
            return

        data = self.yaml.load(timeline_file)
        if not data or not isinstance(data, list):
            return

        for event_data in data:
            try:
                event = WorldEvent(**event_data)
            except Exception as e:
                raise ImportError(f"Validation error in timeline.yaml: {e}") from e

            graph.add_node(
                event.id,
                node_type="EVENT",
                type=event.type,
                description=event.description,
                timestamp=event.timestamp.isoformat(),
                consequences=list(event.consequences),
            )
            self._all_node_ids.add(event.id)

            # WITNESSED edges
            for participant_id in event.participant_ids:
                if participant_id in character_ids:
                    graph.add_edge(participant_id, event.id, edge_type="WITNESSED")

            # OCCURRED_AT edge
            if event.location_id and event.location_id in location_ids:
                graph.add_edge(event.id, event.location_id, edge_type="OCCURRED_AT")

    def _import_secrets(self, graph: WorldGraph, character_ids: set[str]) -> None:
        """Import secrets.yaml."""
        secrets_file = self.world_dir / "secrets.yaml"
        if not secrets_file.exists():
            return

        data = self.yaml.load(secrets_file)
        if not data or not isinstance(data, list):
            return

        for secret_data in data:
            try:
                secret = Secret(**secret_data)
            except Exception as e:
                raise ImportError(f"Validation error in secrets.yaml: {e}") from e

            graph.add_node(
                secret.id,
                node_type="SECRET",
                content=secret.content,
                visibility=secret.visibility,
            )
            self._all_node_ids.add(secret.id)

            # KNOWS edges
            for char_id in secret.known_by:
                if char_id in character_ids:
                    graph.add_edge(char_id, secret.id, edge_type="KNOWS")

    def _import_story_config(self, graph: WorldGraph) -> None:
        """Import story.yaml as narrative structure config."""
        story_file = self.world_dir / "story.yaml"
        if not story_file.exists():
            graph.metadata["story_config"] = StoryConfig().model_dump()
            return

        data = self.yaml.load(story_file)
        if data is None:
            graph.metadata["story_config"] = StoryConfig().model_dump()
            return

        structure = data.get("structure", {})
        config = StoryConfig(
            total_acts=structure.get("acts", 3),
            act_boundaries=[
                ActBoundary(**b) for b in structure.get("act_boundaries", [])
            ],
            themes=data.get("themes", []),
            foreshadowing=[
                ForeshadowSeed(**f) for f in data.get("foreshadowing", [])
            ],
            tensions=[
                TensionThread(**t) for t in data.get("tensions", [])
            ],
        )
        graph.metadata["story_config"] = config.model_dump()

        # Parse timeline config if present
        timeline_data = data.get("timeline")
        if timeline_data and isinstance(timeline_data, dict):
            graph.metadata["timeline_config"] = dict(timeline_data)
