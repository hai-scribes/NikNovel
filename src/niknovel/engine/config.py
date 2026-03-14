"""Configuration loading and provider factory."""
from __future__ import annotations

import os
from pathlib import Path

from ruamel.yaml import YAML

from niknovel.engine.provider import AIProvider


def create_provider_from_config(config_path: Path) -> AIProvider:
    """Create an AI provider based on config.yaml settings."""
    yaml = YAML()
    data = yaml.load(config_path)

    provider_type = data.get("ai_provider", "mock")

    if provider_type == "mock":
        from niknovel.engine.mock import MockProvider
        return MockProvider()

    elif provider_type == "claude_code":
        from niknovel.engine.claude_code import ClaudeCodeProvider
        return ClaudeCodeProvider()

    elif provider_type == "anthropic_api":
        from niknovel.engine.anthropic_api import AnthropicAPIProvider
        anthropic_config = data.get("anthropic", {})
        api_key = anthropic_config.get("api_key", os.environ.get("ANTHROPIC_API_KEY", ""))
        return AnthropicAPIProvider(
            model=anthropic_config.get("model", "claude-sonnet-4-20250514"),
            api_key=api_key,
            temperature=anthropic_config.get("temperature", 0.85),
        )

    else:
        raise ValueError(f"Unknown ai_provider: {provider_type}")
