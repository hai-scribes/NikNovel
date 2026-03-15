"""NikNovel CLI — main entry point."""
from __future__ import annotations

from pathlib import Path

import click

from niknovel.cli.context_cmd import context_cmd
from niknovel.cli.evaluate_cmd import evaluate_cmd
from niknovel.cli.graph_cmd import graph_cmd
from niknovel.cli.history_cmd import history_cmd
from niknovel.cli.init_cmd import init_cmd
from niknovel.cli.map_cmd import map_cmd
from niknovel.cli.play_cmd import play_cmd


@click.group()
def cli() -> None:
    """NikNovel — AI-powered fiction engine with knowledge graph and event sourcing."""
    pass


cli.add_command(init_cmd, "init")
cli.add_command(play_cmd, "play")
cli.add_command(context_cmd, "context")
cli.add_command(graph_cmd, "graph")
cli.add_command(history_cmd, "history")
cli.add_command(evaluate_cmd, "evaluate")
cli.add_command(map_cmd, "map")


if __name__ == "__main__":
    cli()
