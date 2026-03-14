# AGENTS.md

Cross-tool baseline configuration. Recognized by Claude Code, Codex, Cursor, Gemini CLI, Copilot, and other AI coding agents.

## Build & Test

```bash
# Type check
mypy src/
# Run tests
pytest tests/
# Build (install in editable mode)
pip install -e . --quiet
```

## Project Structure

```
src/niknovel/          # Application source code
  models/              # Pydantic data models (entities, graph types, event types)
  graph/               # Knowledge graph (NetworkX store, import, queries)
  events/              # Event store (append-only JSONL log, snapshots)
  engine/              # Story engine (context assembly, AI providers, generation)
  cli/                 # Click CLI commands
tests/                 # Test files (mirrors src/ structure)
data/example-world/    # Example world YAML files
.specs/                # AI pipeline state (product plan, feature specs)
.claude/               # Claude Code configuration (hooks, commands, rules)
```

## Conventions

- Write tests before implementation (TDD)
- Use GIVEN/WHEN/THEN format for acceptance criteria
- Conventional commits: `feat:`, `fix:`, `refactor:`, `test:`, `chore:`, `docs:`
- No secrets in source code
- Minimum viable implementation — don't over-engineer

## AI Development Pipeline

This project uses a structured AI development pipeline with:
- `/product` — planning (creates `.specs/product.yaml`)
- `/develop` — execution (full feature lifecycle: spec → TDD → implement → verify)
- `/bug` — quick bug fix (test-first, lightweight)
- Automated quality gates via hooks (typecheck per-edit, build+test on stop)

Run `/init-pipeline` to configure build commands for your stack.

See `CLAUDE.md` for full details.

## Codex QA Role

When invoked for QA tasks on this project:
- Read `.specs/features/*.yaml` for acceptance criteria and constraints
- Follow test conventions in `.claude/rules/testing.md`
- Create NEW test files for Codex-generated tests (use a distinguishing name like `*.codex.test.ts` or `*_codex_test.py`). NEVER modify existing test files.
- NEVER modify production code — only write tests and reports
- NEVER modify spec files — only report findings
- Use existing test utilities and helpers (check test files for patterns)
- Respect project conventions in `.claude/rules/patterns.md`
