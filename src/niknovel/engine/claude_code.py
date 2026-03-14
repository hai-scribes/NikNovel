"""Claude Code CLI provider (subprocess-based)."""
from __future__ import annotations

import json
import subprocess
from typing import Type, TypeVar

from pydantic import BaseModel

from niknovel.engine.provider import GenerateResult

T = TypeVar("T", bound=BaseModel)


class ClaudeCodeProvider:
    """AI provider that calls Claude Code CLI as a subprocess."""

    def generate(self, system: str, prompt: str) -> GenerateResult:
        """Generate prose by calling claude -p."""
        full_prompt = f"{system}\n\n{prompt}"
        result = subprocess.run(
            ["claude", "-p", full_prompt, "--output-format", "json"],
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            raise RuntimeError(f"Claude CLI failed: {result.stderr}")

        # Parse response
        try:
            response = json.loads(result.stdout)
            prose = response.get("result", result.stdout)
        except json.JSONDecodeError:
            prose = result.stdout.strip()

        return GenerateResult(
            prose=prose,
            token_usage={"input": len(prompt) // 4, "output": len(prose) // 4},
            model="claude-code",
            raw_response={"stdout": result.stdout},
        )

    def extract_structured(self, system: str, prompt: str, schema: Type[T]) -> T:
        """Extract structured data by prompting for JSON."""
        schema_desc = json.dumps(schema.model_json_schema(), indent=2)
        full_prompt = (
            f"{system}\n\n{prompt}\n\n"
            f"Respond with ONLY valid JSON matching this schema:\n{schema_desc}"
        )
        result = subprocess.run(
            ["claude", "-p", full_prompt],
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            raise RuntimeError(f"Claude CLI failed: {result.stderr}")

        # Extract JSON from response
        text = result.stdout.strip()
        # Try to find JSON in the response
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # Look for JSON block
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(text[start:end])
            else:
                raise ValueError(f"No valid JSON found in response: {text[:200]}")

        return schema.model_validate(data)
