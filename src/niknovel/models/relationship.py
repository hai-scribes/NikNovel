"""Relationship entity model."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RelationshipType(str, Enum):
    """Types of relationships between characters."""

    KNOWS = "KNOWS"
    LOVES = "LOVES"
    HATES = "HATES"
    ALLIES = "ALLIES"
    RIVALS = "RIVALS"
    MENTORS = "MENTORS"
    SERVES = "SERVES"
    FEARS = "FEARS"


class Relationship(BaseModel):
    """A typed relationship between two characters."""

    id: str
    source_id: str
    target_id: str
    type: RelationshipType
    intensity: float = Field(ge=0.0, le=1.0)
    description: str = ""
