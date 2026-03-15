"""Event log types for the append-only event store."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict

from pydantic import BaseModel


class EventType(str, Enum):
    """Types of events in the story event log."""

    WORLD_CREATED = "world_created"
    CHARACTER_BORN = "character_born"
    SCENE_OCCURRED = "scene_occurred"
    RELATIONSHIP_CHANGED = "relationship_changed"
    KNOWLEDGE_GAINED = "knowledge_gained"
    LOCATION_CHANGED = "location_changed"
    ITEM_TRANSFERRED = "item_transferred"
    EMOTIONAL_CHANGE = "emotional_change"
    SCENE_CLASSIFIED = "scene_classified"
    TRAVEL_STARTED = "travel_started"
    TRAVEL_SEGMENT_COMPLETED = "travel_segment_completed"
    TRAVEL_DELAYED = "travel_delayed"
    TRAVEL_COMPLETED = "travel_completed"
    TIME_ADVANCED = "time_advanced"


class StoryEvent(BaseModel):
    """An immutable event in the story event log."""

    model_config = {"frozen": True}

    id: str
    type: EventType
    data: Dict[str, object]
    timestamp: datetime
