"""Movement engine: waypoint-based travel through connected locations."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import networkx as nx
from pydantic import BaseModel

from niknovel.engine.timeline import WorldClock
from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph
from niknovel.models.event_types import EventType, StoryEvent
from niknovel.models.travel import TravelDelay, TravelState


class MovementError(Exception):
    """Raised when movement is impossible."""


class SegmentResult(BaseModel):
    """Result of advancing one travel segment."""

    arrived_at_waypoint: str
    continuing: bool
    next_segment_hours: float = 0.0
    terrain: str = ""


class TravelContext(BaseModel):
    """Context for AI prompt about a traveling character."""

    origin: str
    destination: str
    current_from: str
    current_to: str
    segment_number: int
    total_segments: int
    terrain: str
    hours_remaining_segment: float
    hours_remaining_total: float
    waypoints_ahead: list[str]
    delays: list[TravelDelay]


class MovementEngine:
    """Waypoint-based movement through connected locations."""

    def __init__(
        self,
        graph: WorldGraph,
        event_store: EventStore,
        world_clock: WorldClock,
    ) -> None:
        self.graph = graph
        self.event_store = event_store
        self.world_clock = world_clock
        self._active_travel: dict[str, TravelState] = {}

    def find_path(self, from_loc: str, to_loc: str) -> list[str]:
        """Find shortest path through location subgraph."""
        loc_sub = self.graph.location_subgraph()
        if from_loc not in loc_sub or to_loc not in loc_sub:
            raise MovementError(
                f"Cannot find path: {'origin' if from_loc not in loc_sub else 'destination'} "
                f"not in location graph"
            )
        try:
            path: list[str] = nx.shortest_path(loc_sub, from_loc, to_loc)
            return path
        except nx.NetworkXNoPath:
            raise MovementError(
                f"No path from '{from_loc}' to '{to_loc}'"
            )

    def compute_segment_hours(self, loc_a: str, loc_b: str) -> float:
        """Hours for one segment from edge weight."""
        return self.graph.get_connection_weight(loc_a, loc_b, "travel_hours")

    def compute_total_hours(self, path: list[str]) -> float:
        """Sum of all segment hours."""
        total = 0.0
        for i in range(len(path) - 1):
            total += self.compute_segment_hours(path[i], path[i + 1])
        return total

    def start_travel(self, character_id: str, destination: str) -> TravelState:
        """Begin travel: find path, compute hours, emit event, return state."""
        # Find current location
        current_loc = self._get_character_location(character_id)
        if current_loc is None:
            raise MovementError(f"Character '{character_id}' has no location")

        if current_loc == destination:
            raise MovementError(f"Character '{character_id}' is already at '{destination}'")

        path = self.find_path(current_loc, destination)
        total_hours = self.compute_total_hours(path)
        first_segment_hours = self.compute_segment_hours(path[0], path[1])

        state = TravelState(
            character_id=character_id,
            origin=current_loc,
            destination=destination,
            path=path,
            current_segment=0,
            segment_hours_remaining=first_segment_hours,
            segment_hours_total=first_segment_hours,
            total_hours_remaining=total_hours,
            total_hours_original=total_hours,
        )

        self._active_travel[character_id] = state

        # Emit TRAVEL_STARTED event
        event = StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.TRAVEL_STARTED,
            data={
                "character_id": character_id,
                "origin": current_loc,
                "destination": destination,
                "path": path,
                "total_hours": total_hours,
            },
            timestamp=datetime.now(tz=timezone.utc),
        )
        self.event_store.append(event)

        return state

    def advance_segment(self, character_id: str) -> SegmentResult:
        """Advance one segment. Called after each travel scene."""
        state = self._active_travel.get(character_id)
        if state is None:
            raise MovementError(f"Character '{character_id}' is not traveling")

        # Advance clock by segment hours
        self.world_clock.advance_for_travel(state.segment_hours_remaining)

        # Update total remaining
        state.total_hours_remaining -= state.segment_hours_remaining

        seg = state.current_segment
        arrived_at = state.path[seg + 1]

        # Emit TRAVEL_SEGMENT_COMPLETED
        event = StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.TRAVEL_SEGMENT_COMPLETED,
            data={
                "character_id": character_id,
                "arrived_at": arrived_at,
                "segment": seg,
            },
            timestamp=datetime.now(tz=timezone.utc),
        )
        self.event_store.append(event)

        # Check if more segments
        if seg + 1 < len(state.path) - 1:
            # Move to next segment
            state.current_segment = seg + 1
            next_hours = self.compute_segment_hours(
                state.path[seg + 1], state.path[seg + 2]
            )
            state.segment_hours_remaining = next_hours
            state.segment_hours_total = next_hours

            terrain = self._get_segment_terrain(state.path[seg + 1], state.path[seg + 2])
            return SegmentResult(
                arrived_at_waypoint=arrived_at,
                continuing=True,
                next_segment_hours=next_hours,
                terrain=terrain,
            )
        else:
            # Final destination reached
            self.complete_travel(character_id)
            return SegmentResult(
                arrived_at_waypoint=arrived_at,
                continuing=False,
            )

    def add_delay(
        self, character_id: str, reason: str, extra_hours: float, scene_id: str = ""
    ) -> TravelDelay:
        """En-route event extends travel."""
        state = self._active_travel.get(character_id)
        if state is None:
            raise MovementError(f"Character '{character_id}' is not traveling")

        seg = state.current_segment
        at_waypoint = state.path[seg + 1] if seg + 1 < len(state.path) else state.path[seg]

        delay = TravelDelay(
            reason=reason,
            extra_hours=extra_hours,
            at_waypoint=at_waypoint,
            scene_id=scene_id,
        )
        state.delays.append(delay)
        state.segment_hours_remaining += extra_hours
        state.total_hours_remaining += extra_hours

        # Emit TRAVEL_DELAYED event
        event = StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.TRAVEL_DELAYED,
            data={
                "character_id": character_id,
                "reason": reason,
                "extra_hours": extra_hours,
                "at_waypoint": at_waypoint,
            },
            timestamp=datetime.now(tz=timezone.utc),
        )
        self.event_store.append(event)

        return delay

    def complete_travel(self, character_id: str) -> None:
        """Complete travel: update graph, emit event, clear state."""
        state = self._active_travel.get(character_id)
        if state is None:
            raise MovementError(f"Character '{character_id}' is not traveling")

        destination = state.destination

        # Update LOCATED_AT edge
        for _, target, data in list(self.graph.graph.out_edges(character_id, data=True)):
            if data.get("edge_type") == "LOCATED_AT":
                self.graph.graph.remove_edge(character_id, target)
                break
        self.graph.add_edge(character_id, destination, edge_type="LOCATED_AT")

        # Emit TRAVEL_COMPLETED event
        event = StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.TRAVEL_COMPLETED,
            data={
                "character_id": character_id,
                "origin": state.origin,
                "destination": destination,
                "total_hours": state.total_hours_original,
                "delays": [d.model_dump() for d in state.delays],
            },
            timestamp=datetime.now(tz=timezone.utc),
        )
        self.event_store.append(event)

        del self._active_travel[character_id]

    def get_travel_context(self, character_id: str) -> TravelContext | None:
        """Build travel context for AI prompt."""
        state = self._active_travel.get(character_id)
        if state is None:
            return None

        seg = state.current_segment
        current_from = state.path[seg]
        current_to = state.path[seg + 1] if seg + 1 < len(state.path) else state.path[seg]
        terrain = self._get_segment_terrain(current_from, current_to)
        waypoints_ahead = state.path[seg + 2:] if seg + 2 < len(state.path) else []

        return TravelContext(
            origin=state.origin,
            destination=state.destination,
            current_from=current_from,
            current_to=current_to,
            segment_number=seg + 1,
            total_segments=len(state.path) - 1,
            terrain=terrain,
            hours_remaining_segment=state.segment_hours_remaining,
            hours_remaining_total=state.total_hours_remaining,
            waypoints_ahead=waypoints_ahead,
            delays=list(state.delays),
        )

    def characters_in_transit(self) -> list[TravelState]:
        """Return all active travel states."""
        return list(self._active_travel.values())

    def interpolate_position(self, character_id: str) -> tuple[float, float]:
        """Interpolated x,y between current waypoints based on progress."""
        state = self._active_travel.get(character_id)
        if state is None:
            # Return character's location coordinates
            loc = self._get_character_location(character_id)
            if loc:
                node = self.graph.get_node(loc)
                if node:
                    return (float(str(node.get("x", 0))), float(str(node.get("y", 0))))
            return (0.0, 0.0)

        seg = state.current_segment
        from_loc = state.path[seg]
        to_loc = state.path[seg + 1] if seg + 1 < len(state.path) else state.path[seg]

        from_node = self.graph.get_node(from_loc) or {}
        to_node = self.graph.get_node(to_loc) or {}

        x1, y1 = float(str(from_node.get("x", 0))), float(str(from_node.get("y", 0)))
        x2, y2 = float(str(to_node.get("x", 0))), float(str(to_node.get("y", 0)))

        # Progress: 0 = at from, 1 = at to
        if state.segment_hours_total > 0:
            progress = 1.0 - (state.segment_hours_remaining / state.segment_hours_total)
            progress = max(0.0, min(1.0, progress))
        else:
            progress = 0.0

        x = x1 + (x2 - x1) * progress
        y = y1 + (y2 - y1) * progress
        return (x, y)

    def _get_character_location(self, character_id: str) -> str | None:
        """Get character's current location from LOCATED_AT edge."""
        for _, target, data in self.graph.graph.out_edges(character_id, data=True):
            if data.get("edge_type") == "LOCATED_AT":
                return str(target)
        return None

    def _get_segment_terrain(self, loc_a: str, loc_b: str) -> str:
        """Get terrain for a segment from edge data."""
        if self.graph.graph.has_edge(loc_a, loc_b):
            return str(self.graph.graph.edges[loc_a, loc_b].get("terrain", ""))
        if self.graph.graph.has_edge(loc_b, loc_a):
            return str(self.graph.graph.edges[loc_b, loc_a].get("terrain", ""))
        return ""
