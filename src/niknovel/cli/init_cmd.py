"""init command — create world from templates."""
from __future__ import annotations

from pathlib import Path

import click
from ruamel.yaml import YAML


@click.command()
@click.argument("path")
def init_cmd(path: str) -> None:
    """Create a new world directory with template YAML files."""
    world_dir = Path(path)
    yaml = YAML()

    try:
        world_dir.mkdir(parents=True, exist_ok=True)

        # world.yaml
        yaml.dump(
            {"name": "My World", "era": "medieval", "description": "A new world to explore", "regions": []},
            world_dir / "world.yaml",
        )

        # config.yaml
        yaml.dump(
            {"ai_provider": "mock", "style": "literary fiction", "pov": "third person limited"},
            world_dir / "config.yaml",
        )

        # Directories
        (world_dir / "characters").mkdir(exist_ok=True)
        (world_dir / "locations").mkdir(exist_ok=True)
        (world_dir / "factions").mkdir(exist_ok=True)

        # timeline.yaml
        yaml.dump([], world_dir / "timeline.yaml")

        # secrets.yaml
        yaml.dump([], world_dir / "secrets.yaml")

        click.echo(f"World initialized at {world_dir}")

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
