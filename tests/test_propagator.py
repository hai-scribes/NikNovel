"""Tests for Feature 6: State Propagator."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph

BASE_TS = datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


def _build_graph() -> WorldGraph:
    g = WorldGraph()
    g.add_node("arya", node_type="CHARACTER", name="Arya Stark", emotional_state="calm")
    g.add_node("cersei", node_type="CHARACTER", name="Cersei Lannister", emotional_state="scheming")
    g.add_node("throne_room", node_type="LOCATION", name="Throne Room")
    g.add_node("corridor", node_type="LOCATION", name="Corridor")
    g.add_node("secret_poison", node_type="SECRET", content="Cersei poisoned the king")
    g.add_edge("arya", "throne_room", edge_type="LOCATED_AT")
    g.add_edge("cersei", "secret_poison", edge_type="KNOWS")
    return g


# AC-1: Extract state changes from prose via AI
def test_extract_state_changes() -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.mock import MockProvider
    from niknovel.engine.propagator import StatePropagator

    canned_changes = [
        {"type": "emotional_change", "character_id": "arya", "data": {"emotional_state": "furious"}, "timestamp": BASE_TS.isoformat()},
        {"type": "relationship_changed", "character_id": "arya", "data": {"target_id": "cersei", "relationship_type": "HATES", "intensity": 0.9}, "timestamp": BASE_TS.isoformat()},
        {"type": "knowledge_gained", "character_id": "arya", "data": {"secret_id": "secret_poison"}, "timestamp": BASE_TS.isoformat()},
    ]
    provider = MockProvider(canned_structured={"changes": canned_changes})
    propagator = StatePropagator(provider)

    changes = propagator.extract_changes("Arya confronted Cersei and discovered her secret.")
    assert len(changes) == 3
    assert changes[0].type == "emotional_change"
    assert changes[1].type == "relationship_changed"
    assert changes[2].type == "knowledge_gained"


# AC-2: State changes become events in the log
def test_changes_to_events(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()
    propagator = StatePropagator.__new__(StatePropagator)

    changes = [
        StateChange(type="emotional_change", character_id="arya", data={"emotional_state": "furious"}, timestamp=BASE_TS),
        StateChange(type="relationship_changed", character_id="arya", data={"target_id": "cersei", "relationship_type": "HATES", "intensity": 0.9}, timestamp=BASE_TS),
    ]

    propagator.propagate(changes, graph, store)

    events = list(store.read_all())
    assert len(events) == 2
    assert events[0].type.value == "emotional_change"
    assert events[1].type.value == "relationship_changed"


# AC-3: Graph updated from relationship changes
def test_graph_update_relationship(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()
    propagator = StatePropagator.__new__(StatePropagator)

    changes = [
        StateChange(type="relationship_changed", character_id="arya",
                    data={"target_id": "cersei", "relationship_type": "HATES", "intensity": 0.9},
                    timestamp=BASE_TS),
    ]
    propagator.propagate(changes, graph, store)

    assert graph.graph.has_edge("arya", "cersei")
    edge = graph.graph.edges["arya", "cersei"]
    assert edge["edge_type"] == "HATES"
    assert edge["intensity"] == 0.9


# AC-4: Knowledge gained creates KNOWS edge
def test_graph_update_knowledge(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()
    propagator = StatePropagator.__new__(StatePropagator)

    # arya does not know secret_poison initially
    assert not graph.graph.has_edge("arya", "secret_poison")

    changes = [
        StateChange(type="knowledge_gained", character_id="arya",
                    data={"secret_id": "secret_poison"}, timestamp=BASE_TS),
    ]
    propagator.propagate(changes, graph, store)

    assert graph.graph.has_edge("arya", "secret_poison")
    assert graph.graph.edges["arya", "secret_poison"]["edge_type"] == "KNOWS"


# AC-5: Character emotional state updated
def test_graph_update_emotion(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()
    assert graph.graph.nodes["arya"]["emotional_state"] == "calm"

    propagator = StatePropagator.__new__(StatePropagator)
    changes = [
        StateChange(type="emotional_change", character_id="arya",
                    data={"emotional_state": "furious"}, timestamp=BASE_TS),
    ]
    propagator.propagate(changes, graph, store)

    assert graph.graph.nodes["arya"]["emotional_state"] == "furious"


# AC-6: Location change moves character
def test_graph_update_location(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()

    assert graph.graph.has_edge("arya", "throne_room")

    propagator = StatePropagator.__new__(StatePropagator)
    changes = [
        StateChange(type="location_changed", character_id="arya",
                    data={"from_location": "throne_room", "to_location": "corridor"},
                    timestamp=BASE_TS),
    ]
    propagator.propagate(changes, graph, store)

    assert not graph.graph.has_edge("arya", "throne_room")
    assert graph.graph.has_edge("arya", "corridor")
    assert graph.graph.edges["arya", "corridor"]["edge_type"] == "LOCATED_AT"


# AC-7: Validation rejects invalid changes
def test_validation_rejects_invalid(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()
    propagator = StatePropagator.__new__(StatePropagator)

    changes = [
        StateChange(type="emotional_change", character_id="nonexistent",
                    data={"emotional_state": "happy"}, timestamp=BASE_TS),
    ]

    with pytest.raises(Exception, match="nonexistent"):
        propagator.propagate(changes, graph, store)

    # No events should have been written
    assert store.event_count == 0


# AC-8: Atomic propagation (all or nothing)
def test_atomic_propagation(tmp_path: Path) -> None:
    from niknovel.engine.changes import StateChange
    from niknovel.engine.propagator import StatePropagator

    store = EventStore(tmp_path / "events.jsonl")
    graph = _build_graph()
    original_emotion = graph.graph.nodes["arya"]["emotional_state"]
    propagator = StatePropagator.__new__(StatePropagator)

    changes = [
        StateChange(type="emotional_change", character_id="arya",
                    data={"emotional_state": "happy"}, timestamp=BASE_TS),
        StateChange(type="emotional_change", character_id="nonexistent",
                    data={"emotional_state": "sad"}, timestamp=BASE_TS),
        StateChange(type="emotional_change", character_id="cersei",
                    data={"emotional_state": "angry"}, timestamp=BASE_TS),
    ]

    with pytest.raises(Exception):
        propagator.propagate(changes, graph, store)

    # Nothing should have changed
    assert store.event_count == 0
    assert graph.graph.nodes["arya"]["emotional_state"] == original_emotion
