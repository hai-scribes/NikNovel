"""map command — interactive world map server and SVG export."""
from __future__ import annotations

from pathlib import Path

import click

from niknovel.engine.movement import MovementEngine
from niknovel.engine.timeline import WorldClock
from niknovel.events.store import EventStore
from niknovel.graph.importer import WorldImporter
from niknovel.models.timeline import TimelineConfig


@click.command()
@click.argument("path")
@click.option("--port", default=8899, help="Port for the map server.")
@click.option("--no-browser", is_flag=True, help="Don't auto-open browser.")
@click.option("--export-svg", "svg_path", default=None, help="Export static SVG and exit.")
def map_cmd(path: str, port: int, no_browser: bool, svg_path: str | None) -> None:
    """View the interactive world map."""
    world_dir = Path(path)
    if not world_dir.exists():
        click.echo(f"Error: World directory not found: {world_dir}", err=True)
        raise SystemExit(1)

    try:
        importer = WorldImporter(world_dir)
        graph = importer.import_world()
        event_store = EventStore(world_dir / "events.jsonl")

        timeline_data = graph.metadata.get("timeline_config", {})
        timeline_config = TimelineConfig.model_validate(timeline_data) if timeline_data else TimelineConfig()
        world_clock = WorldClock(timeline_config, event_store)
        movement = MovementEngine(graph, event_store, world_clock)

        if svg_path:
            from niknovel.map.renderer import render_svg
            render_svg(graph, world_clock, Path(svg_path))
            click.echo(f"SVG exported to {svg_path}")
            return

        try:
            from niknovel.map.server import create_app
        except ImportError:
            click.echo("Map requires Flask. Install with: pip install niknovel[map]", err=True)
            raise SystemExit(1)

        app = create_app(graph, event_store, world_clock, movement)

        if not no_browser:
            import threading
            import webbrowser
            threading.Timer(1.0, lambda: webbrowser.open(f"http://localhost:{port}")).start()

        click.echo(f"Map server running at http://localhost:{port}")
        app.run(host="127.0.0.1", port=port, debug=False)

    except SystemExit:
        raise
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
