"""Static SVG renderer for the world map."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from niknovel.engine.timeline import WorldClock
from niknovel.graph.store import WorldGraph


def render_svg(
    graph: WorldGraph,
    world_clock: Optional[WorldClock] = None,
    output_path: Optional[Path] = None,
) -> str:
    """Render the world map as SVG. Returns SVG string, optionally writes to file."""
    locations = []
    for loc_id in graph.nodes_by_type("LOCATION"):
        node = graph.get_node(loc_id) or {}
        locations.append({
            "id": loc_id,
            "name": str(node.get("name", "")),
            "x": float(str(node.get("x", 0))),
            "y": float(str(node.get("y", 0))),
            "terrain": str(node.get("terrain", "")),
        })

    connections: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    loc_map = {loc["id"]: loc for loc in locations}
    for u, v, data in graph.graph.edges(data=True):
        if data.get("edge_type") != "CONNECTED_TO":
            continue
        key = (min(u, v), max(u, v))
        if key in seen:
            continue
        seen.add(key)
        if u in loc_map and v in loc_map:
            connections.append({
                "from": loc_map[u],
                "to": loc_map[v],
                "travel_hours": float(str(data.get("travel_hours", 24.0))),
            })

    characters = []
    for char_id in graph.nodes_by_type("CHARACTER"):
        node = graph.get_node(char_id) or {}
        for _, target, edata in graph.graph.out_edges(char_id, data=True):
            if edata.get("edge_type") == "LOCATED_AT" and target in loc_map:
                characters.append({
                    "name": str(node.get("name", char_id)),
                    "x": loc_map[target]["x"],
                    "y": loc_map[target]["y"],
                })
                break

    # Build SVG
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="1000" height="1000">',
        '<rect width="1000" height="1000" fill="#1a1a2e"/>',
    ]

    # Connections
    for conn in connections:
        f = conn["from"]
        t = conn["to"]
        assert isinstance(f, dict) and isinstance(t, dict)
        hours = conn["travel_hours"]
        mx = (float(f["x"]) + float(t["x"])) / 2
        my = (float(f["y"]) + float(t["y"])) / 2
        lines.append(
            f'<line x1="{f["x"]}" y1="{f["y"]}" x2="{t["x"]}" y2="{t["y"]}" '
            f'stroke="#555" stroke-width="2" stroke-dasharray="5,5"/>'
        )
        lines.append(
            f'<text x="{mx}" y="{my - 5}" text-anchor="middle" fill="#888" font-size="10">'
            f'{hours}h</text>'
        )

    # Locations
    for loc in locations:
        lines.append(
            f'<circle cx="{loc["x"]}" cy="{loc["y"]}" r="20" fill="#16213e" stroke="#e94560" stroke-width="2"/>'
        )
        lines.append(
            f'<text x="{loc["x"]}" y="{float(str(loc["y"])) + 35}" text-anchor="middle" fill="#eee" font-size="12">'
            f'{loc["name"]}</text>'
        )

    # Characters
    for i, char in enumerate(characters):
        cy = float(str(char["y"])) - 30 - i * 15
        lines.append(
            f'<text x="{char["x"]}" y="{cy}" text-anchor="middle" fill="#0f3460" font-size="10" '
            f'font-weight="bold">{char["name"]}</text>'
        )

    # World time header
    if world_clock:
        state = world_clock.get_state()
        time_str = f"Day {state.story_day} — {state.time_of_day.value}"
        lines.append(
            f'<text x="500" y="30" text-anchor="middle" fill="#e94560" font-size="16">{time_str}</text>'
        )

    lines.append("</svg>")
    svg = "\n".join(lines)

    if output_path:
        output_path.write_text(svg)

    return svg
