"""Timeline models for world clock."""
from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class TimeOfDay(str, Enum):
    """Time-of-day classification."""

    DAWN = "dawn"
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    NIGHT = "night"


class SceneDurationConfig(BaseModel):
    """Duration in hours for each scene type."""

    action_hours: float = 0.5
    dialogue_hours: float = 1.0
    introspection_hours: float = 0.5
    revelation_hours: float = 1.0
    transition_hours: float = 4.0


class TimelineConfig(BaseModel):
    """Timeline configuration from story.yaml."""

    start_time: str = ""
    scene_durations: SceneDurationConfig = Field(default_factory=SceneDurationConfig)
    default_travel_hours: float = 24.0


class WorldTimeState(BaseModel):
    """Current world time state."""

    current_time: datetime
    time_of_day: TimeOfDay
    story_day: int
    elapsed_hours: float
