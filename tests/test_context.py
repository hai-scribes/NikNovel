"""Tests for Feature 4: Context Assembly."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph
from niknovel.models.event_types import EventType, StoryEvent

BASE_TS = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


def _build_test_graph() -> WorldGraph:
    """Build a test graph with characters, locations, secrets, events."""
    g = WorldGraph()
    g.metadata = {"name": "Testeros"}

    # Locations
    g.add_node("throne_room", node_type="LOCATION", name="Throne Room", description="The Iron Throne")
    g.add_node("winterfell", node_type="LOCATION", name="Winterfell", description="Stark castle")

    # Characters
    g.add_node("arya", node_type="CHARACTER", name="Arya Stark", traits=["brave"], emotional_state="determined")
    g.add_node("cersei", node_type="CHARACTER", name="Cersei Lannister", traits=["cunning"], emotional_state="scheming")
    g.add_node("jon", node_type="CHARACTER", name="Jon Snow", traits=["honorable"], emotional_state="brooding")

    # Relationships
    g.add_edge("arya", "jon", edge_type="ALLIES")
    g.add_edge("arya", "cersei", edge_type="HATES")

    # Locations
    g.add_edge("arya", "throne_room", edge_type="LOCATED_AT")
    g.add_edge("cersei", "throne_room", edge_type="LOCATED_AT")

    # Secrets
    g.add_node("secret_1", node_type="SECRET", content="Jon is a Targaryen")
    g.add_node("secret_2", node_type="SECRET", content="Cersei poisoned the king")
    g.add_edge("arya", "secret_1", edge_type="KNOWS")
    # arya does NOT know secret_2
    g.add_edge("cersei", "secret_2", edge_type="KNOWS")

    # Events in graph
    g.add_node("event_A", node_type="EVENT", description="Battle of Winterfell")
    g.add_node("event_B", node_type="EVENT", description="Secret poisoning")
    g.add_edge("arya", "event_A", edge_type="WITNESSED")
    # arya did NOT witness event_B
    g.add_edge("cersei", "event_B", edge_type="WITNESSED")

    return g


def _build_test_event_store(tmp_path: Path) -> EventStore:
    """Build a test event store with events for multiple characters."""
    store = EventStore(tmp_path / "events.jsonl")
    store.append(StoryEvent(
        id="evt-1", type=EventType.SCENE_OCCURRED, timestamp=BASE_TS,
        data={"location": "throne_room", "participant_ids": ["arya", "cersei"]},
    ))
    store.append(StoryEvent(
        id="evt-2", type=EventType.KNOWLEDGE_GAINED, timestamp=BASE_TS + timedelta(hours=1),
        data={"character": "arya", "fact": "Jon is a Targaryen"},
    ))
    store.append(StoryEvent(
        id="evt-3", type=EventType.SCENE_OCCURRED, timestamp=BASE_TS + timedelta(hours=2),
        data={"location": "winterfell", "participant_ids": ["jon"]},
    ))
    return store


# AC-1: Graph query returns entities within N hops
def test_graph_hop_query() -> None:
    from niknovel.engine.context import ContextAssembler

    graph = _build_test_graph()
    assembler = ContextAssembler(graph)

    entities = assembler.get_relevant_entities(
        character_id="arya", location_id="throne_room", max_hops=2
    )
    entity_ids = {e["id"] for e in entities}

    # arya, throne_room must be present
    assert "arya" in entity_ids
    assert "throne_room" in entity_ids
    # cersei is connected to arya within 2 hops (arya -> throne_room -> cersei)
    assert "cersei" in entity_ids


# AC-2: Event query returns recent history for relevant entities
def test_recent_events_for_entities(tmp_path: Path) -> None:
    from niknovel.engine.context import ContextAssembler

    graph = _build_test_graph()
    store = _build_test_event_store(tmp_path)
    assembler = ContextAssembler(graph, event_store=store)

    relevant_ids = {"arya", "cersei", "throne_room"}
    events = assembler.get_recent_events(relevant_ids, max_events=10)

    # evt-1 involves arya+cersei at throne_room, evt-2 involves arya
    # evt-3 involves jon at winterfell — NOT relevant
    event_ids = [e["id"] for e in events]
    assert "evt-1" in event_ids
    assert "evt-2" in event_ids
    assert "evt-3" not in event_ids


# AC-3: Knowledge filter excludes secrets POV character doesn't know
def test_knowledge_filter_secrets() -> None:
    from niknovel.engine.context import ContextAssembler

    graph = _build_test_graph()
    assembler = ContextAssembler(graph)

    context = assembler.assemble(
        pov_character_id="arya",
        location_id="throne_room",
        user_action="look around",
    )

    secret_contents = [s["content"] for s in context.known_secrets]
    assert "Jon is a Targaryen" in secret_contents
    assert "Cersei poisoned the king" not in secret_contents


# AC-4: Knowledge filter excludes events POV character didn't witness
def test_knowledge_filter_events() -> None:
    from niknovel.engine.context import ContextAssembler

    graph = _build_test_graph()
    assembler = ContextAssembler(graph)

    context = assembler.assemble(
        pov_character_id="arya",
        location_id="throne_room",
        user_action="look around",
    )

    event_descriptions = [e.get("description", "") for e in context.recent_events]
    assert "Battle of Winterfell" in event_descriptions
    assert "Secret poisoning" not in event_descriptions


# AC-5: Token budget trims context to fit
def test_token_budget_trimming() -> None:
    from niknovel.engine.context import ContextAssembler

    graph = _build_test_graph()
    # Add many extra entities to bloat the context
    for i in range(50):
        graph.add_node(f"npc_{i}", node_type="CHARACTER", name=f"NPC {i}", traits=[], emotional_state="idle")
        graph.add_edge("arya", f"npc_{i}", edge_type="KNOWS")

    assembler = ContextAssembler(graph, token_budget=500)

    context = assembler.assemble(
        pov_character_id="arya",
        location_id="throne_room",
        user_action="look around",
    )

    assert context.token_count <= 500
    # Present characters and location must never be trimmed
    char_ids = [c["id"] for c in context.present_characters]
    assert "arya" in char_ids
    assert context.location["id"] == "throne_room"


# AC-6: Structured prompt format
def test_structured_prompt_format() -> None:
    from niknovel.engine.context import ContextAssembler

    graph = _build_test_graph()
    assembler = ContextAssembler(graph)

    context = assembler.assemble(
        pov_character_id="arya",
        location_id="throne_room",
        user_action="confront Cersei",
    )

    prompt = context.to_prompt()

    # Must contain these sections
    assert "## World" in prompt
    assert "## Present Characters" in prompt
    assert "## Location" in prompt
    assert "## Recent Events" in prompt
    assert "## Known Secrets" in prompt
    assert "## Action" in prompt
    assert "confront Cersei" in prompt


# AC-7: Empty scene handled gracefully
def test_empty_scene_context() -> None:
    from niknovel.engine.context import ContextAssembler

    graph = WorldGraph()
    graph.metadata = {"name": "Empty World"}
    graph.add_node("solo", node_type="CHARACTER", name="Solo", traits=[], emotional_state="lonely")
    graph.add_node("cave", node_type="LOCATION", name="Cave", description="A dark cave")
    graph.add_edge("solo", "cave", edge_type="LOCATED_AT")

    assembler = ContextAssembler(graph)
    context = assembler.assemble(
        pov_character_id="solo",
        location_id="cave",
        user_action="explore",
    )

    assert len(context.present_characters) >= 1
    assert context.location["name"] == "Cave"
    assert isinstance(context.recent_events, list)  # present but possibly empty
    assert context.user_action == "explore"
