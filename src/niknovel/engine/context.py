"""Context assembler: selects relevant entities and composes prompts."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import networkx as nx

from niknovel.engine.token_budget import estimate_tokens
from niknovel.events.store import EventStore
from niknovel.graph.store import WorldGraph


@dataclass
class AssembledContext:
    """Assembled context ready for prompt composition."""

    world_context: str
    present_characters: list[dict[str, object]]
    location: dict[str, object]
    recent_events: list[dict[str, object]]
    known_secrets: list[dict[str, object]]
    user_action: str
    narrative_directives: str = ""
    world_time_context: str = ""
    travel_context: str = ""
    token_count: int = 0

    def to_prompt(self) -> str:
        """Compose the structured prompt."""
        sections = []

        sections.append(f"## World\n{self.world_context}")

        char_lines = []
        for c in self.present_characters:
            char_lines.append(
                f"- **{c.get('name', '')}** (id: {c.get('id', '')}): "
                f"traits={c.get('traits', [])}, emotional_state={c.get('emotional_state', '')}"
            )
        sections.append("## Present Characters\n" + "\n".join(char_lines) if char_lines else "## Present Characters\nNone")

        sections.append(
            f"## Location\n**{self.location.get('name', '')}**: {self.location.get('description', '')}"
        )

        event_lines = [f"- {e.get('description', str(e))}" for e in self.recent_events]
        sections.append("## Recent Events\n" + ("\n".join(event_lines) if event_lines else "None"))

        secret_lines = [f"- {s.get('content', '')}" for s in self.known_secrets]
        sections.append("## Known Secrets\n" + ("\n".join(secret_lines) if secret_lines else "None"))

        sections.append(f"## Action\n{self.user_action}")

        if self.world_time_context:
            sections.append(f"## World Time\n{self.world_time_context}")

        if self.travel_context:
            sections.append(f"## Travel Context\n{self.travel_context}")

        if self.narrative_directives:
            sections.append(self.narrative_directives)

        prompt = "\n\n".join(sections)
        self.token_count = estimate_tokens(prompt)
        return prompt


class ContextAssembler:
    """Assembles context from graph and event store for a scene."""

    def __init__(
        self,
        graph: WorldGraph,
        event_store: Optional[EventStore] = None,
        token_budget: int = 4000,
    ) -> None:
        self.graph = graph
        self.event_store = event_store
        self.token_budget = token_budget

    def get_relevant_entities(
        self, character_id: str, location_id: str, max_hops: int = 2
    ) -> list[dict[str, object]]:
        """Get entities within N hops of character and location."""
        undirected = self.graph.graph.to_undirected()
        relevant_ids: set[str] = set()

        for start in [character_id, location_id]:
            if start in undirected:
                lengths = nx.single_source_shortest_path_length(undirected, start, cutoff=max_hops)
                relevant_ids.update(lengths.keys())

        entities = []
        for node_id in relevant_ids:
            if node_id in self.graph.graph:
                data = dict(self.graph.graph.nodes[node_id])
                data["id"] = node_id
                entities.append(data)
        return entities

    def get_recent_events(
        self, relevant_ids: set[str], max_events: int = 20
    ) -> list[dict[str, object]]:
        """Get recent events involving any of the relevant entity IDs."""
        if self.event_store is None:
            return []

        matching: list[dict[str, object]] = []
        for event in self.event_store.read_all():
            data = event.data
            # Check if event involves any relevant entity
            participants = data.get("participant_ids", [])
            character = data.get("character", "")
            location = data.get("location", "")

            involved = False
            if isinstance(participants, list):
                if any(p in relevant_ids for p in participants):
                    involved = True
            if character in relevant_ids:
                involved = True
            if location in relevant_ids:
                involved = True

            if involved:
                event_dict: dict[str, object] = {
                    "id": event.id,
                    "type": event.type.value,
                    "timestamp": event.timestamp.isoformat(),
                }
                event_dict.update(dict(data))
                matching.append(event_dict)

        # Return last N, chronologically ordered
        return matching[-max_events:]

    def assemble(
        self,
        pov_character_id: str,
        location_id: str,
        user_action: str,
        max_hops: int = 2,
    ) -> AssembledContext:
        """Assemble context filtered by POV character's knowledge."""
        # World context
        world_name = self.graph.metadata.get("name", "Unknown World")
        world_context = f"World: {world_name}"

        # Location
        loc_data = self.graph.get_node(location_id) or {}
        location: dict[str, object] = {"id": location_id}
        location.update(loc_data)

        # Get all relevant entities within hops
        entities = self.get_relevant_entities(pov_character_id, location_id, max_hops)
        relevant_ids = {str(e["id"]) for e in entities}

        # Present characters: characters at this location or within hops who are characters
        present_characters: list[dict[str, object]] = []
        for e in entities:
            if e.get("node_type") == "CHARACTER":
                char_data: dict[str, object] = dict(e)
                present_characters.append(char_data)

        # Ensure POV character is always present
        pov_in_list = any(c.get("id") == pov_character_id for c in present_characters)
        if not pov_in_list:
            pov_data = self.graph.get_node(pov_character_id) or {}
            pov_dict: dict[str, object] = {"id": pov_character_id}
            pov_dict.update(pov_data)
            present_characters.insert(0, pov_dict)

        # Knowledge filter: secrets POV character KNOWS
        known_secrets: list[dict[str, object]] = []
        for e in entities:
            if e.get("node_type") == "SECRET":
                secret_id = str(e.get("id", ""))
                if self.graph.graph.has_edge(pov_character_id, secret_id):
                    edge_data = self.graph.graph.edges[pov_character_id, secret_id]
                    if edge_data.get("edge_type") == "KNOWS":
                        known_secrets.append(dict(e))

        # Knowledge filter: events POV character WITNESSED (from graph)
        witnessed_events: list[dict[str, object]] = []
        for e in entities:
            if e.get("node_type") == "EVENT":
                event_id = str(e.get("id", ""))
                if self.graph.graph.has_edge(pov_character_id, event_id):
                    edge_data = self.graph.graph.edges[pov_character_id, event_id]
                    if edge_data.get("edge_type") == "WITNESSED":
                        witnessed_events.append(dict(e))

        # Recent events from event store (also filtered)
        recent_from_store = self.get_recent_events(relevant_ids)

        # Combine: graph events + store events, deduplicate by id
        all_events = witnessed_events + recent_from_store
        seen_ids: set[str] = set()
        recent_events: list[dict[str, object]] = []
        for evt in all_events:
            eid = str(evt.get("id", ""))
            if eid not in seen_ids:
                seen_ids.add(eid)
                recent_events.append(evt)

        context = AssembledContext(
            world_context=world_context,
            present_characters=present_characters,
            location=location,
            recent_events=recent_events,
            known_secrets=known_secrets,
            user_action=user_action,
        )

        # Apply token budget by trimming least relevant entities
        self._apply_token_budget(context, pov_character_id, location_id)

        return context

    def _apply_token_budget(
        self, context: AssembledContext, pov_id: str, location_id: str
    ) -> None:
        """Trim context to fit within token budget."""
        prompt = context.to_prompt()
        tokens = estimate_tokens(prompt)

        if tokens <= self.token_budget:
            context.token_count = tokens
            return

        # Trim secrets first
        while estimate_tokens(context.to_prompt()) > self.token_budget and context.known_secrets:
            context.known_secrets.pop()

        # Trim events
        while estimate_tokens(context.to_prompt()) > self.token_budget and context.recent_events:
            context.recent_events.pop(0)  # Remove oldest first

        # Trim non-essential characters (keep POV and first few)
        while estimate_tokens(context.to_prompt()) > self.token_budget and len(context.present_characters) > 1:
            # Never remove POV character
            for i in range(len(context.present_characters) - 1, -1, -1):
                if context.present_characters[i].get("id") != pov_id:
                    context.present_characters.pop(i)
                    break

        context.token_count = estimate_tokens(context.to_prompt())
