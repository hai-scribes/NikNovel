"""Deterministic structural checks for generated prose."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class DialogueResult:
    """Result of dialogue ratio check."""
    dialogue_ratio: float
    below_threshold: bool


@dataclass
class SensoryResult:
    """Result of sensory detail check."""
    sensory_types: list[str]
    missing_modalities: list[str]


@dataclass
class WordCountResult:
    """Result of word count check."""
    word_count: int
    below_minimum: bool
    above_maximum: bool = False


# Sensory keyword lists
SENSORY_KEYWORDS: dict[str, list[str]] = {
    "visual": ["see", "saw", "look", "watch", "gleam", "glow", "light", "dark", "color", "bright", "shadow", "shimmer", "red", "gold", "golden", "crimson", "pale", "gaze", "stare"],
    "auditory": ["hear", "heard", "sound", "echo", "clang", "whisper", "roar", "thunder", "ring", "clash", "silence", "noise", "voice", "shout", "scream", "cry"],
    "olfactory": ["smell", "scent", "odor", "stench", "aroma", "fragrance", "reek", "whiff"],
    "tactile": ["feel", "felt", "touch", "cold", "warm", "hot", "rough", "smooth", "soft", "hard", "grip", "grasp", "brush"],
    "gustatory": ["taste", "flavor", "sweet", "bitter", "sour", "salty"],
}


def check_dialogue_ratio(prose: str, min_ratio: float = 0.15) -> DialogueResult:
    """Check the ratio of dialogue to total text."""
    words = prose.split()
    total_words = len(words)
    if total_words == 0:
        return DialogueResult(dialogue_ratio=0.0, below_threshold=True)

    # Find quoted text
    dialogue_matches = re.findall(r'"[^"]*"', prose)
    dialogue_words = sum(len(match.split()) for match in dialogue_matches)

    ratio = dialogue_words / total_words
    return DialogueResult(
        dialogue_ratio=round(ratio, 2),
        below_threshold=ratio < min_ratio,
    )


def check_sensory_details(prose: str) -> SensoryResult:
    """Detect which sensory modalities are present."""
    prose_lower = prose.lower()
    found: list[str] = []

    for modality, keywords in SENSORY_KEYWORDS.items():
        if any(kw in prose_lower for kw in keywords):
            found.append(modality)

    all_modalities = list(SENSORY_KEYWORDS.keys())
    missing = [m for m in all_modalities if m not in found]

    return SensoryResult(sensory_types=found, missing_modalities=missing)


def check_word_count(prose: str, min_words: int = 200, max_words: int = 800) -> WordCountResult:
    """Check word count is within acceptable range."""
    count = len(prose.split())
    return WordCountResult(
        word_count=count,
        below_minimum=count < min_words,
        above_maximum=count > max_words,
    )
