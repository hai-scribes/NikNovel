"""Character entity model."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class Character(BaseModel):
    """A character in the story world."""

    id: str
    name: str
    traits: list[str] = Field(default_factory=list)
    emotional_state: str = ""
    location_id: str = ""
    backstory: str = ""
    goals: list[str] = Field(default_factory=list)
    voice_style: str = ""
    travel_state: Optional["TravelStateRef"] = None


class TravelStateRef(BaseModel):
    """Lightweight reference to active travel (full state in MovementEngine)."""

    destination: str
    path: list[str] = Field(default_factory=list)
