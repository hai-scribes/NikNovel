"""Append-only event store backed by JSONL file."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional

from niknovel.models.event_types import EventType, StoryEvent


class EventStore:
    """Append-only event store persisted as JSONL."""

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path

    def append(self, event: StoryEvent) -> None:
        """Append an event to the log."""
        with open(self.file_path, "a") as f:
            f.write(event.model_dump_json() + "\n")

    def read_all(self) -> Iterator[StoryEvent]:
        """Stream all events in insertion order."""
        if not self.file_path.exists():
            return
        with open(self.file_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    yield StoryEvent.model_validate_json(line)

    def filter(
        self,
        character: Optional[str] = None,
        location: Optional[str] = None,
        event_type: Optional[EventType] = None,
        time_from: Optional[datetime] = None,
        time_to: Optional[datetime] = None,
    ) -> Iterator[StoryEvent]:
        """Filter events by various criteria."""
        for event in self.read_all():
            if event_type is not None and event.type != event_type:
                continue
            if time_from is not None and event.timestamp < time_from:
                continue
            if time_to is not None and event.timestamp > time_to:
                continue
            if character is not None and not self._event_involves_character(event, character):
                continue
            if location is not None and not self._event_at_location(event, location):
                continue
            yield event

    @property
    def event_count(self) -> int:
        """Count events without loading all into memory."""
        if not self.file_path.exists():
            return 0
        count = 0
        with open(self.file_path) as f:
            for line in f:
                if line.strip():
                    count += 1
        return count

    def create_snapshot(self, snapshot_path: Path) -> None:
        """Create a snapshot of all events for fast reload."""
        events = list(self.read_all())
        snapshot_data = {
            "event_count": len(events),
            "events": [json.loads(e.model_dump_json()) for e in events],
            "created_at": datetime.utcnow().isoformat(),
        }
        with open(snapshot_path, "w") as f:
            json.dump(snapshot_data, f)

    @staticmethod
    def _event_involves_character(event: StoryEvent, character_id: str) -> bool:
        """Check if an event involves a specific character."""
        data = event.data
        # Check participant_ids
        participants = data.get("participant_ids")
        if isinstance(participants, list) and character_id in participants:
            return True
        # Check character field directly
        if data.get("character") == character_id:
            return True
        return False

    @staticmethod
    def _event_at_location(event: StoryEvent, location_id: str) -> bool:
        """Check if an event is at a specific location."""
        return event.data.get("location") == location_id
