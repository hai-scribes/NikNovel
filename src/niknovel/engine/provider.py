"""AI Provider protocol and GenerateResult."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, Type, TypeVar, runtime_checkable

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class GenerateResult:
    """Result from an AI generation call."""

    prose: str
    token_usage: dict[str, int]
    model: str
    raw_response: dict[str, object] = field(default_factory=dict)


@runtime_checkable
class AIProvider(Protocol):
    """Protocol for AI providers (Claude Code CLI, Anthropic API, Mock)."""

    def generate(self, system: str, prompt: str) -> GenerateResult:
        """Generate prose from a system prompt and user prompt."""
        ...

    def extract_structured(self, system: str, prompt: str, schema: Type[T]) -> T:
        """Extract structured data matching a Pydantic schema."""
        ...
