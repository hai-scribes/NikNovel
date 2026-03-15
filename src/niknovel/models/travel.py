"""Travel state models for waypoint-based movement."""
from __future__ import annotations

from pydantic import BaseModel, Field


class TravelDelay(BaseModel):
    """An en-route event that extended travel time."""

    reason: str
    extra_hours: float
    at_waypoint: str
    scene_id: str = ""


class TravelState(BaseModel):
    """Tracks segment-by-segment progress through waypoints."""

    character_id: str
    origin: str
    destination: str
    path: list[str]
    current_segment: int = 0
    segment_hours_remaining: float = 0.0
    segment_hours_total: float = 0.0
    total_hours_remaining: float = 0.0
    total_hours_original: float = 0.0
    delays: list[TravelDelay] = Field(default_factory=list)
