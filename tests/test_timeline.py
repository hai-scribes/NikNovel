"""Tests for WorldClock — timeline engine."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from niknovel.events.store import EventStore
from niknovel.models.event_types import EventType, StoryEvent
from niknovel.models.timeline import SceneDurationConfig, TimelineConfig, TimeOfDay


def _make_config(start: str = "2025-11-15T08:00:00Z") -> TimelineConfig:
    return TimelineConfig(
        start_time=start,
        scene_durations=SceneDurationConfig(),
        default_travel_hours=24.0,
    )


def test_initial_time_equals_start(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)
    t = clock.get_current_time()
    assert t.year == 2025
    assert t.month == 11
    assert t.day == 15
    assert t.hour == 8


def test_advance_for_scene_action(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)
    clock.advance_for_scene("action")
    t = clock.get_current_time()
    # action = 0.5 hours → 08:30
    assert t.hour == 8
    assert t.minute == 30


def test_advance_for_scene_dialogue(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)
    clock.advance_for_scene("dialogue")
    t = clock.get_current_time()
    # dialogue = 1.0 hours → 09:00
    assert t.hour == 9
    assert t.minute == 0


def test_advance_for_travel(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)
    clock.advance_for_travel(48.0)
    t = clock.get_current_time()
    # 48 hours later → Nov 17 08:00
    assert t.day == 17
    assert t.hour == 8


def test_time_of_day_dawn(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config("2025-11-15T05:30:00Z"), store)
    state = clock.get_state()
    assert state.time_of_day == TimeOfDay.DAWN


def test_time_of_day_morning(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config("2025-11-15T08:00:00Z"), store)
    state = clock.get_state()
    assert state.time_of_day == TimeOfDay.MORNING


def test_time_of_day_afternoon(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config("2025-11-15T14:00:00Z"), store)
    state = clock.get_state()
    assert state.time_of_day == TimeOfDay.AFTERNOON


def test_time_of_day_evening(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config("2025-11-15T19:00:00Z"), store)
    state = clock.get_state()
    assert state.time_of_day == TimeOfDay.EVENING


def test_time_of_day_night(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config("2025-11-15T23:00:00Z"), store)
    state = clock.get_state()
    assert state.time_of_day == TimeOfDay.NIGHT


def test_story_day_computation(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)
    assert clock.get_state().story_day == 1

    clock.advance_for_travel(25.0)  # > 24h
    assert clock.get_state().story_day == 2


def test_elapsed_hours(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)
    clock.advance_for_scene("dialogue")  # 1h
    clock.advance_for_scene("action")  # 0.5h
    state = clock.get_state()
    assert abs(state.elapsed_hours - 1.5) < 0.01


def test_state_recomputed_from_events(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock1 = WorldClock(_make_config(), store)
    clock1.advance_for_scene("action")  # 0.5h
    clock1.advance_for_scene("dialogue")  # 1.0h

    # Create a new clock from the same event store — state should match
    clock2 = WorldClock(_make_config(), store)
    assert clock2.get_current_time() == clock1.get_current_time()


def test_is_character_traveling(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    clock = WorldClock(_make_config(), store)

    # Not traveling initially
    assert clock.is_character_traveling("kael") is False

    # Simulate travel started
    store.append(StoryEvent(
        id="ts-1",
        type=EventType.TRAVEL_STARTED,
        data={"character_id": "kael", "origin": "a", "destination": "b"},
        timestamp=datetime.now(tz=timezone.utc),
    ))
    assert clock.is_character_traveling("kael") is True

    # Simulate travel completed
    store.append(StoryEvent(
        id="tc-1",
        type=EventType.TRAVEL_COMPLETED,
        data={"character_id": "kael", "origin": "a", "destination": "b"},
        timestamp=datetime.now(tz=timezone.utc),
    ))
    assert clock.is_character_traveling("kael") is False


def test_default_config_uses_now(tmp_path: Path) -> None:
    from niknovel.engine.timeline import WorldClock

    store = EventStore(tmp_path / "events.jsonl")
    config = TimelineConfig()  # no start_time
    clock = WorldClock(config, store)
    t = clock.get_current_time()
    # Should be close to now
    diff = abs((datetime.now(tz=timezone.utc) - t).total_seconds())
    assert diff < 5
