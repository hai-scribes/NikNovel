"""World clock: tracks in-world time based on events."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from niknovel.events.store import EventStore
from niknovel.models.event_types import EventType, StoryEvent
from niknovel.models.timeline import (
    SceneDurationConfig,
    TimelineConfig,
    TimeOfDay,
    WorldTimeState,
)


# Map scene type strings to duration config field names
_SCENE_DURATION_FIELDS: dict[str, str] = {
    "action": "action_hours",
    "dialogue": "dialogue_hours",
    "introspection": "introspection_hours",
    "revelation": "revelation_hours",
    "transition": "transition_hours",
}


def _classify_time_of_day(hour: int) -> TimeOfDay:
    """Classify hour (0-23) into TimeOfDay."""
    if 5 <= hour < 7:
        return TimeOfDay.DAWN
    elif 7 <= hour < 12:
        return TimeOfDay.MORNING
    elif 12 <= hour < 17:
        return TimeOfDay.AFTERNOON
    elif 17 <= hour < 21:
        return TimeOfDay.EVENING
    else:
        return TimeOfDay.NIGHT


class WorldClock:
    """Core timeline engine. State is recomputed from events."""

    def __init__(self, config: TimelineConfig, event_store: EventStore) -> None:
        self.config = config
        self.event_store = event_store
        self._start_time = self._parse_start_time()

    def _parse_start_time(self) -> datetime:
        """Parse start_time from config, fallback to now."""
        if self.config.start_time:
            try:
                dt = datetime.fromisoformat(self.config.start_time.replace("Z", "+00:00"))
                return dt
            except ValueError:
                pass
        return datetime.now(tz=timezone.utc)

    def get_current_time(self) -> datetime:
        """Replay TIME_ADVANCED events to compute current time."""
        current = self._start_time
        for event in self.event_store.filter(event_type=EventType.TIME_ADVANCED):
            hours = float(str(event.data.get("hours", 0)))
            current = current + timedelta(hours=hours)
        return current

    def get_state(self) -> WorldTimeState:
        """Get current world time state."""
        current = self.get_current_time()
        elapsed = (current - self._start_time).total_seconds() / 3600.0
        story_day = int(elapsed // 24) + 1
        tod = _classify_time_of_day(current.hour)
        return WorldTimeState(
            current_time=current,
            time_of_day=tod,
            story_day=story_day,
            elapsed_hours=elapsed,
        )

    def advance_for_scene(self, scene_type: str) -> StoryEvent:
        """Advance clock by scene duration, append TIME_ADVANCED event."""
        durations = self.config.scene_durations
        field = _SCENE_DURATION_FIELDS.get(scene_type, "transition_hours")
        hours = getattr(durations, field, 4.0)
        return self._advance(hours, reason=f"scene:{scene_type}")

    def advance_for_travel(self, hours: float) -> StoryEvent:
        """Advance clock by travel hours, append TIME_ADVANCED event."""
        return self._advance(hours, reason="travel")

    def _advance(self, hours: float, reason: str) -> StoryEvent:
        """Advance clock by given hours."""
        event = StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.TIME_ADVANCED,
            data={"hours": hours, "reason": reason},
            timestamp=datetime.now(tz=timezone.utc),
        )
        self.event_store.append(event)
        return event

    def get_scene_duration(self, scene_type: str) -> float:
        """Get duration in hours for a scene type."""
        field = _SCENE_DURATION_FIELDS.get(scene_type, "transition_hours")
        return float(getattr(self.config.scene_durations, field, 4.0))

    def character_location_at(self, character_id: str, time: datetime) -> str | None:
        """Query: where was character at given time. Returns location_id or None."""
        location: str | None = None
        for event in self.event_store.read_all():
            char = event.data.get("character_id", "")
            if event.type == EventType.LOCATION_CHANGED and char == character_id:
                location = str(event.data.get("to_location", ""))
            elif event.type == EventType.TRAVEL_COMPLETED and char == character_id:
                location = str(event.data.get("destination", ""))
            if event.timestamp > time:
                break
        return location

    def is_character_traveling(self, character_id: str) -> bool:
        """Check if character is currently in transit."""
        traveling = False
        for event in self.event_store.read_all():
            char = event.data.get("character_id", "")
            if char != character_id:
                continue
            if event.type == EventType.TRAVEL_STARTED:
                traveling = True
            elif event.type == EventType.TRAVEL_COMPLETED:
                traveling = False
        return traveling
