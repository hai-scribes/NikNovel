"""WorldEvent entity model."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class WorldEvent(BaseModel):
    """A historical or in-world event."""

    id: str
    type: str  # political, battle, ceremony, discovery, betrayal, natural
    description: str
    timestamp: datetime
    participant_ids: list[str] = Field(default_factory=list)
    location_id: str = ""
    consequences: list[str] = Field(default_factory=list)
