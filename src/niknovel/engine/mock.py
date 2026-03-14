"""Mock AI provider for testing."""
from __future__ import annotations

from typing import Type, TypeVar

from pydantic import BaseModel

from niknovel.engine.provider import GenerateResult

T = TypeVar("T", bound=BaseModel)


class MockProvider:
    """Deterministic AI provider for testing."""

    def __init__(
        self,
        canned_prose: str = "",
        canned_structured: dict[str, object] | None = None,
    ) -> None:
        self.canned_prose = canned_prose
        self.canned_structured = canned_structured or {}
        self.last_system: str = ""
        self.last_prompt: str = ""

    def generate(self, system: str, prompt: str) -> GenerateResult:
        """Return canned prose response."""
        self.last_system = system
        self.last_prompt = prompt
        return GenerateResult(
            prose=self.canned_prose,
            token_usage={"input": len(prompt) // 4, "output": len(self.canned_prose) // 4},
            model="mock",
        )

    def extract_structured(self, system: str, prompt: str, schema: Type[T]) -> T:
        """Return canned structured data validated against schema."""
        self.last_system = system
        self.last_prompt = prompt
        return schema.model_validate(self.canned_structured)
