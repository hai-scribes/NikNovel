"""Tests for Feature 1: Data Models & Graph Schema."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest


# AC-1: Character model validates required fields
def test_character_model_validates() -> None:
    from niknovel.models.character import Character

    data = {
        "id": "arya-stark",
        "name": "Arya Stark",
        "traits": ["brave", "resourceful", "vengeful"],
        "emotional_state": "determined",
        "location_id": "winterfell",
        "backstory": "Youngest daughter of Ned Stark",
        "goals": ["avenge her family"],
        "voice_style": "terse and direct",
    }
    char = Character(**data)
    assert char.name == "Arya Stark"
    assert char.id == "arya-stark"
    assert char.traits == ["brave", "resourceful", "vengeful"]
    assert char.emotional_state == "determined"
    assert char.location_id == "winterfell"
    assert char.goals == ["avenge her family"]
    assert char.voice_style == "terse and direct"


# AC-2: Location model with connections
def test_location_model_validates() -> None:
    from niknovel.models.location import Location

    data = {
        "id": "winterfell",
        "name": "Winterfell",
        "description": "Ancestral seat of House Stark",
        "region": "The North",
        "connected_location_ids": ["kings-road", "wolfswood"],
    }
    loc = Location(**data)
    assert loc.name == "Winterfell"
    assert loc.connected_location_ids == ["kings-road", "wolfswood"]
    assert isinstance(loc.connected_location_ids, list)
    assert all(isinstance(x, str) for x in loc.connected_location_ids)


# AC-3: Faction model with members
def test_faction_model_validates() -> None:
    from niknovel.models.faction import Faction

    data = {
        "id": "house-stark",
        "name": "House Stark",
        "description": "Wardens of the North",
        "member_ids": ["arya-stark", "jon-snow", "sansa-stark"],
        "goals": ["protect the North"],
    }
    faction = Faction(**data)
    assert faction.name == "House Stark"
    assert faction.member_ids == ["arya-stark", "jon-snow", "sansa-stark"]
    assert isinstance(faction.member_ids, list)
    assert all(isinstance(x, str) for x in faction.member_ids)


# AC-4: WorldEvent model with participants and consequences
def test_world_event_model_validates() -> None:
    from niknovel.models.event import WorldEvent

    ts = datetime(2024, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    data = {
        "id": "red-wedding",
        "type": "betrayal",
        "description": "The Freys betrayed the Starks at a wedding feast",
        "timestamp": ts,
        "participant_ids": ["robb-stark", "walder-frey"],
        "location_id": "the-twins",
        "consequences": ["Robb Stark killed", "Stark power broken"],
    }
    event = WorldEvent(**data)
    assert event.type == "betrayal"
    assert event.description == "The Freys betrayed the Starks at a wedding feast"
    assert event.timestamp == ts
    assert isinstance(event.timestamp, datetime)
    assert event.participant_ids == ["robb-stark", "walder-frey"]
    assert event.consequences == ["Robb Stark killed", "Stark power broken"]


# AC-5: Secret model with knowledge tracking
def test_secret_model_validates() -> None:
    from niknovel.models.secret import Secret

    data = {
        "id": "cersei-poison",
        "content": "Cersei poisoned the king's wine",
        "known_by": ["cersei", "jaime"],
        "visibility": "hidden",
    }
    secret = Secret(**data)
    assert secret.content == "Cersei poisoned the king's wine"
    assert secret.known_by == {"cersei", "jaime"}
    assert isinstance(secret.known_by, set)
    assert secret.visibility == "hidden"


# AC-6: Relationship model with typed edges
def test_relationship_model_validates() -> None:
    from niknovel.models.relationship import Relationship, RelationshipType

    data = {
        "id": "arya-cersei-hate",
        "source_id": "arya-stark",
        "target_id": "cersei-lannister",
        "type": "HATES",
        "intensity": 0.9,
        "description": "Arya despises Cersei for her role in her family's downfall",
    }
    rel = Relationship(**data)
    assert rel.source_id == "arya-stark"
    assert rel.target_id == "cersei-lannister"
    assert rel.type == RelationshipType.HATES
    assert rel.intensity == 0.9
    assert 0.0 <= rel.intensity <= 1.0


# AC-7: Item model
def test_item_model_validates() -> None:
    from niknovel.models.item import Item

    data = {
        "id": "needle",
        "name": "Needle",
        "description": "A slender sword made for Arya",
        "owner_id": "arya-stark",
        "location_id": "winterfell",
    }
    item = Item(**data)
    assert item.name == "Needle"
    assert item.owner_id == "arya-stark"
    assert item.location_id == "winterfell"


# AC-8: Graph node/edge type enums
def test_graph_type_enums() -> None:
    from niknovel.models.graph_types import EdgeType, NodeType

    # NodeType must include these values
    assert NodeType.CHARACTER.value == "CHARACTER"
    assert NodeType.LOCATION.value == "LOCATION"
    assert NodeType.FACTION.value == "FACTION"
    assert NodeType.EVENT.value == "EVENT"
    assert NodeType.ITEM.value == "ITEM"
    assert NodeType.SECRET.value == "SECRET"

    # EdgeType must include these values
    assert EdgeType.KNOWS.value == "KNOWS"
    assert EdgeType.LOVES.value == "LOVES"
    assert EdgeType.HATES.value == "HATES"
    assert EdgeType.MEMBER_OF.value == "MEMBER_OF"
    assert EdgeType.LOCATED_AT.value == "LOCATED_AT"
    assert EdgeType.OWNS.value == "OWNS"
    assert EdgeType.WITNESSED.value == "WITNESSED"


# AC-9: Event log event types
def test_event_types() -> None:
    from niknovel.models.event_types import EventType, StoryEvent

    ts = datetime(2024, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    event = StoryEvent(
        id="evt-001",
        type=EventType.SCENE_OCCURRED,
        data={"location": "throne_room", "participants": ["arya", "cersei"]},
        timestamp=ts,
    )
    assert event.type == EventType.SCENE_OCCURRED
    assert event.data["location"] == "throne_room"
    assert event.timestamp == ts

    # EventType must include all required values
    assert EventType.WORLD_CREATED.value == "world_created"
    assert EventType.CHARACTER_BORN.value == "character_born"
    assert EventType.SCENE_OCCURRED.value == "scene_occurred"
    assert EventType.RELATIONSHIP_CHANGED.value == "relationship_changed"
    assert EventType.KNOWLEDGE_GAINED.value == "knowledge_gained"
    assert EventType.LOCATION_CHANGED.value == "location_changed"
    assert EventType.ITEM_TRANSFERRED.value == "item_transferred"

    # StoryEvent must be frozen (immutable)
    with pytest.raises(Exception):
        event.type = EventType.WORLD_CREATED  # type: ignore[misc]


# AC-10: Round-trip serialization (JSON)
def test_roundtrip_serialization() -> None:
    from niknovel.models.character import Character
    from niknovel.models.event_types import EventType, StoryEvent
    from niknovel.models.location import Location
    from niknovel.models.relationship import Relationship
    from niknovel.models.secret import Secret

    # Character round-trip
    char = Character(
        id="arya",
        name="Arya Stark",
        traits=["brave"],
        emotional_state="calm",
        location_id="winterfell",
        backstory="",
        goals=[],
        voice_style="direct",
    )
    char_json = char.model_dump_json()
    char_back = Character.model_validate_json(char_json)
    assert char_back == char

    # Location round-trip
    loc = Location(
        id="winterfell",
        name="Winterfell",
        description="Castle",
        region="North",
        connected_location_ids=["kings-road"],
    )
    loc_json = loc.model_dump_json()
    loc_back = Location.model_validate_json(loc_json)
    assert loc_back == loc

    # Secret round-trip (set serialization)
    secret = Secret(
        id="s1",
        content="A secret",
        known_by={"arya", "jon"},
        visibility="hidden",
    )
    secret_json = secret.model_dump_json()
    secret_back = Secret.model_validate_json(secret_json)
    assert secret_back == secret

    # Relationship round-trip
    rel = Relationship(
        id="r1",
        source_id="arya",
        target_id="jon",
        type="KNOWS",
        intensity=0.8,
        description="siblings",
    )
    rel_json = rel.model_dump_json()
    rel_back = Relationship.model_validate_json(rel_json)
    assert rel_back == rel

    # StoryEvent round-trip
    ts = datetime(2024, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    evt = StoryEvent(
        id="e1",
        type=EventType.SCENE_OCCURRED,
        data={"key": "value"},
        timestamp=ts,
    )
    evt_json = evt.model_dump_json()
    evt_back = StoryEvent.model_validate_json(evt_json)
    assert evt_back == evt
