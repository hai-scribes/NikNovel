"""Tests for Feature 8: CLI Interface."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest
from click.testing import CliRunner
from ruamel.yaml import YAML

from niknovel.events.store import EventStore
from niknovel.models.event_types import EventType, StoryEvent


def _make_world(base: Path) -> Path:
    """Create a minimal world for CLI testing."""
    yaml = YAML()
    world_dir = base / "test-world"
    world_dir.mkdir()

    yaml.dump({"name": "Testeros", "era": "medieval", "description": "A test world"}, world_dir / "world.yaml")
    yaml.dump({"ai_provider": "mock"}, world_dir / "config.yaml")

    char_dir = world_dir / "characters"
    char_dir.mkdir()
    yaml.dump({
        "id": "arya", "name": "Arya Stark", "traits": ["brave"],
        "emotional_state": "determined", "location_id": "winterfell",
        "backstory": "", "goals": [], "voice_style": "direct",
    }, char_dir / "arya.yaml")

    loc_dir = world_dir / "locations"
    loc_dir.mkdir()
    yaml.dump({
        "id": "winterfell", "name": "Winterfell", "description": "Castle",
        "region": "North", "connected_location_ids": [],
    }, loc_dir / "winterfell.yaml")

    (world_dir / "factions").mkdir()
    yaml.dump([], world_dir / "timeline.yaml")
    yaml.dump([], world_dir / "secrets.yaml")

    return world_dir


# AC-1: init command creates world from templates
def test_cli_init(tmp_path: Path) -> None:
    from niknovel.cli.main import cli

    runner = CliRunner()
    target = str(tmp_path / "new-world")
    result = runner.invoke(cli, ["init", target])

    assert result.exit_code == 0
    target_path = Path(target)
    assert (target_path / "world.yaml").exists()
    assert (target_path / "characters").is_dir()
    assert (target_path / "locations").is_dir()
    assert (target_path / "factions").is_dir()
    assert (target_path / "timeline.yaml").exists()
    assert (target_path / "secrets.yaml").exists()
    assert (target_path / "config.yaml").exists()


# AC-2: play command (simplified — test that it starts and can be quit)
def test_cli_play_loop(tmp_path: Path) -> None:
    from niknovel.cli.main import cli

    world_dir = _make_world(tmp_path)
    runner = CliRunner()
    # Send "quit" as input to exit the loop
    result = runner.invoke(cli, ["play", str(world_dir)], input="quit\n")
    # Should exit cleanly
    assert result.exit_code == 0


# AC-3: context command shows assembled context
def test_cli_context_debug(tmp_path: Path) -> None:
    from niknovel.cli.main import cli

    world_dir = _make_world(tmp_path)
    runner = CliRunner()
    result = runner.invoke(cli, ["context", str(world_dir), "--character", "arya", "--location", "winterfell"])

    assert result.exit_code == 0
    assert "Arya Stark" in result.output
    assert "Winterfell" in result.output


# AC-4: graph command dumps graph stats
def test_cli_graph_dump(tmp_path: Path) -> None:
    from niknovel.cli.main import cli

    world_dir = _make_world(tmp_path)
    runner = CliRunner()
    result = runner.invoke(cli, ["graph", str(world_dir)])

    assert result.exit_code == 0
    assert "CHARACTER" in result.output
    assert "LOCATION" in result.output


# AC-5: history command shows event timeline
def test_cli_history(tmp_path: Path) -> None:
    from niknovel.cli.main import cli

    world_dir = _make_world(tmp_path)
    # Add an event to the log
    store = EventStore(world_dir / "events.jsonl")
    store.append(StoryEvent(
        id="e1", type=EventType.SCENE_OCCURRED,
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        data={"participant_ids": ["arya"], "description": "Arya arrived at Winterfell"},
    ))

    runner = CliRunner()
    result = runner.invoke(cli, ["history", str(world_dir), "--character", "arya"])

    assert result.exit_code == 0
    assert "e1" in result.output


# AC-6: evaluate command runs quality checks
def test_cli_evaluate(tmp_path: Path) -> None:
    from niknovel.cli.main import cli

    world_dir = _make_world(tmp_path)
    # Write a prose file to evaluate
    (world_dir / "last_scene.txt").write_text(
        '"Hello," Arya said. The wind howled. She felt cold. ' * 50
    )

    runner = CliRunner()
    result = runner.invoke(cli, ["evaluate", str(world_dir)])

    assert result.exit_code == 0
    assert "passed" in result.output.lower() or "quality" in result.output.lower()


# AC-7: Error handling with user-friendly messages
def test_cli_error_handling() -> None:
    from niknovel.cli.main import cli

    runner = CliRunner()
    result = runner.invoke(cli, ["graph", "/nonexistent/path/nowhere"])

    assert result.exit_code == 1
    # Should be a clean error message, not a Python traceback
    assert "Traceback" not in result.output
    assert "Error" in result.output or "error" in result.output or "not found" in result.output.lower()
