"""Flask map server with API endpoints."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from niknovel.engine.movement import MovementEngine
from niknovel.engine.timeline import WorldClock
from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph
from niknovel.models.event_types import EventType


def create_app(
    graph: WorldGraph,
    event_store: EventStore,
    world_clock: WorldClock,
    movement_engine: MovementEngine,
) -> Any:
    """Create Flask app with API endpoints."""
    try:
        from flask import Flask, jsonify, render_template
    except ImportError:
        raise ImportError("Map requires Flask. Install with: pip install niknovel[map]")

    template_dir = Path(__file__).parent / "templates"
    app = Flask(__name__, template_folder=str(template_dir))

    @app.route("/")
    def index() -> Any:
        return render_template("map.html")

    @app.route("/api/world")
    def api_world() -> Any:
        locations = []
        for loc_id in graph.nodes_by_type("LOCATION"):
            node = graph.get_node(loc_id) or {}
            locations.append({
                "id": loc_id,
                "name": node.get("name", ""),
                "x": float(str(node.get("x", 0))),
                "y": float(str(node.get("y", 0))),
                "terrain": node.get("terrain", ""),
                "icon": node.get("icon", ""),
                "region": node.get("region", ""),
            })

        connections = []
        seen: set[tuple[str, str]] = set()
        for u, v, data in graph.graph.edges(data=True):
            if data.get("edge_type") != "CONNECTED_TO":
                continue
            key = (min(u, v), max(u, v))
            if key in seen:
                continue
            seen.add(key)
            connections.append({
                "from": u,
                "to": v,
                "distance": float(str(data.get("distance", 1.0))),
                "travel_hours": float(str(data.get("travel_hours", 24.0))),
                "terrain": data.get("terrain", ""),
            })

        time_state = world_clock.get_state()
        return jsonify({
            "name": graph.metadata.get("name", "Unknown World"),
            "locations": locations,
            "connections": connections,
            "world_time": {
                "current_time": time_state.current_time.isoformat(),
                "time_of_day": time_state.time_of_day.value,
                "story_day": time_state.story_day,
                "elapsed_hours": time_state.elapsed_hours,
            },
        })

    @app.route("/api/entities")
    def api_entities() -> Any:
        characters = []
        for char_id in graph.nodes_by_type("CHARACTER"):
            node = graph.get_node(char_id) or {}
            travel_ctx = movement_engine.get_travel_context(char_id)

            char_data: dict[str, Any] = {
                "id": char_id,
                "name": node.get("name", ""),
                "traits": node.get("traits", []),
                "emotional_state": node.get("emotional_state", ""),
                "traveling": travel_ctx is not None,
            }

            if travel_ctx:
                x, y = movement_engine.interpolate_position(char_id)
                char_data["x"] = x
                char_data["y"] = y
                char_data["travel"] = {
                    "origin": travel_ctx.origin,
                    "destination": travel_ctx.destination,
                    "path": [travel_ctx.current_from, travel_ctx.current_to]
                    + travel_ctx.waypoints_ahead,
                    "segment": travel_ctx.segment_number,
                    "total_segments": travel_ctx.total_segments,
                    "hours_remaining": travel_ctx.hours_remaining_total,
                }
            else:
                # At a location
                loc_id = _get_char_location(graph, char_id)
                loc_node = graph.get_node(loc_id) if loc_id else None
                char_data["location_id"] = loc_id or ""
                if loc_node:
                    char_data["x"] = float(str(loc_node.get("x", 0)))
                    char_data["y"] = float(str(loc_node.get("y", 0)))
                else:
                    char_data["x"] = 0.0
                    char_data["y"] = 0.0

            characters.append(char_data)

        return jsonify({"characters": characters})

    @app.route("/api/location/<loc_id>")
    def api_location(loc_id: str) -> Any:
        node = graph.get_node(loc_id)
        if node is None:
            return jsonify({"error": "Not found"}), 404

        chars = graph.characters_at_location(loc_id)
        char_names = []
        for cid in chars:
            cn = graph.get_node(cid)
            char_names.append({"id": cid, "name": cn.get("name", cid) if cn else cid})

        # Get connections
        conns = []
        for _, target, data in graph.graph.out_edges(loc_id, data=True):
            if data.get("edge_type") == "CONNECTED_TO":
                t_node = graph.get_node(target)
                conns.append({
                    "id": target,
                    "name": t_node.get("name", target) if t_node else target,
                    "travel_hours": float(str(data.get("travel_hours", 24.0))),
                })

        return jsonify({
            "id": loc_id,
            "name": node.get("name", ""),
            "description": node.get("description", ""),
            "region": node.get("region", ""),
            "terrain": node.get("terrain", ""),
            "characters": char_names,
            "connections": conns,
        })

    @app.route("/api/events")
    def api_events() -> Any:
        events = []
        for ev in event_store.read_all():
            events.append({
                "id": ev.id,
                "type": ev.type.value,
                "data": dict(ev.data),
                "timestamp": ev.timestamp.isoformat(),
            })
        # Return last 20
        return jsonify({"events": events[-20:]})

    @app.route("/api/timeline")
    def api_timeline() -> Any:
        state = world_clock.get_state()
        return jsonify({
            "current_time": state.current_time.isoformat(),
            "time_of_day": state.time_of_day.value,
            "story_day": state.story_day,
            "elapsed_hours": state.elapsed_hours,
        })

    return app


def _get_char_location(graph: WorldGraph, char_id: str) -> str | None:
    """Get character's LOCATED_AT target."""
    for _, target, data in graph.graph.out_edges(char_id, data=True):
        if data.get("edge_type") == "LOCATED_AT":
            return str(target)
    return None
