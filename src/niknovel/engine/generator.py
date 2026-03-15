"""Story generator: assembled context → prose."""
from __future__ import annotations

from niknovel.engine.context import AssembledContext
from niknovel.engine.provider import AIProvider, GenerateResult


class StoryGenerator:
    """Generates story prose from assembled context using an AI provider."""

    def __init__(
        self,
        provider: AIProvider,
        style: str = "literary fiction",
        pov: str = "third person limited",
    ) -> None:
        self.provider = provider
        self.style = style
        self.pov = pov

    def generate_scene(self, context: AssembledContext) -> GenerateResult:
        """Generate a scene from assembled context."""
        system_prompt = self._build_system_prompt(context)
        user_prompt = context.to_prompt()
        return self.provider.generate(system=system_prompt, prompt=user_prompt)

    def _build_system_prompt(self, context: AssembledContext) -> str:
        """Build the system prompt with style and voice constraints."""
        lines = [
            f"You are a fiction narrator writing in the style of {self.style}.",
            f"Use {self.pov} point of view.",
            "",
            "Rules:",
            "- Write vivid, engaging prose with sensory details.",
            "- Include dialogue that reflects each character's voice.",
            "- The POV character can only perceive what they know and sense.",
            "- Do not reveal secrets the POV character doesn't know.",
            "- Advance the scene based on the user's action.",
            "- Keep the response between 200-800 words.",
        ]

        # Add character voice constraints
        for char in context.present_characters:
            voice = char.get("voice_style", "")
            if voice:
                lines.append(f"- {char.get('name', '')} speaks in a {voice} manner.")

        if context.narrative_directives:
            lines.append("")
            lines.append(context.narrative_directives)

        return "\n".join(lines)
