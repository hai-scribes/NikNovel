"""evaluate command — run quality checks."""
from __future__ import annotations

from pathlib import Path

import click

from niknovel.engine.evaluator import QualityEvaluator
from niknovel.graph.importer import WorldImporter


@click.command()
@click.argument("path")
def evaluate_cmd(path: str) -> None:
    """Evaluate the most recent scene for quality."""
    world_dir = Path(path)
    if not world_dir.exists():
        click.echo(f"Error: World directory not found: {world_dir}", err=True)
        raise SystemExit(1)

    try:
        importer = WorldImporter(world_dir)
        graph = importer.import_world()

        # Find the most recent scene prose
        scene_file = world_dir / "last_scene.txt"
        if not scene_file.exists():
            click.echo("No scene found to evaluate. Run 'niknovel play' first.")
            return

        prose = scene_file.read_text()

        # Find first character as POV
        characters = graph.nodes_by_type("CHARACTER")
        pov = characters[0] if characters else ""

        evaluator = QualityEvaluator(graph)
        report = evaluator.evaluate(prose, pov_character_id=pov)

        click.echo(f"Quality Report — Passed: {report.passed}")
        click.echo(f"Overall Score: {report.overall_score}")

        if report.structural_findings:
            click.echo("\nStructural findings:")
            for f in report.structural_findings:
                click.echo(f"  [{f.severity}] {f.description}")

        if report.consistency_findings:
            click.echo("\nConsistency findings:")
            for f in report.consistency_findings:
                click.echo(f"  [{f.severity}] {f.description}")

        if not report.structural_findings and not report.consistency_findings:
            click.echo("No issues found.")

    except SystemExit:
        raise
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
