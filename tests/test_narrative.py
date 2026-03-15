"""Tests for narrative tracking: scene classification, pacing, and tracker."""
from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

from niknovel.engine.structural_checks import classify_scene_type, check_pacing_variety
from niknovel.engine.narrative import NarrativeTracker
from niknovel.events.store import EventStore
from niknovel.models.event_types import EventType, StoryEvent
from niknovel.models.narrative import (
    ActBoundary,
    ActPhase,
    ConflictType,
    ForeshadowSeed,
    SceneType,
    StoryConfig,
    TensionThread,
)


# --- Scene Classification ---


class TestClassifySceneType:
    def test_action_scene(self) -> None:
        prose = "He ran through the alley, dodging the sword that swung at his head. The battle raged on."
        assert classify_scene_type(prose) == "action"

    def test_dialogue_scene(self) -> None:
        prose = '"I told you," she said. "We must go," he replied. "Now," she whispered urgently.'
        assert classify_scene_type(prose) == "dialogue"

    def test_introspection_scene(self) -> None:
        prose = "She wondered if it had been the right choice. She thought about the past, remembered the old days, and reflected on what was lost."
        assert classify_scene_type(prose) == "introspection"

    def test_revelation_scene(self) -> None:
        prose = "He discovered the truth behind the secret. The letter revealed everything he had not understood before."
        assert classify_scene_type(prose) == "revelation"

    def test_transition_scene(self) -> None:
        prose = "They traveled north as dawn broke. Later, they arrived at the village and departed for the mountain."
        assert classify_scene_type(prose) == "transition"

    def test_empty_prose_defaults_to_transition(self) -> None:
        assert classify_scene_type("") == "transition"

    def test_mixed_prose_returns_dominant(self) -> None:
        prose = '"Stop!" he shouted. "We need to go," she said. "Now," he replied. The sword clashed once.'
        assert classify_scene_type(prose) == "dialogue"


# --- Pacing Variety ---


class TestCheckPacingVariety:
    def test_varied_pacing_no_warning(self) -> None:
        result = check_pacing_variety("action", ["dialogue", "introspection"])
        assert not result.repetitive

    def test_three_same_type_warns(self) -> None:
        result = check_pacing_variety("action", ["action", "action"])
        assert result.repetitive
        assert "action" in result.suggestion

    def test_two_same_not_three_no_warning(self) -> None:
        result = check_pacing_variety("action", ["dialogue", "action"])
        assert not result.repetitive

    def test_empty_recent_no_warning(self) -> None:
        result = check_pacing_variety("action", [])
        assert not result.repetitive


# --- NarrativeTracker ---


def _make_config() -> StoryConfig:
    return StoryConfig(
        total_acts=3,
        act_boundaries=[
            ActBoundary(act=1, ends_after_scene=10, goal="establish the world"),
            ActBoundary(act=2, ends_after_scene=30, goal="escalate conflicts"),
            ActBoundary(act=3, ends_after_scene=45, goal="resolve everything"),
        ],
        themes=["the cost of power", "bonds forged through suffering"],
        foreshadowing=[
            ForeshadowSeed(id="scar-origin", description="scar glows near dark magic", urgency="high"),
        ],
        tensions=[
            TensionThread(
                id="throne",
                description="Who inherits the throne",
                conflict_type=ConflictType.MAN_VS_MAN,
                characters=["kael", "mira"],
                intensity=0.6,
            ),
        ],
    )


def _make_event_store(tmp_path: Path, scene_count: int = 0, scene_types: list[str] | None = None) -> EventStore:
    store = EventStore(tmp_path / "events.jsonl")
    types = scene_types or []
    for i in range(scene_count):
        scene_type = types[i] if i < len(types) else "action"
        store.append(StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.SCENE_CLASSIFIED,
            data={"scene_type": scene_type, "scene_number": i + 1},
            timestamp=datetime(2026, 1, 1, 0, i),
        ))
    return store


class TestNarrativeTracker:
    def test_state_act_1(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=5)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert state.current_act == 1
        assert state.scene_count == 5
        assert state.act_goal == "establish the world"

    def test_state_act_2(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=15)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert state.current_act == 2
        assert state.act_goal == "escalate conflicts"

    def test_state_act_3(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=35)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert state.current_act == 3

    def test_phase_setup_early_in_act(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=1)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert state.current_phase == ActPhase.SETUP

    def test_phase_climax_near_act_end(self, tmp_path: Path) -> None:
        config = _make_config()
        # Scene 7/10 = 70% progress into act 1 → climax phase
        store = _make_event_store(tmp_path, scene_count=7)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert state.current_phase == ActPhase.CLIMAX

    def test_recent_scene_types_tracked(self, tmp_path: Path) -> None:
        config = _make_config()
        types = ["action", "dialogue", "introspection", "action", "dialogue", "revelation", "transition"]
        store = _make_event_store(tmp_path, scene_count=7, scene_types=types)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert len(state.recent_scene_types) <= 5
        assert state.recent_scene_types[-1] == SceneType.TRANSITION

    def test_prompt_directives_non_empty(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=5)
        tracker = NarrativeTracker(config, store)
        directives = tracker.get_prompt_directives()
        assert "Narrative Context" in directives
        assert "Act 1" in directives
        assert "the cost of power" in directives

    def test_prompt_directives_include_tensions(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=5)
        tracker = NarrativeTracker(config, store)
        directives = tracker.get_prompt_directives()
        assert "throne" in directives

    def test_prompt_directives_include_foreshadowing(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=5)
        tracker = NarrativeTracker(config, store)
        directives = tracker.get_prompt_directives()
        assert "scar-origin" in directives

    def test_record_scene_appends_event(self, tmp_path: Path) -> None:
        config = _make_config()
        store = _make_event_store(tmp_path, scene_count=0)
        tracker = NarrativeTracker(config, store)
        scene_type = tracker.record_scene("He ran and fought in the battle, dodging sword strikes.", store)
        assert scene_type == SceneType.ACTION
        events = list(store.read_all())
        assert len(events) == 1
        assert events[0].type == EventType.SCENE_CLASSIFIED

    def test_default_config_works(self, tmp_path: Path) -> None:
        config = StoryConfig()
        store = _make_event_store(tmp_path, scene_count=0)
        tracker = NarrativeTracker(config, store)
        state = tracker.get_state()
        assert state.current_act == 1
        directives = tracker.get_prompt_directives()
        assert isinstance(directives, str)
