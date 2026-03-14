"""context command — debug assembled context."""
from __future__ import annotations

from pathlib import Path

import click

from niknovel.engine.context import ContextAssembler
from niknovel.events.store import EventStore
from niknovel.graph.importer import WorldImporter


@click.command()
@click.argument("path")
@click.option("--character", required=True, help="POV character ID")
@click.option("--location", required=True, help="Current location ID")
def context_cmd(path: str, character: str, location: str) -> None:
    """Show assembled context for a scene (debug)."""
    world_dir = Path(path)
    if not world_dir.exists():
        click.echo(f"Error: World directory not found: {world_dir}", err=True)
        raise SystemExit(1)

    try:
        importer = WorldImporter(world_dir)
        graph = importer.import_world()
        event_store = EventStore(world_dir / "events.jsonl")
        assembler = ContextAssembler(graph, event_store=event_store)

        context = assembler.assemble(
            pov_character_id=character,
            location_id=location,
            user_action="(debug - no action)",
        )

        prompt = context.to_prompt()
        click.echo(prompt)
        click.echo(f"\n--- Token count: {context.token_count} ---")

    except SystemExit:
        raise
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
