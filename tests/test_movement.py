"""Tests for MovementEngine — waypoint-based travel."""
from __future__ import annotations

from pathlib import Path

import pytest

from niknovel.engine.movement import MovementEngine, MovementError
from niknovel.engine.timeline import WorldClock
from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph
from niknovel.models.timeline import TimelineConfig


def _build_world() -> WorldGraph:
    """Build a 3-location world: A -- B -- C (linear)."""
    graph = WorldGraph()
    graph.add_node("a", node_type="LOCATION", name="A", x=100.0, y=500.0, terrain="plains")
    graph.add_node("b", node_type="LOCATION", name="B", x=500.0, y=500.0, terrain="forest")
    graph.add_node("c", node_type="LOCATION", name="C", x=900.0, y=500.0, terrain="coast")

    graph.add_edge("a", "b", edge_type="CONNECTED_TO", distance=3.0, travel_hours=48.0, terrain="road")
    graph.add_edge("b", "a", edge_type="CONNECTED_TO", distance=3.0, travel_hours=48.0, terrain="road")
    graph.add_edge("b", "c", edge_type="CONNECTED_TO", distance=5.0, travel_hours=72.0, terrain="trail")
    graph.add_edge("c", "b", edge_type="CONNECTED_TO", distance=5.0, travel_hours=72.0, terrain="trail")

    # Character kael at location a
    graph.add_node("kael", node_type="CHARACTER", name="Kael Ashborn")
    graph.add_edge("kael", "a", edge_type="LOCATED_AT")

    return graph


def _make_engine(tmp_path: Path) -> tuple[MovementEngine, WorldGraph, EventStore, WorldClock]:
    graph = _build_world()
    store = EventStore(tmp_path / "events.jsonl")
    config = TimelineConfig(start_time="2025-11-15T08:00:00Z")
    clock = WorldClock(config, store)
    engine = MovementEngine(graph, store, clock)
    return engine, graph, store, clock


def test_find_path_through_waypoints(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    path = engine.find_path("a", "c")
    assert path == ["a", "b", "c"]


def test_find_path_direct(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    path = engine.find_path("a", "b")
    assert path == ["a", "b"]


def test_segment_hours_from_edge_weight(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    assert engine.compute_segment_hours("a", "b") == 48.0
    assert engine.compute_segment_hours("b", "c") == 72.0


def test_total_hours(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    total = engine.compute_total_hours(["a", "b", "c"])
    assert total == 120.0  # 48 + 72


def test_start_travel_creates_state(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    state = engine.start_travel("kael", "c")
    assert state.character_id == "kael"
    assert state.origin == "a"
    assert state.destination == "c"
    assert state.path == ["a", "b", "c"]
    assert state.current_segment == 0
    assert state.segment_hours_remaining == 48.0
    assert state.total_hours_remaining == 120.0
    assert state.total_hours_original == 120.0


def test_advance_segment_at_waypoint(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    engine.start_travel("kael", "c")
    result = engine.advance_segment("kael")
    assert result.arrived_at_waypoint == "b"
    assert result.continuing is True
    assert result.next_segment_hours == 72.0


def test_advance_segment_at_destination(tmp_path: Path) -> None:
    engine, graph, _, _ = _make_engine(tmp_path)
    engine.start_travel("kael", "c")
    engine.advance_segment("kael")  # arrive at b
    result = engine.advance_segment("kael")  # arrive at c
    assert result.arrived_at_waypoint == "c"
    assert result.continuing is False
    # Character should now be LOCATED_AT c
    assert graph.has_edge("kael", "c")
    edge = graph.graph.edges["kael", "c"]
    assert edge["edge_type"] == "LOCATED_AT"


def test_add_delay_extends_segment(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    state = engine.start_travel("kael", "c")
    engine.add_delay("kael", "storm", 12.0)
    assert state.segment_hours_remaining == 60.0  # 48 + 12


def test_add_delay_extends_total(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    state = engine.start_travel("kael", "c")
    engine.add_delay("kael", "storm", 12.0)
    assert state.total_hours_remaining == 132.0  # 120 + 12


def test_multiple_delays_accumulate(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    state = engine.start_travel("kael", "c")
    engine.add_delay("kael", "storm", 12.0)
    engine.add_delay("kael", "ambush", 6.0)
    assert state.segment_hours_remaining == 66.0  # 48 + 12 + 6
    assert state.total_hours_remaining == 138.0  # 120 + 12 + 6
    assert len(state.delays) == 2


def test_interpolate_position_midway(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    state = engine.start_travel("kael", "c")
    # Halfway through first segment: consume half the hours
    state.segment_hours_remaining = 24.0  # half of 48
    x, y = engine.interpolate_position("kael")
    # a=(100,500), b=(500,500), halfway = (300, 500)
    assert abs(x - 300.0) < 1.0
    assert abs(y - 500.0) < 1.0


def test_interpolate_position_at_start(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    engine.start_travel("kael", "c")
    # At very start, position should be near a
    x, y = engine.interpolate_position("kael")
    assert abs(x - 100.0) < 1.0
    assert abs(y - 500.0) < 1.0


def test_unreachable_destination_raises(tmp_path: Path) -> None:
    engine, graph, _, _ = _make_engine(tmp_path)
    # Add isolated location
    graph.add_node("isolated", node_type="LOCATION", name="Isolated", x=0.0, y=0.0)
    with pytest.raises(MovementError, match="No path"):
        engine.find_path("a", "isolated")


def test_travel_context_includes_terrain(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    engine.start_travel("kael", "c")
    ctx = engine.get_travel_context("kael")
    assert ctx is not None
    assert ctx.terrain == "road"
    assert ctx.origin == "a"
    assert ctx.destination == "c"
    assert ctx.segment_number == 1
    assert ctx.total_segments == 2


def test_characters_in_transit(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    assert engine.characters_in_transit() == []
    engine.start_travel("kael", "c")
    assert len(engine.characters_in_transit()) == 1


def test_already_at_destination_raises(tmp_path: Path) -> None:
    engine, _, _, _ = _make_engine(tmp_path)
    with pytest.raises(MovementError, match="already at"):
        engine.start_travel("kael", "a")


def test_clock_advances_during_travel(tmp_path: Path) -> None:
    engine, _, _, clock = _make_engine(tmp_path)
    engine.start_travel("kael", "b")
    engine.advance_segment("kael")  # 48h segment
    state = clock.get_state()
    assert abs(state.elapsed_hours - 48.0) < 0.01
