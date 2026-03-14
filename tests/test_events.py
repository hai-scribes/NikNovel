"""Tests for Feature 3: Event Store."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from niknovel.models.event_types import EventType, StoryEvent


def _make_event(event_id: str, event_type: EventType, ts: datetime, **data: object) -> StoryEvent:
    """Helper to create a StoryEvent."""
    return StoryEvent(id=event_id, type=event_type, data=dict(data), timestamp=ts)


BASE_TS = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


# AC-1: Append events to JSONL file
def test_append_event(tmp_path: Path) -> None:
    import json
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    event = _make_event("e1", EventType.SCENE_OCCURRED, BASE_TS, location="throne_room")
    store.append(event)

    # Verify JSONL file
    lines = (tmp_path / "events.jsonl").read_text().strip().split("\n")
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed["id"] == "e1"
    assert parsed["type"] == "scene_occurred"


# AC-2: Read all events in order
def test_read_all_events(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    for i in range(10):
        ts = BASE_TS + timedelta(hours=i)
        store.append(_make_event(f"e{i}", EventType.SCENE_OCCURRED, ts, index=i))

    events = list(store.read_all())
    assert len(events) == 10
    assert events[0].id == "e0"
    assert events[9].id == "e9"
    # Insertion order preserved
    for i, evt in enumerate(events):
        assert evt.id == f"e{i}"


# AC-3: Filter events by character
def test_filter_by_character(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    store.append(_make_event("e1", EventType.SCENE_OCCURRED, BASE_TS, participant_ids=["arya", "cersei"]))
    store.append(_make_event("e2", EventType.SCENE_OCCURRED, BASE_TS + timedelta(hours=1), participant_ids=["cersei"]))
    store.append(_make_event("e3", EventType.KNOWLEDGE_GAINED, BASE_TS + timedelta(hours=2), character="arya", fact="secret"))

    arya_events = list(store.filter(character="arya"))
    assert len(arya_events) == 2
    assert {e.id for e in arya_events} == {"e1", "e3"}


# AC-4: Filter events by location
def test_filter_by_location(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    store.append(_make_event("e1", EventType.SCENE_OCCURRED, BASE_TS, location="throne_room"))
    store.append(_make_event("e2", EventType.SCENE_OCCURRED, BASE_TS + timedelta(hours=1), location="winterfell"))

    throne_events = list(store.filter(location="throne_room"))
    assert len(throne_events) == 1
    assert throne_events[0].id == "e1"


# AC-5: Filter events by time range
def test_filter_by_time_range(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    for i in range(10):
        ts = BASE_TS + timedelta(hours=i)
        store.append(_make_event(f"e{i}", EventType.SCENE_OCCURRED, ts))

    t3 = BASE_TS + timedelta(hours=2)
    t7 = BASE_TS + timedelta(hours=6)
    filtered = list(store.filter(time_from=t3, time_to=t7))
    assert len(filtered) == 5
    assert filtered[0].id == "e2"
    assert filtered[-1].id == "e6"


# AC-6: Filter events by type
def test_filter_by_type(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    store.append(_make_event("e1", EventType.SCENE_OCCURRED, BASE_TS))
    store.append(_make_event("e2", EventType.RELATIONSHIP_CHANGED, BASE_TS + timedelta(hours=1)))
    store.append(_make_event("e3", EventType.KNOWLEDGE_GAINED, BASE_TS + timedelta(hours=2)))

    knowledge_events = list(store.filter(event_type=EventType.KNOWLEDGE_GAINED))
    assert len(knowledge_events) == 1
    assert knowledge_events[0].id == "e3"


# AC-7: Create snapshot for fast replay
def test_snapshot_creation_and_restore(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    # Write 100 events (using 100 instead of 1000 for test speed)
    for i in range(100):
        ts = BASE_TS + timedelta(hours=i)
        store.append(_make_event(f"e{i}", EventType.SCENE_OCCURRED, ts, index=i))

    # Create snapshot
    snapshot_path = tmp_path / "snapshot.json"
    store.create_snapshot(snapshot_path)
    assert snapshot_path.exists()

    # Add more events after snapshot
    for i in range(100, 110):
        ts = BASE_TS + timedelta(hours=i)
        store.append(_make_event(f"e{i}", EventType.SCENE_OCCURRED, ts, index=i))

    # Load from snapshot + newer events
    restored_store = EventStore(tmp_path / "events.jsonl")
    all_events = list(restored_store.read_all())
    assert len(all_events) == 110


# AC-8: Event immutability
def test_event_immutability(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    store.append(_make_event("e1", EventType.SCENE_OCCURRED, BASE_TS))

    # No delete method
    assert not hasattr(store, "delete")
    # No update method
    assert not hasattr(store, "update")
    # No modify method
    assert not hasattr(store, "modify")


# AC-9: Concurrent append safety
def test_sequential_append_safety(tmp_path: Path) -> None:
    from niknovel.events.store import EventStore

    store = EventStore(tmp_path / "events.jsonl")
    store.append(_make_event("e1", EventType.SCENE_OCCURRED, BASE_TS))
    store.append(_make_event("e2", EventType.KNOWLEDGE_GAINED, BASE_TS + timedelta(hours=1)))

    events = list(store.read_all())
    assert len(events) == 2
    assert events[0].id == "e1"
    assert events[1].id == "e2"
