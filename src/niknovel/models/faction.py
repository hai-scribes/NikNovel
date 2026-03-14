"""Faction entity model."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Faction(BaseModel):
    """A faction or organization in the story world."""

    id: str
    name: str
    description: str = ""
    member_ids: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)
