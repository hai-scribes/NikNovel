"""Narrative structure models for storytelling craft."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class SceneType(str, Enum):
    """Types of scenes for pacing analysis."""

    ACTION = "action"
    DIALOGUE = "dialogue"
    INTROSPECTION = "introspection"
    REVELATION = "revelation"
    TRANSITION = "transition"


class ActPhase(str, Enum):
    """Phase within a story act."""

    SETUP = "setup"
    RISING_ACTION = "rising_action"
    CLIMAX = "climax"
    FALLING_ACTION = "falling_action"
    RESOLUTION = "resolution"


class ConflictType(str, Enum):
    """Types of narrative conflict."""

    MAN_VS_MAN = "man_vs_man"
    MAN_VS_SELF = "man_vs_self"
    MAN_VS_SOCIETY = "man_vs_society"
    MAN_VS_NATURE = "man_vs_nature"


class ForeshadowSeed(BaseModel):
    """A foreshadowing element planted by the author."""

    id: str
    description: str
    urgency: str = "low"


class TensionThread(BaseModel):
    """An ongoing tension/conflict thread."""

    id: str
    description: str
    conflict_type: ConflictType
    characters: list[str]
    intensity: float = 0.3


class ActBoundary(BaseModel):
    """Defines when an act ends and its narrative goal."""

    act: int
    ends_after_scene: int
    goal: str


class StoryConfig(BaseModel):
    """Human-authored story structure from story.yaml."""

    total_acts: int = 3
    act_boundaries: list[ActBoundary] = []
    themes: list[str] = []
    foreshadowing: list[ForeshadowSeed] = []
    tensions: list[TensionThread] = []


class NarrativeState(BaseModel):
    """Current narrative state, computed from config + scene count."""

    scene_count: int = 0
    current_act: int = 1
    current_phase: ActPhase = ActPhase.SETUP
    act_goal: str = ""
    recent_scene_types: list[SceneType] = []
