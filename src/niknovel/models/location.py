"""Location entity model."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Location(BaseModel):
    """A location in the story world."""

    id: str
    name: str
    description: str = ""
    region: str = ""
    connected_location_ids: list[str] = Field(default_factory=list)
    x: float = 0.0
    y: float = 0.0
    terrain: str = ""
    icon: str = ""
