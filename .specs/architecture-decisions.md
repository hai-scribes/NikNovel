## 2026-03-14: Hybrid Knowledge Graph + Event Sourcing Architecture
- Context: Need to build an AI story engine that maintains a living world with hundreds of characters, complex relationships, and evolving history — while keeping token usage efficient and prose quality high.
- Decision: Combine Knowledge Graph (Approach C) for relationship queries with Event Sourcing (Approach D) for history tracking. Use YAML authoring layer (Approach A) for human-editable world creation. Skip multi-agent simulation (Approach B) for v1.
- Rationale: Graph answers "who relates to whom" via traversal. Event log answers "what happened when" via replay. Knowledge = graph path existence (clean, queryable). Only 2 API calls per scene (not 7+ for multi-agent). Scales to 500+ characters. YAML keeps world human-editable.
- Status: active

## 2026-03-14: NetworkX + JSONL for Prototype (Zero Infrastructure)
- Context: Full graph database (Neo4j) and event store add infrastructure complexity for a prototype.
- Decision: Use NetworkX (in-memory, JSON-serialized) for graph and JSONL file for event log. Swap to Neo4j and proper event store when scaling.
- Rationale: Validates architecture with zero infrastructure. NetworkX handles graph queries natively. JSONL is append-only by nature. Both serialize to simple files on disk.
- Status: active

## 2026-03-14: Swappable AI Provider Pattern
- Context: Need to support development (Claude Code CLI), testing (mock), and production (Anthropic API) without changing engine code.
- Decision: AIProvider Protocol with three implementations: ClaudeCodeProvider (subprocess), AnthropicAPIProvider (SDK), MockProvider (deterministic).
- Rationale: Early dev uses Claude Code CLI (no API key needed). Tests use MockProvider (free, instant, deterministic). Production uses Anthropic API (full control: temperature, model, structured output). Swap with one config line.
- Status: active

## 2026-03-14: Python 3.12+ with Pydantic v2
- Context: Need a language that supports rapid prototyping, has strong AI/ML ecosystem, and enforces data validation for complex world state.
- Decision: Python 3.12+ with Pydantic v2 for schema validation, Click for CLI, pytest + mypy for quality.
- Rationale: Python is the natural choice for AI-heavy projects. Pydantic v2 provides runtime validation + JSON serialization. mypy catches type errors before runtime. Click is the standard for Python CLIs.
- Status: active
