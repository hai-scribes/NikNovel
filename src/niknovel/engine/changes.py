"""State change model."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StateChange(BaseModel):
    """A single state change extracted from generated prose."""

    type: str  # emotional_change, relationship_changed, knowledge_gained, location_changed, item_transferred, scene_occurred
    character_id: str
    data: dict[str, object]
    timestamp: datetime


class StateChangeList(BaseModel):
    """Container for a list of state changes (used for structured extraction)."""

    changes: list[dict[str, object]]
