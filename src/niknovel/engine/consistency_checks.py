"""Consistency checks against the knowledge graph."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from niknovel.engine.timeline import WorldClock


@dataclass
class Finding:
    """A quality finding with severity."""
    description: str
    severity: str  # info, warning, error
    category: str  # knowledge_leak, location_inconsistency, etc.


def check_knowledge_leaks(
    prose: str, pov_character_id: str, graph: "WorldGraph"  # type: ignore[name-defined]
) -> list[Finding]:
    """Check if prose references secrets the POV character doesn't know."""
    from niknovel.graph.store import WorldGraph

    findings: list[Finding] = []

    # Get all secret nodes
    secret_nodes = graph.nodes_by_type("SECRET")

    for secret_id in secret_nodes:
        # Check if secret content or ID appears in prose
        secret_data = graph.get_node(secret_id)
        if secret_data is None:
            continue

        secret_content = str(secret_data.get("content", ""))

        # Check if the secret ID or distinctive content appears in prose
        if secret_id in prose or (len(secret_content) > 10 and secret_content.lower() in prose.lower()):
            # Does the POV character know this secret?
            has_knows_edge = (
                graph.graph.has_edge(pov_character_id, secret_id)
                and graph.graph.edges[pov_character_id, secret_id].get("edge_type") == "KNOWS"
            )
            if not has_knows_edge:
                findings.append(Finding(
                    description=f"POV character '{pov_character_id}' references '{secret_id}' but has no KNOWS edge",
                    severity="error",
                    category="knowledge_leak",
                ))

    return findings


def check_location_consistency(
    prose: str, graph: "WorldGraph"  # type: ignore[name-defined]
) -> list[Finding]:
    """Check if prose places characters at wrong locations."""
    from niknovel.graph.store import WorldGraph

    findings: list[Finding] = []

    # Get all characters and their LOCATED_AT edges
    character_nodes = graph.nodes_by_type("CHARACTER")
    location_nodes = graph.nodes_by_type("LOCATION")

    # Build location map: character -> current location
    char_locations: dict[str, str] = {}
    for char_id in character_nodes:
        for _, target, data in graph.graph.out_edges(char_id, data=True):
            if data.get("edge_type") == "LOCATED_AT":
                char_locations[char_id] = target
                break

    # Check if prose mentions characters at wrong locations
    for char_id, actual_location in char_locations.items():
        char_data = graph.get_node(char_id)
        if char_data is None:
            continue
        char_name = str(char_data.get("name", char_id))
        # Use first name and full name for matching
        char_names = {char_name.lower(), char_id.lower()}
        first_name = char_name.split()[0] if char_name else ""
        if first_name:
            char_names.add(first_name.lower())

        # Check all other locations
        for loc_id in location_nodes:
            if loc_id == actual_location:
                continue
            loc_data = graph.get_node(loc_id)
            if loc_data is None:
                continue
            loc_name = str(loc_data.get("name", loc_id))
            loc_names = {loc_name.lower(), loc_id.lower()}

            # Simple heuristic: character name + location name in same sentence
            prose_lower = prose.lower()
            char_in_prose = any(cn in prose_lower for cn in char_names)
            loc_in_prose = any(ln in prose_lower for ln in loc_names)
            if char_in_prose and loc_in_prose:
                # Check if they appear in close proximity (same sentence)
                sentences = prose.split(".")
                for sentence in sentences:
                    sent_lower = sentence.lower()
                    char_in_sent = any(cn in sent_lower for cn in char_names)
                    loc_in_sent = any(ln in sent_lower for ln in loc_names)
                    if char_in_sent and loc_in_sent:
                        findings.append(Finding(
                            description=f"{char_name} mentioned at {loc_name} but LOCATED_AT {actual_location}",
                            severity="warning",
                            category="location_inconsistency",
                        ))
                        break

    return findings


def check_temporal_consistency(
    prose: str,
    graph: "WorldGraph",  # type: ignore[name-defined]
    world_clock: "WorldClock | None" = None,
) -> list[Finding]:
    """Check if prose references characters who are currently traveling."""
    from niknovel.graph.store import WorldGraph

    if world_clock is None:
        return []

    findings: list[Finding] = []
    character_nodes = graph.nodes_by_type("CHARACTER")

    for char_id in character_nodes:
        if world_clock.is_character_traveling(char_id):
            char_data = graph.get_node(char_id)
            if char_data is None:
                continue
            char_name = str(char_data.get("name", char_id))
            char_names = {char_name.lower(), char_id.lower()}
            first_name = char_name.split()[0] if char_name else ""
            if first_name:
                char_names.add(first_name.lower())

            prose_lower = prose.lower()
            if any(cn in prose_lower for cn in char_names):
                findings.append(Finding(
                    description=f"{char_name} is referenced but currently traveling",
                    severity="info",
                    category="temporal_inconsistency",
                ))

    return findings
