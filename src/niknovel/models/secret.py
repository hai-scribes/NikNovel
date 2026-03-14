"""Secret entity model."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Secret(BaseModel):
    """A secret known by specific characters."""

    id: str
    content: str
    known_by: set[str] = Field(default_factory=set)
    visibility: str = "hidden"  # hidden, rumor, public
