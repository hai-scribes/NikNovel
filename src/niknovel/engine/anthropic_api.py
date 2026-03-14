"""Anthropic API provider (SDK-based)."""
from __future__ import annotations

import json
from typing import Type, TypeVar

import anthropic
from pydantic import BaseModel

from niknovel.engine.provider import GenerateResult

T = TypeVar("T", bound=BaseModel)


class AnthropicAPIProvider:
    """AI provider using the Anthropic SDK."""

    def __init__(
        self,
        model: str = "claude-sonnet-4-20250514",
        api_key: str = "",
        temperature: float = 0.85,
        max_tokens: int = 4096,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.client = anthropic.Anthropic(api_key=api_key)

    def generate(self, system: str, prompt: str) -> GenerateResult:
        """Generate prose via Anthropic messages API."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )

        prose = ""
        if response.content:
            first_block = response.content[0]
            if hasattr(first_block, "text"):
                prose = first_block.text
        return GenerateResult(
            prose=prose,
            token_usage={
                "input": response.usage.input_tokens,
                "output": response.usage.output_tokens,
            },
            model=response.model,
            raw_response={"id": response.id},
        )

    def extract_structured(self, system: str, prompt: str, schema: Type[T]) -> T:
        """Extract structured data via tool_use."""
        schema_json = schema.model_json_schema()
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            tools=[{
                "name": "extract",
                "description": "Extract structured data",
                "input_schema": schema_json,
            }],
            tool_choice={"type": "tool", "name": "extract"},
        )

        for block in response.content:
            if block.type == "tool_use":
                return schema.model_validate(block.input)

        raise ValueError("No tool_use block in response")
