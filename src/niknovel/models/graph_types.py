"""Graph node and edge type enums."""
from __future__ import annotations

from enum import Enum


class NodeType(str, Enum):
    """Types of nodes in the knowledge graph."""

    CHARACTER = "CHARACTER"
    LOCATION = "LOCATION"
    FACTION = "FACTION"
    EVENT = "EVENT"
    ITEM = "ITEM"
    SECRET = "SECRET"


class EdgeType(str, Enum):
    """Types of edges in the knowledge graph."""

    KNOWS = "KNOWS"
    LOVES = "LOVES"
    HATES = "HATES"
    MEMBER_OF = "MEMBER_OF"
    LOCATED_AT = "LOCATED_AT"
    OWNS = "OWNS"
    WITNESSED = "WITNESSED"
    CONNECTED_TO = "CONNECTED_TO"
    ALLIES = "ALLIES"
    RIVALS = "RIVALS"
    MENTORS = "MENTORS"
    SERVES = "SERVES"
    FEARS = "FEARS"
    OCCURRED_AT = "OCCURRED_AT"
