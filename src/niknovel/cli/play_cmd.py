"""play command — interactive story loop."""
from __future__ import annotations

from pathlib import Path

import click

from niknovel.engine.config import create_provider_from_config
from niknovel.engine.context import ContextAssembler
from niknovel.engine.generator import StoryGenerator
from niknovel.engine.narrative import NarrativeTracker
from niknovel.events.store import EventStore
from niknovel.graph.importer import WorldImporter
from niknovel.models.narrative import StoryConfig


@click.command()
@click.argument("path")
def play_cmd(path: str) -> None:
    """Play an interactive story in the given world."""
    world_dir = Path(path)
    if not world_dir.exists():
        click.echo(f"Error: World directory not found: {world_dir}", err=True)
        raise SystemExit(1)

    try:
        # Import world
        importer = WorldImporter(world_dir)
        graph = importer.import_world()

        # Set up event store
        event_store = EventStore(world_dir / "events.jsonl")

        # Set up provider
        config_path = world_dir / "config.yaml"
        provider = create_provider_from_config(config_path) if config_path.exists() else None
        if provider is None:
            from niknovel.engine.mock import MockProvider
            provider = MockProvider(canned_prose="The scene unfolds before you...")

        # Set up generator and narrative tracker
        generator = StoryGenerator(provider)
        assembler = ContextAssembler(graph, event_store=event_store)
        story_config_data = graph.metadata.get("story_config", {})
        story_config = StoryConfig.model_validate(story_config_data)
        tracker = NarrativeTracker(story_config, event_store)

        # Find first character and location
        characters = graph.nodes_by_type("CHARACTER")
        locations = graph.nodes_by_type("LOCATION")
        if not characters:
            click.echo("Error: No characters found in world.", err=True)
            raise SystemExit(1)

        current_character = characters[0]
        current_location = locations[0] if locations else ""

        click.echo(f"Welcome to {graph.metadata.get('name', 'the world')}!")
        click.echo(f"You are {current_character} at {current_location}.")
        click.echo("Type 'quit' to exit.\n")

        while True:
            action = click.prompt("What do you do?", default="look around")
            if action.lower() in ("quit", "exit", "q"):
                click.echo("Farewell!")
                break

            context = assembler.assemble(
                pov_character_id=current_character,
                location_id=current_location,
                user_action=action,
            )
            context.narrative_directives = tracker.get_prompt_directives()
            result = generator.generate_scene(context)
            click.echo(f"\n{result.prose}\n")
            tracker.record_scene(result.prose, event_store)

    except SystemExit:
        raise
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
