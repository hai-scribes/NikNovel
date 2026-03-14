"""Tests for Feature 5: AI Provider & Story Generator."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel

from niknovel.engine.context import AssembledContext


class SampleSchema(BaseModel):
    """Test schema for structured extraction."""
    name: str
    score: float


def _make_context() -> AssembledContext:
    return AssembledContext(
        world_context="World: Testeros",
        present_characters=[
            {"id": "arya", "name": "Arya Stark", "traits": ["brave"], "emotional_state": "determined"}
        ],
        location={"id": "throne_room", "name": "Throne Room", "description": "The Iron Throne"},
        recent_events=[{"id": "e1", "description": "Battle"}],
        known_secrets=[{"id": "s1", "content": "A secret"}],
        user_action="confront Cersei",
    )


# AC-1: AIProvider protocol defines the interface
def test_provider_protocol() -> None:
    from niknovel.engine.provider import AIProvider, GenerateResult

    # Check that AIProvider is a Protocol with the right methods
    import typing
    assert hasattr(AIProvider, "generate")
    assert hasattr(AIProvider, "extract_structured")

    # GenerateResult has required fields
    result = GenerateResult(prose="test", token_usage={"input": 10, "output": 20}, model="test-model", raw_response={})
    assert result.prose == "test"
    assert result.token_usage == {"input": 10, "output": 20}
    assert result.model == "test-model"


# AC-2: MockProvider returns deterministic responses
def test_mock_provider_generate() -> None:
    from niknovel.engine.mock import MockProvider
    from niknovel.engine.provider import GenerateResult

    provider = MockProvider(canned_prose="The throne room was silent.")
    result = provider.generate(system="You are a narrator.", prompt="Describe the scene.")

    assert isinstance(result, GenerateResult)
    assert result.prose == "The throne room was silent."
    assert "input" in result.token_usage
    assert "output" in result.token_usage


# AC-3: MockProvider returns structured data
def test_mock_provider_structured() -> None:
    from niknovel.engine.mock import MockProvider

    provider = MockProvider(
        canned_prose="",
        canned_structured={"name": "test", "score": 0.95},
    )
    result = provider.extract_structured(
        system="Extract data.",
        prompt="Parse this.",
        schema=SampleSchema,
    )
    assert isinstance(result, SampleSchema)
    assert result.name == "test"
    assert result.score == 0.95


# AC-4: ClaudeCodeProvider calls CLI subprocess
def test_claude_code_provider_subprocess() -> None:
    from niknovel.engine.claude_code import ClaudeCodeProvider

    provider = ClaudeCodeProvider()

    # Mock subprocess to avoid actually calling claude CLI
    with patch("niknovel.engine.claude_code.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            stdout='{"result": "The scene unfolded dramatically."}',
            returncode=0,
        )
        result = provider.generate(system="Narrator", prompt="Describe the scene")

    assert result.prose is not None
    assert len(result.prose) > 0
    mock_run.assert_called_once()
    # Verify it called claude -p
    call_args = mock_run.call_args
    cmd = call_args[0][0] if call_args[0] else call_args[1].get("args", [])
    assert any("claude" in str(c) for c in cmd)


# AC-5: AnthropicAPIProvider calls SDK
def test_anthropic_provider_sdk() -> None:
    from niknovel.engine.anthropic_api import AnthropicAPIProvider

    provider = AnthropicAPIProvider(model="claude-sonnet-4-20250514", api_key="test-key")

    with patch("niknovel.engine.anthropic_api.anthropic") as mock_anthropic:
        mock_client = MagicMock()
        mock_anthropic.Anthropic.return_value = mock_client
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="Generated prose here.")]
        mock_response.usage.input_tokens = 100
        mock_response.usage.output_tokens = 50
        mock_response.model = "claude-sonnet-4-20250514"
        mock_client.messages.create.return_value = mock_response

        # Re-create provider to use mocked anthropic
        provider = AnthropicAPIProvider(model="claude-sonnet-4-20250514", api_key="test-key")
        result = provider.generate(system="Narrator", prompt="Describe")

    assert result.prose == "Generated prose here."
    assert result.token_usage["input"] == 100
    assert result.token_usage["output"] == 50


# AC-6: Story generator produces prose from context
def test_story_generator_produces_prose() -> None:
    from niknovel.engine.generator import StoryGenerator
    from niknovel.engine.mock import MockProvider

    provider = MockProvider(canned_prose="Arya drew her sword, eyes locked on the queen.")
    generator = StoryGenerator(provider)
    context = _make_context()

    result = generator.generate_scene(context)
    assert result.prose == "Arya drew her sword, eyes locked on the queen."

    # Verify the prompt included context sections
    last_prompt = provider.last_prompt
    assert "Arya Stark" in last_prompt
    assert "Throne Room" in last_prompt
    assert "confront Cersei" in last_prompt


# AC-7: Story generator includes style constraints in system prompt
def test_story_generator_system_prompt() -> None:
    from niknovel.engine.generator import StoryGenerator
    from niknovel.engine.mock import MockProvider

    provider = MockProvider(canned_prose="prose")
    generator = StoryGenerator(
        provider,
        style="dark fantasy",
        pov="third person limited",
    )
    context = _make_context()
    generator.generate_scene(context)

    system_prompt = provider.last_system
    assert "dark fantasy" in system_prompt
    assert "third person limited" in system_prompt


# AC-8: Provider selection from config
def test_provider_from_config(tmp_path: Path) -> None:
    from niknovel.engine.config import create_provider_from_config
    from niknovel.engine.mock import MockProvider
    from ruamel.yaml import YAML

    yaml = YAML()
    config_path = tmp_path / "config.yaml"
    yaml.dump({"ai_provider": "mock"}, config_path)

    provider = create_provider_from_config(config_path)
    assert isinstance(provider, MockProvider)
