"""Tests for Feature 2: World Authoring & Graph Import."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest
from ruamel.yaml import YAML


def make_world_dir(base: Path) -> Path:
    """Create a minimal world directory with YAML files for testing."""
    yaml = YAML()
    world_dir = base / "test-world"
    world_dir.mkdir()

    # world.yaml
    yaml.dump(
        {"name": "Testeros", "era": "medieval", "description": "A test world", "regions": ["The North", "The South"]},
        world_dir / "world.yaml",
    )

    # characters/
    char_dir = world_dir / "characters"
    char_dir.mkdir()
    yaml.dump(
        {
            "id": "arya",
            "name": "Arya Stark",
            "traits": ["brave"],
            "emotional_state": "determined",
            "location_id": "winterfell",
            "backstory": "A young warrior",
            "goals": ["survive"],
            "voice_style": "direct",
        },
        char_dir / "arya.yaml",
    )
    yaml.dump(
        {
            "id": "cersei",
            "name": "Cersei Lannister",
            "traits": ["cunning"],
            "emotional_state": "scheming",
            "location_id": "kings-landing",
            "backstory": "Queen regent",
            "goals": ["power"],
            "voice_style": "imperious",
        },
        char_dir / "cersei.yaml",
    )

    # locations/
    loc_dir = world_dir / "locations"
    loc_dir.mkdir()
    yaml.dump(
        {
            "id": "winterfell",
            "name": "Winterfell",
            "description": "Stark castle",
            "region": "The North",
            "connected_location_ids": ["kings-road"],
        },
        loc_dir / "winterfell.yaml",
    )
    yaml.dump(
        {
            "id": "kings-landing",
            "name": "King's Landing",
            "description": "Capital city",
            "region": "The South",
            "connected_location_ids": ["kings-road"],
        },
        loc_dir / "kings-landing.yaml",
    )
    yaml.dump(
        {
            "id": "kings-road",
            "name": "King's Road",
            "description": "The main road",
            "region": "The South",
            "connected_location_ids": ["winterfell", "kings-landing"],
        },
        loc_dir / "kings-road.yaml",
    )

    # factions/
    fac_dir = world_dir / "factions"
    fac_dir.mkdir()
    yaml.dump(
        {
            "id": "house-stark",
            "name": "House Stark",
            "description": "Wardens of the North",
            "member_ids": ["arya"],
            "goals": ["protect the North"],
        },
        fac_dir / "house-stark.yaml",
    )

    # timeline.yaml
    yaml.dump(
        [
            {
                "id": "evt-1",
                "type": "battle",
                "description": "Battle of Winterfell",
                "timestamp": "2024-01-15T12:00:00Z",
                "participant_ids": ["arya"],
                "location_id": "winterfell",
                "consequences": ["Winterfell defended"],
            }
        ],
        world_dir / "timeline.yaml",
    )

    # secrets.yaml
    yaml.dump(
        [
            {
                "id": "secret-1",
                "content": "Cersei poisoned the king",
                "known_by": ["cersei"],
                "visibility": "hidden",
            }
        ],
        world_dir / "secrets.yaml",
    )

    return world_dir


# AC-1: Parse world.yaml into graph metadata
def test_import_world_yaml(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Check WORLD root node exists with metadata
    world_nodes = [n for n, d in graph.graph.nodes(data=True) if d.get("node_type") == "WORLD"]
    assert len(world_nodes) == 1
    world_data = graph.graph.nodes[world_nodes[0]]
    assert world_data["name"] == "Testeros"
    assert world_data["era"] == "medieval"


# AC-2: Parse character YAML files into graph nodes
def test_import_characters(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Check character nodes
    char_nodes = [n for n, d in graph.graph.nodes(data=True) if d.get("node_type") == "CHARACTER"]
    assert len(char_nodes) == 2
    assert "arya" in char_nodes
    assert graph.graph.nodes["arya"]["name"] == "Arya Stark"
    assert graph.graph.nodes["arya"]["emotional_state"] == "determined"


# AC-3: Parse location YAML files into graph nodes with connections
def test_import_locations(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Check location nodes
    loc_nodes = [n for n, d in graph.graph.nodes(data=True) if d.get("node_type") == "LOCATION"]
    assert len(loc_nodes) == 3

    # Check CONNECTED_TO edges
    assert graph.graph.has_edge("winterfell", "kings-road")
    edge_data = graph.graph.edges["winterfell", "kings-road"]
    assert edge_data["edge_type"] == "CONNECTED_TO"


# AC-4: Parse faction YAML into graph with membership edges
def test_import_factions(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Check faction node
    assert graph.graph.nodes["house-stark"]["node_type"] == "FACTION"

    # Check MEMBER_OF edge
    assert graph.graph.has_edge("arya", "house-stark")
    edge_data = graph.graph.edges["arya", "house-stark"]
    assert edge_data["edge_type"] == "MEMBER_OF"


# AC-5: Parse timeline.yaml into event nodes
def test_import_timeline(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Check event node
    assert graph.graph.nodes["evt-1"]["node_type"] == "EVENT"
    assert graph.graph.nodes["evt-1"]["description"] == "Battle of Winterfell"

    # Check WITNESSED edge
    assert graph.graph.has_edge("arya", "evt-1")
    assert graph.graph.edges["arya", "evt-1"]["edge_type"] == "WITNESSED"

    # Check OCCURRED_AT edge
    assert graph.graph.has_edge("evt-1", "winterfell")
    assert graph.graph.edges["evt-1", "winterfell"]["edge_type"] == "OCCURRED_AT"


# AC-6: Import secrets with knowledge edges
def test_import_secrets(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Check secret node
    assert graph.graph.nodes["secret-1"]["node_type"] == "SECRET"
    assert graph.graph.nodes["secret-1"]["content"] == "Cersei poisoned the king"

    # Check KNOWS edge
    assert graph.graph.has_edge("cersei", "secret-1")
    assert graph.graph.edges["cersei", "secret-1"]["edge_type"] == "KNOWS"

    # Arya should NOT have a KNOWS edge to the secret
    assert not graph.graph.has_edge("arya", "secret-1")


# AC-7: Graph serialization to/from JSON
def test_graph_serialization_roundtrip(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter
    from niknovel.graph.serialization import load_graph, save_graph

    world_dir = make_world_dir(tmp_path)
    importer = WorldImporter(world_dir)
    graph = importer.import_world()

    # Save to JSON
    json_path = tmp_path / "graph.json"
    save_graph(graph, json_path)

    # Load back
    restored = load_graph(json_path)

    # Verify identical
    assert set(graph.graph.nodes) == set(restored.graph.nodes)
    assert set(graph.graph.edges) == set(restored.graph.edges)
    for node_id in graph.graph.nodes:
        assert graph.graph.nodes[node_id] == restored.graph.nodes[node_id]


# AC-8: Validation errors for invalid YAML
def test_import_validation_errors(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    yaml = YAML()
    world_dir = tmp_path / "bad-world"
    world_dir.mkdir()
    yaml.dump({"name": "Bad World", "era": "test", "description": "Test"}, world_dir / "world.yaml")

    char_dir = world_dir / "characters"
    char_dir.mkdir()
    # Missing required 'name' field
    yaml.dump({"id": "bad-char", "traits": ["x"]}, char_dir / "bad.yaml")

    importer = WorldImporter(world_dir)
    with pytest.raises(Exception) as exc_info:
        importer.import_world()

    error_msg = str(exc_info.value)
    assert "name" in error_msg.lower() or "required" in error_msg.lower() or "validation" in error_msg.lower()


# AC-9: Dangling reference detection
def test_dangling_reference_detection(tmp_path: Path) -> None:
    from niknovel.graph.importer import WorldImporter

    yaml = YAML()
    world_dir = tmp_path / "dangling-world"
    world_dir.mkdir()
    yaml.dump({"name": "Dangling World", "era": "test", "description": "Test"}, world_dir / "world.yaml")

    char_dir = world_dir / "characters"
    char_dir.mkdir()
    yaml.dump(
        {
            "id": "char1",
            "name": "Character One",
            "traits": [],
            "emotional_state": "calm",
            "location_id": "nonexistent-location",
            "backstory": "",
            "goals": [],
            "voice_style": "",
        },
        char_dir / "char1.yaml",
    )

    importer = WorldImporter(world_dir)
    with pytest.warns(UserWarning, match="nonexistent-location"):
        importer.import_world()
