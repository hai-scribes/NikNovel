"""graph command — dump graph stats."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import click

from niknovel.graph.importer import WorldImporter


@click.command()
@click.argument("path")
def graph_cmd(path: str) -> None:
    """Show knowledge graph statistics."""
    world_dir = Path(path)
    if not world_dir.exists():
        click.echo(f"Error: World directory not found: {world_dir}", err=True)
        raise SystemExit(1)

    try:
        importer = WorldImporter(world_dir)
        graph = importer.import_world()

        click.echo(f"World: {graph.metadata.get('name', 'Unknown')}")
        click.echo(f"Total nodes: {graph.node_count}")
        click.echo(f"Total edges: {graph.edge_count}")

        # Node counts by type
        node_types: Counter[str] = Counter()
        for _, data in graph.graph.nodes(data=True):
            node_types[str(data.get("node_type", "UNKNOWN"))] += 1

        click.echo("\nNodes by type:")
        for ntype, count in sorted(node_types.items()):
            click.echo(f"  {ntype}: {count}")

        # Edge counts by type
        edge_types: Counter[str] = Counter()
        for _, _, data in graph.graph.edges(data=True):
            edge_types[str(data.get("edge_type", "UNKNOWN"))] += 1

        click.echo("\nEdges by type:")
        for etype, count in sorted(edge_types.items()):
            click.echo(f"  {etype}: {count}")

        # Top connected nodes
        click.echo("\nMost connected nodes:")
        undirected = graph.graph.to_undirected()
        degrees = sorted(undirected.degree(), key=lambda x: x[1], reverse=True)
        for node_id, degree in degrees[:5]:
            node_data = graph.graph.nodes[node_id]
            click.echo(f"  {node_id} ({node_data.get('node_type', '?')}): {degree} connections")

    except SystemExit:
        raise
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
