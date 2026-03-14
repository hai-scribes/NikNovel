"""history command — show event timeline."""
from __future__ import annotations

from pathlib import Path

import click

from niknovel.events.store import EventStore


@click.command()
@click.argument("path")
@click.option("--character", default=None, help="Filter events by character ID")
def history_cmd(path: str, character: str | None) -> None:
    """Show event history from the event log."""
    world_dir = Path(path)
    if not world_dir.exists():
        click.echo(f"Error: World directory not found: {world_dir}", err=True)
        raise SystemExit(1)

    try:
        store = EventStore(world_dir / "events.jsonl")

        if character:
            events = list(store.filter(character=character))
        else:
            events = list(store.read_all())

        if not events:
            click.echo("No events found.")
            return

        click.echo(f"Events ({len(events)}):\n")
        for event in events:
            desc = event.data.get("description", event.type.value)
            click.echo(f"  [{event.timestamp.isoformat()}] {event.id}: {event.type.value}")
            if desc and desc != event.type.value:
                click.echo(f"    {desc}")

    except SystemExit:
        raise
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
