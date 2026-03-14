# NikNovel — AI Story Engine

AI-powered fiction engine with a living world: knowledge graph for relationships, event sourcing for history, YAML for human authoring.

## Stack

- **Language:** Python 3.12+
- **Framework:** Click (CLI)
- **Database:** NetworkX (knowledge graph) + JSONL (event log)
- **Test framework:** pytest
- **Build tool:** pip / pyproject.toml
- **Type checking:** mypy
- **Schema validation:** Pydantic v2
- **YAML parsing:** ruamel.yaml

## Commands

| Command | Purpose |
|---------|---------|
| `/product` | Create or update the development plan (never writes code) |
| `/develop` | Execute the plan — full feature lifecycle per task (works standalone or with product plan) |
| `/review` | Adversarial code review — logic, security, architecture, test quality |
| `/bug` | Quick bug fix (test-first, no spec overhead) |
| `/commit` | Review changes, create a conventional commit, optionally push |
| `/build` | Compile and launch the app (no commit) |
| `/regression` | Run quality checks by tier: `quick` (T1), `related` (T2), or full (T3, default) |
| `/spike` | Time-boxed exploration — validate an approach before committing to a full spec |
| `/init-pipeline` | Bootstrap the pipeline in a new or existing project |
| `/doctor` | Health check — verify pipeline setup, diagnose and fix issues |

## Architecture Rules

- Knowledge graph (NetworkX) is source of truth for "what exists and how it relates"
- Event log (JSONL) is source of truth for "what happened and when"
- Events are appended first, then graph is updated (event log is primary)
- Engine code references AIProvider protocol only — never a concrete provider
- All data boundaries use Pydantic v2 model_dump/model_validate
- No API keys in source code — use config.yaml or environment variables
- Custom exception hierarchy rooted in NikNovelError

## Feature Workflow

**Feature** = logical app capability (e.g., Auth). Always reflects current state. One feature can have multiple specs over time.
**Spec** = development ticket. Multiple per feature (initial build, enhancements, fixes).

All specs follow the lifecycle: SPEC → RED → GREEN → VERIFY → CLOSE (enforced by `/develop`). See `develop.md` for phases, gates, and detailed instructions.

Product index managed by `python3 .claude/scripts/plan.py` — handles status tracking, registry sync, and T2 scoping.

### State Files

```
.specs/
  product.yaml               # Product index — features + spec references (YAML)
  design-system.yaml         # Design tokens + component catalog (YAML — UI projects)
  design-system-reference.yaml # Design system schema (YAML — template)
  architecture.yaml          # Layer definitions, conventions, constraints (YAML)
  architecture-decisions.md  # Decision log (markdown — human-facing)
  registry.yaml              # Entity ownership & status (YAML — on first entity)
  regression-scenarios.yaml  # Regression scenario manifest (YAML — coverage tracking)
  spec-format-reference.yaml # Spec field definitions (YAML — template)
  registry-schema-reference.yaml # Registry schema (YAML — template)
  regression-scenario-reference.yaml # Regression scenario schema (YAML — template)
  features/
    001-auth-basic.yaml      # Full YAML spec (rich format, drives development)
    004-auth-oauth.yaml      # Multiple specs per feature over time
  designs/
    001-login-form.png       # Design references (Figma exports, mockups)
  verify/
    001-AC-1.png             # Screenshots from test scenario verification
```

## Spec Format

See `.specs/spec-format-reference.yaml` for full field reference. Specs are YAML in `.specs/features/NNN-slug.yaml`. Each spec includes a `feature_id` linking it to its parent feature in `product.yaml`.

## Entity Registry

Tracked in `.specs/registry.yaml` — prevents entity conflicts, enables T2 regression. See `.specs/registry-schema-reference.yaml` for schema.

## Architecture Definition

See `product.md`. Optional `.specs/architecture.yaml` for projects with defined layer structure.

## Testing Conventions

- Tests go in: `tests/` (mirrors `src/niknovel/` structure)
- Run tests: `pytest tests/`
- Type check: `mypy src/`
- Write tests FIRST, then implementation

## Enforcement

Two hooks run automatically:
- **typecheck.sh** (PostToolUse) — Type-checks after every file edit
- **stop-gate.sh** (Stop) — Typecheck + build before completion (tests run explicitly in CLOSE T1/T2 and `/bug` step 4)

After ad-hoc changes outside pipeline commands, run `/regression quick` to verify.

Circuit breaker: 3 consecutive failures where the SAME test name or build error (first line of error output) recurs. Resets when:
- A different test/error fails
- User provides guidance
- A fix changes the error message (even if test still fails)

On trigger: STOP. Report (a) failing test/error, (b) 3 fixes attempted, (c) why each failed.

### Live Verification & Regression Scenarios (mandatory)
When `INTERACTION_TEST_CMD` is configured, you MUST run it in every command that references it. See `pipeline.md` for the "never skip" rule and `testing.md` for scenario structure, tiers, and verification fallback chain.

## Anti-Patterns

- Do not rewrite failing tests to make them pass — fix the code
- Do not bypass type system safeguards with language-specific escape hatches (e.g., `any`/`@ts-ignore` in TS, `# type: ignore` in Python, `//nolint` in Go, unnecessary `unsafe` in Rust)
- Do not commit secrets (`.env`, credentials, API keys)
- Do not skip the spec phase for non-trivial features
- Do not modify tests during the implement phase
- Do not skip live verification — if INTERACTION_TEST_CMD is configured, run it
