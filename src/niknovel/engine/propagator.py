"""State propagator: extract changes from prose, validate, apply to graph and event log."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Optional

from niknovel.engine.changes import StateChange, StateChangeList
from niknovel.engine.provider import AIProvider
from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph
from niknovel.models.event_types import EventType, StoryEvent


class PropagationError(Exception):
    """Raised when state propagation fails validation."""


# Map change types to event types
_CHANGE_TO_EVENT: dict[str, EventType] = {
    "emotional_change": EventType.EMOTIONAL_CHANGE,
    "relationship_changed": EventType.RELATIONSHIP_CHANGED,
    "knowledge_gained": EventType.KNOWLEDGE_GAINED,
    "location_changed": EventType.LOCATION_CHANGED,
    "item_transferred": EventType.ITEM_TRANSFERRED,
    "scene_occurred": EventType.SCENE_OCCURRED,
    "travel_delayed": EventType.TRAVEL_DELAYED,
}


class StatePropagator:
    """Extracts state changes from prose and propagates them to graph + event log."""

    def __init__(self, provider: AIProvider) -> None:
        self.provider = provider

    def extract_changes(self, prose: str) -> list[StateChange]:
        """Extract state changes from generated prose using AI."""
        system = (
            "You are a story analysis engine. Extract all state changes from the prose. "
            "Return a JSON object with a 'changes' array. Each change has: "
            "type (emotional_change, relationship_changed, knowledge_gained, "
            "location_changed, item_transferred, scene_occurred), "
            "character_id, data (dict with change details), timestamp (ISO format)."
        )
        result = self.provider.extract_structured(
            system=system,
            prompt=prose,
            schema=StateChangeList,
        )

        changes = []
        for change_dict in result.changes:
            change = StateChange.model_validate(change_dict)
            changes.append(change)
        return changes

    def propagate(
        self,
        changes: list[StateChange],
        graph: WorldGraph,
        event_store: EventStore,
    ) -> None:
        """Validate and apply changes atomically (all or nothing)."""
        # Phase 1: Validate ALL changes first
        for change in changes:
            self._validate_change(change, graph)

        # Phase 2: Save graph state for rollback
        graph_backup = copy.deepcopy(graph.graph)
        event_count_before = event_store.event_count

        try:
            # Phase 3: Append events
            events = self._changes_to_events(changes)
            for event in events:
                event_store.append(event)

            # Phase 4: Update graph
            for change in changes:
                self._apply_to_graph(change, graph)

        except Exception:
            # Rollback graph
            graph.graph = graph_backup
            # Rollback events (truncate file to previous state)
            self._rollback_events(event_store, event_count_before)
            raise

    def _validate_change(self, change: StateChange, graph: WorldGraph) -> None:
        """Validate a change against the graph."""
        if not graph.has_node(change.character_id):
            raise PropagationError(
                f"Character '{change.character_id}' not found in graph"
            )

        if change.type == "relationship_changed":
            target = change.data.get("target_id", "")
            if target and not graph.has_node(str(target)):
                raise PropagationError(
                    f"Relationship target '{target}' not found in graph"
                )

        if change.type == "knowledge_gained":
            secret_id = change.data.get("secret_id", "")
            if secret_id and not graph.has_node(str(secret_id)):
                raise PropagationError(
                    f"Secret '{secret_id}' not found in graph"
                )

        if change.type == "location_changed":
            to_loc = change.data.get("to_location", "")
            if to_loc and not graph.has_node(str(to_loc)):
                raise PropagationError(
                    f"Location '{to_loc}' not found in graph"
                )
            # Verify path exists via CONNECTED_TO edges (only if connections exist)
            from_loc = change.data.get("from_location", "")
            if from_loc and to_loc:
                from_str = str(from_loc)
                to_str = str(to_loc)
                if from_str != to_str:
                    loc_sub = graph.location_subgraph()
                    # Only enforce connectivity if the world has explicit connections
                    if loc_sub.number_of_edges() > 0 and from_str in loc_sub and to_str in loc_sub:
                        import networkx as nx
                        if not nx.has_path(loc_sub, from_str, to_str):
                            raise PropagationError(
                                f"No path from '{from_str}' to '{to_str}' in location graph"
                            )

    def _changes_to_events(self, changes: list[StateChange]) -> list[StoryEvent]:
        """Convert state changes to story events."""
        events = []
        for i, change in enumerate(changes):
            event_type = _CHANGE_TO_EVENT.get(change.type, EventType.SCENE_OCCURRED)
            event = StoryEvent(
                id=f"prop-{change.timestamp.isoformat()}-{i}",
                type=event_type,
                data={
                    "character_id": change.character_id,
                    "change_type": change.type,
                    **{k: v for k, v in change.data.items()},
                },
                timestamp=change.timestamp,
            )
            events.append(event)
        return events

    def _apply_to_graph(self, change: StateChange, graph: WorldGraph) -> None:
        """Apply a single change to the graph."""
        if change.type == "emotional_change":
            new_state = change.data.get("emotional_state", "")
            graph.graph.nodes[change.character_id]["emotional_state"] = new_state

        elif change.type == "relationship_changed":
            target = str(change.data.get("target_id", ""))
            rel_type = str(change.data.get("relationship_type", "KNOWS"))
            raw_intensity = change.data.get("intensity", 0.5)
            intensity = float(str(raw_intensity))
            # Remove existing edge if present
            if graph.graph.has_edge(change.character_id, target):
                graph.graph.remove_edge(change.character_id, target)
            graph.add_edge(change.character_id, target, edge_type=rel_type, intensity=intensity)

        elif change.type == "knowledge_gained":
            secret_id = str(change.data.get("secret_id", ""))
            if not graph.graph.has_edge(change.character_id, secret_id):
                graph.add_edge(change.character_id, secret_id, edge_type="KNOWS")

        elif change.type == "location_changed":
            from_loc = str(change.data.get("from_location", ""))
            to_loc = str(change.data.get("to_location", ""))
            # Remove old LOCATED_AT edge
            if from_loc and graph.graph.has_edge(change.character_id, from_loc):
                edge_data = graph.graph.edges[change.character_id, from_loc]
                if edge_data.get("edge_type") == "LOCATED_AT":
                    graph.graph.remove_edge(change.character_id, from_loc)
            # Add new LOCATED_AT edge
            if to_loc:
                graph.add_edge(change.character_id, to_loc, edge_type="LOCATED_AT")

    def _rollback_events(self, event_store: EventStore, count_before: int) -> None:
        """Rollback event store to previous state by truncating the file."""
        if not event_store.file_path.exists():
            return
        # Re-read only the first count_before lines
        with open(event_store.file_path) as f:
            lines = f.readlines()
        with open(event_store.file_path, "w") as f:
            f.writelines(lines[:count_before])
