"""Tests for map server API and SVG renderer."""
from __future__ import annotations

from pathlib import Path

import pytest

from niknovel.engine.movement import MovementEngine
from niknovel.engine.timeline import WorldClock
from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph
from niknovel.map.renderer import render_svg
from niknovel.models.timeline import TimelineConfig


def _build_world() -> WorldGraph:
    graph = WorldGraph()
    graph.metadata = {"name": "Test World"}
    graph.add_node("loc_a", node_type="LOCATION", name="Town A", x=200.0, y=300.0, terrain="plains")
    graph.add_node("loc_b", node_type="LOCATION", name="Town B", x=700.0, y=600.0, terrain="forest")
    graph.add_edge("loc_a", "loc_b", edge_type="CONNECTED_TO", distance=2.0, travel_hours=36.0, terrain="road")
    graph.add_edge("loc_b", "loc_a", edge_type="CONNECTED_TO", distance=2.0, travel_hours=36.0, terrain="road")
    graph.add_node("hero", node_type="CHARACTER", name="Hero", traits=["brave"], emotional_state="calm")
    graph.add_edge("hero", "loc_a", edge_type="LOCATED_AT")
    return graph


def _setup(tmp_path: Path) -> tuple[WorldGraph, EventStore, WorldClock, MovementEngine]:
    graph = _build_world()
    store = EventStore(tmp_path / "events.jsonl")
    config = TimelineConfig(start_time="2025-11-15T08:00:00Z")
    clock = WorldClock(config, store)
    movement = MovementEngine(graph, store, clock)
    return graph, store, clock, movement


# SVG renderer tests

def test_render_svg_produces_valid_svg(tmp_path: Path) -> None:
    graph, store, clock, _ = _setup(tmp_path)
    svg = render_svg(graph, clock)
    assert svg.startswith('<?xml version="1.0"')
    assert "</svg>" in svg
    assert "Town A" in svg
    assert "Town B" in svg


def test_render_svg_writes_file(tmp_path: Path) -> None:
    graph, store, clock, _ = _setup(tmp_path)
    out = tmp_path / "map.svg"
    render_svg(graph, clock, out)
    assert out.exists()
    content = out.read_text()
    assert "<svg" in content


def test_render_svg_includes_connections(tmp_path: Path) -> None:
    graph, store, clock, _ = _setup(tmp_path)
    svg = render_svg(graph, clock)
    assert "36.0h" in svg


def test_render_svg_includes_time_header(tmp_path: Path) -> None:
    graph, store, clock, _ = _setup(tmp_path)
    svg = render_svg(graph, clock)
    assert "Day 1" in svg


def test_render_svg_includes_character(tmp_path: Path) -> None:
    graph, store, clock, _ = _setup(tmp_path)
    svg = render_svg(graph, clock)
    assert "Hero" in svg


# Flask API tests (only if flask is available)

def _try_import_flask() -> bool:
    try:
        import flask
        return True
    except ImportError:
        return False


@pytest.mark.skipif(not _try_import_flask(), reason="Flask not installed")
class TestFlaskAPI:
    def test_api_world(self, tmp_path: Path) -> None:
        from niknovel.map.server import create_app
        graph, store, clock, movement = _setup(tmp_path)
        app = create_app(graph, store, clock, movement)
        client = app.test_client()
        resp = client.get("/api/world")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["name"] == "Test World"
        assert len(data["locations"]) == 2
        assert len(data["connections"]) == 1

    def test_api_entities(self, tmp_path: Path) -> None:
        from niknovel.map.server import create_app
        graph, store, clock, movement = _setup(tmp_path)
        app = create_app(graph, store, clock, movement)
        client = app.test_client()
        resp = client.get("/api/entities")
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["characters"]) == 1
        assert data["characters"][0]["name"] == "Hero"
        assert data["characters"][0]["location_id"] == "loc_a"

    def test_api_location_detail(self, tmp_path: Path) -> None:
        from niknovel.map.server import create_app
        graph, store, clock, movement = _setup(tmp_path)
        app = create_app(graph, store, clock, movement)
        client = app.test_client()
        resp = client.get("/api/location/loc_a")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["name"] == "Town A"
        assert len(data["characters"]) == 1

    def test_api_location_not_found(self, tmp_path: Path) -> None:
        from niknovel.map.server import create_app
        graph, store, clock, movement = _setup(tmp_path)
        app = create_app(graph, store, clock, movement)
        client = app.test_client()
        resp = client.get("/api/location/nonexistent")
        assert resp.status_code == 404

    def test_api_events(self, tmp_path: Path) -> None:
        from niknovel.map.server import create_app
        graph, store, clock, movement = _setup(tmp_path)
        app = create_app(graph, store, clock, movement)
        client = app.test_client()
        resp = client.get("/api/events")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "events" in data

    def test_api_timeline(self, tmp_path: Path) -> None:
        from niknovel.map.server import create_app
        graph, store, clock, movement = _setup(tmp_path)
        app = create_app(graph, store, clock, movement)
        client = app.test_client()
        resp = client.get("/api/timeline")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["story_day"] == 1
        assert data["time_of_day"] == "morning"
