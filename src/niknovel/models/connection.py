"""Connection model for location-to-location routes."""
from __future__ import annotations

from pydantic import BaseModel


class Connection(BaseModel):
    """A connection between two locations."""

    from_location: str
    to_location: str
    distance: float = 1.0
    travel_hours: float = 24.0
    terrain: str = ""
    bidirectional: bool = True
