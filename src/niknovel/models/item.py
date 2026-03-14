"""Item entity model."""
from __future__ import annotations

from pydantic import BaseModel


class Item(BaseModel):
    """An item in the story world."""

    id: str
    name: str
    description: str = ""
    owner_id: str = ""
    location_id: str = ""
