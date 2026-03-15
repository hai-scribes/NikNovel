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

## 2026-03-15: Event-Sourced World Clock (Separate from Narrative Tracker)
- Context: NarrativeTracker tracks act progression via scene count. Need a world clock for in-world time (hours, days, time-of-day) that governs travel duration and temporal consistency.
- Decision: WorldClock replays TIME_ADVANCED events to compute current time. Orthogonal to NarrativeTracker — scene count drives acts, WorldClock drives world time. Both run after each scene.
- Rationale: Event sourcing means time state is always recomputable. No mutable state to corrupt. Two independent clocks avoid coupling act structure to world time. Scene durations and travel times are independently configurable.
- Status: active

## 2026-03-15: Waypoint-Based Movement (No Teleportation)
- Context: Characters moved instantly between any two locations via location_changed propagation. Need realistic travel that follows routes, takes time, and allows en-route events.
- Decision: MovementEngine uses NetworkX shortest_path on CONNECTED_TO subgraph. Travel is segment-by-segment through waypoints. Each segment advances the world clock. En-route delays extend segment hours.
- Rationale: Pathfinding reuses existing CONNECTED_TO edges (no new data structure). Segment-based travel integrates naturally with scene generation (one scene per segment). Delays are additive — simple model, composable with any event type.
- Status: active

## 2026-03-15: Flask as Optional Dependency for Map Server
- Context: Need an interactive map but core engine must remain dependency-light. Flask adds HTTP/templating but is heavy for a CLI tool.
- Decision: Flask in `[project.optional-dependencies] map = ["flask>=3.0"]`. Core engine imports nothing from flask. Map module is self-contained with graceful error if flask missing.
- Rationale: Users who don't need the map pay zero cost. `pip install niknovel[map]` for map users. Single-file HTML with vanilla JS avoids npm/build tooling entirely.
- Status: active

## 2026-03-15: Circular Auto-Layout Without NumPy
- Context: NetworkX spring_layout requires numpy, which is a heavy dependency. Need auto-layout for locations without explicit coordinates.
- Decision: Simple circular layout using math.cos/math.sin. Locations without (x,y) get evenly-spaced positions on a circle centered at (500,500) with radius 400.
- Rationale: Avoids numpy dependency entirely. Circular layout is deterministic and produces readable maps for small worlds (3-20 locations). Authors can override with explicit coordinates in YAML.
- Status: active
