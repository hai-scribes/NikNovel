"""Narrative tracker: deterministic story structure awareness."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from niknovel.engine.structural_checks import classify_scene_type
from niknovel.events.store import EventStore
from niknovel.models.event_types import EventType, StoryEvent
from niknovel.models.narrative import (
    ActPhase,
    NarrativeState,
    SceneType,
    StoryConfig,
)


class NarrativeTracker:
    """Computes narrative state from config + event history. No AI calls."""

    def __init__(self, config: StoryConfig, event_store: EventStore) -> None:
        self.config = config
        self.event_store = event_store

    def get_state(self) -> NarrativeState:
        """Compute current narrative state from SCENE_CLASSIFIED events."""
        scene_events = list(
            self.event_store.filter(event_type=EventType.SCENE_CLASSIFIED)
        )
        scene_count = len(scene_events)

        current_act = self._compute_act(scene_count)
        current_phase = self._compute_phase(scene_count, current_act)
        act_goal = self._get_act_goal(current_act)

        recent_types: list[SceneType] = []
        for evt in scene_events[-5:]:
            raw = evt.data.get("scene_type", "transition")
            try:
                recent_types.append(SceneType(str(raw)))
            except ValueError:
                recent_types.append(SceneType.TRANSITION)

        return NarrativeState(
            scene_count=scene_count,
            current_act=current_act,
            current_phase=current_phase,
            act_goal=act_goal,
            recent_scene_types=recent_types,
        )

    def get_prompt_directives(self) -> str:
        """Build ~150 token directive string for the system prompt."""
        state = self.get_state()
        lines = ["## Narrative Context"]

        # Act/phase/scene info
        act_end = self._get_act_end(state.current_act)
        act_end_str = f"/~{act_end}" if act_end else ""
        phase_label = state.current_phase.value.replace("_", " ")
        lines.append(
            f"- Act {state.current_act}, {phase_label} "
            f"(scene {state.scene_count}{act_end_str}). "
            f"Goal: {state.act_goal}." if state.act_goal else
            f"- Act {state.current_act}, {phase_label} "
            f"(scene {state.scene_count}{act_end_str})."
        )

        # Pacing
        if state.recent_scene_types:
            type_names = [t.value for t in state.recent_scene_types]
            lines.append(f"- Recent pacing: [{', '.join(type_names)}].")

        # Tensions
        if self.config.tensions:
            tension_parts = []
            for t in self.config.tensions:
                conflict = t.conflict_type.value.replace("_", " ")
                tension_parts.append(
                    f'"{t.id}" ({conflict}, intensity {t.intensity})'
                )
            lines.append(f"- Active tensions: {', '.join(tension_parts)}.")

        # Foreshadowing
        if self.config.foreshadowing:
            seed_parts = []
            for f in self.config.foreshadowing:
                seed_parts.append(f'"{f.id}" ({f.urgency} urgency)')
            lines.append(
                f"- Unresolved foreshadowing: {', '.join(seed_parts)}."
            )

        # Themes
        if self.config.themes:
            quoted = [f'"{t}"' for t in self.config.themes]
            lines.append(f"- Themes: {', '.join(quoted)}.")

        return "\n".join(lines)

    def record_scene(self, prose: str, event_store: EventStore) -> SceneType:
        """Classify prose and append a SCENE_CLASSIFIED event."""
        type_str = classify_scene_type(prose)
        scene_type = SceneType(type_str)

        current_count = len(
            list(event_store.filter(event_type=EventType.SCENE_CLASSIFIED))
        )

        event = StoryEvent(
            id=str(uuid.uuid4()),
            type=EventType.SCENE_CLASSIFIED,
            data={
                "scene_type": scene_type.value,
                "scene_number": current_count + 1,
            },
            timestamp=datetime.now(tz=timezone.utc),
        )
        event_store.append(event)
        return scene_type

    def _compute_act(self, scene_count: int) -> int:
        """Determine current act from scene count and boundaries."""
        if not self.config.act_boundaries:
            return 1
        for boundary in sorted(
            self.config.act_boundaries, key=lambda b: b.ends_after_scene
        ):
            if scene_count <= boundary.ends_after_scene:
                return boundary.act
        # Past all boundaries — last act
        return self.config.act_boundaries[-1].act

    def _compute_phase(self, scene_count: int, current_act: int) -> ActPhase:
        """Determine phase within the current act."""
        act_start = 0
        act_end = 0
        for boundary in sorted(
            self.config.act_boundaries, key=lambda b: b.ends_after_scene
        ):
            if boundary.act == current_act:
                act_end = boundary.ends_after_scene
                break
            act_start = boundary.ends_after_scene

        if act_end == 0:
            return ActPhase.SETUP

        act_length = act_end - act_start
        if act_length <= 0:
            return ActPhase.SETUP

        progress = (scene_count - act_start) / act_length

        if progress <= 0.2:
            return ActPhase.SETUP
        elif progress <= 0.6:
            return ActPhase.RISING_ACTION
        elif progress <= 0.8:
            return ActPhase.CLIMAX
        elif progress <= 0.95:
            return ActPhase.FALLING_ACTION
        else:
            return ActPhase.RESOLUTION

    def _get_act_goal(self, act: int) -> str:
        """Get the goal for the given act."""
        for boundary in self.config.act_boundaries:
            if boundary.act == act:
                return boundary.goal
        return ""

    def _get_act_end(self, act: int) -> int:
        """Get the ending scene number for the given act."""
        for boundary in self.config.act_boundaries:
            if boundary.act == act:
                return boundary.ends_after_scene
        return 0
