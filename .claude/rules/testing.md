# Testing Conventions

<!-- Living document — auto-appended by /develop retrospectives. Keep under 50 lines per section. -->
<!-- Skeleton — fill in per-project conventions after /init-pipeline -->

## Test File Location
<!-- e.g., src/__tests__/*.test.ts, tests/, *_test.go -->

## Test Naming
<!-- e.g., "should <expected behavior> when <condition>" -->

## Test Structure
- Arrange: Set up preconditions
- Act: Execute the behavior under test
- Assert: Verify the outcome

## What to Test
- Public API behavior (inputs → outputs)
- Edge cases and error paths
- Integration points (database, APIs, file system)

## Test Priority (highest value first)

| Priority | Layer | Why | Mocks needed |
|----------|-------|-----|-------------|
| 1 | Schema / Validation | Deterministic, no deps, AI excels here | None |
| 2 | Utility functions | Pure logic, easy to test | None |
| 3 | API / Handlers | Core business logic | Mock storage |
| 4 | Storage helpers | Data access correctness | Mock DB |
| 5 | UI Components | Most mock-heavy, AI struggles most here | Mock everything |

Start tests at the top of this table. Only move down when higher layers are covered.

**What to skip entirely:**
- Template/boilerplate files (layouts, configs)
- Thin wrappers that only delegate to another function
- Generated code (types from schemas, route manifests)

## What NOT to Test
- Private implementation details
- Framework internals
- Trivial getters/setters

## Regression Tiers

| Tier | Name | Scope | When |
|------|------|-------|------|
| T1 | Feature | Feature's unit tests + regression scenarios covering this feature | After every feature (automatic) |
| T2 | Related | T1 + regression scenarios covering related features | After every feature (automatic) |
| T3 | Full | All unit tests + all regression scenarios + typecheck + build + quality checks | Before release, on demand via `/regression` |

T2 scope is determined dynamically from `.specs/registry.yaml`:
1. Current feature's `requires` → find owning specs → include their tests
2. Current feature's `creates` → find specs that `require` these entities → include their tests
3. Current feature's `dependencies` → include those features' tests

**AC ownership for regression scoping:**
ACs must live in the feature spec they test. Cross-cutting specs cover only infrastructure. This ensures regression scenarios can correctly map coverage to features.

## Mocking Strategy
<!-- e.g., mock external services, don't mock internal modules -->

## Unit Test Quality

Every unit test MUST exercise the AC's `when` action and assert the AC's `then` outcome with a specific value.

### Unit test anti-patterns
- **Existence-only assertion:** `toBeDefined()`, `toBeTruthy()`, `assertIsNotNone()`, `!= nil` — assert the specific expected value instead
- **Mocking the subject:** Mocking the module/function under test instead of its dependencies — test the real code, mock what it depends on
- **Implementation testing:** Checking internal state or private methods instead of the AC's observable outcome
- **Missing action:** Setting up state and checking a static result without exercising the AC's `when` action

A valid unit test MUST call/trigger the action described in `when` and assert the specific result described in `then`. Checking that something exists or is truthy is setup, not verification.

## Test Scenario Verification (V2) — Scenario-First

During Phase: VERIFY (V2), write regression scenarios directly — not throwaway per-feature tests. Check existing scenarios in `.specs/regression-scenarios.yaml` first: if one shares this feature's setup context, extend it. Otherwise create a new scenario designed as a natural user flow. This eliminates the write-then-delete cycle where per-feature tests get absorbed into scenarios during Integration Check.

Scenarios use `INTERACTION_TEST_CMD`, not `TEST_CMD`. Do not run in the stop-gate.

### Test scenario structure (mandatory)

Every test scenario MUST follow the AC's given/when/then:
```
# AC-1: <title>
# GIVEN: <from spec>
setup_precondition()        # e.g., navigate, seed data, authenticate

# WHEN: <from spec>
perform_action()            # e.g., click button, POST endpoint, run command

# THEN: <from spec>
assert_specific_outcome()   # e.g., verify message text, check DB row, validate stdout
```

### Test scenario anti-patterns
- **Presence-only test:** Asserts element/endpoint exists but never interacts with it
- **Navigation-only test:** Loads a page/starts a server and checks it didn't crash
- **Missing WHEN:** Sets up preconditions but never performs the user action
- **Missing THEN:** Performs the action but only checks "no error" instead of the AC's expected outcome
- **Generic assertions:** "page loads successfully" or "status 200" when the AC specifies a concrete outcome

A valid test scenario MUST perform the action (WHEN) and verify the specific outcome (THEN). Element existence checks are setup, not verification.

### Relationship to unit tests
| Aspect | Unit (`TEST_CMD`) | Test Scenarios / Regression (`INTERACTION_TEST_CMD`) |
|--------|-------------------|------------------------------------------------------|
| Tests | Logic in isolation | Features against running product |
| Speed | Fast (ms) | Slow (seconds) |
| Stop-gate | No (typecheck+build only) | No |
| Regression | All tiers | All tiers (via regression scenarios) |
| Written during | Phase: RED | Phase: VERIFY (V2) |
| Mocking | As needed | None — real app |

## Regression Scenarios

Regression scenarios are E2E test flows that cover multiple features in a single efficient run.
They are designed during the Integration Check (after a development round) and tracked in `.specs/regression-scenarios.yaml`.

### Why scenarios instead of per-feature tests
- Per-feature E2E tests often can't run alone (need auth, setup, shared state)
- Repeatedly opening/closing app to test different features on the same screen is wasteful
- Scenarios model real user flows — sign up → navigate → interact → verify

### Scenario design principles
- Group features that share setup context (same screen, auth level, data)
- Order as natural user flows, not arbitrary feature sequences
- One scenario can cover multiple features if the flow is logical
- Don't force unrelated features together — readability > coverage density
- Each scenario must be independently runnable (includes its own setup)
- Consolidate features that share a natural sequential flow (output of one = input of next). Keep unrelated features in separate files.

### Scenario Efficiency

**Setup helpers:** Extract repeated setup (auth, navigation, data seeding) into reusable helpers alongside test files. Scenario files import helpers — never duplicate raw setup that a helper already covers.

**Reset budget:** Only reset when the test genuinely needs clean state. If the next test can use the previous test's state as its precondition, skip reset. When reset IS needed, prefer once per file (beforeAll/setup) over once per test (beforeEach).

**Anti-patterns (fix on sight):**
- **Raw setup duplication:** Two+ test files with the same inline setup sequence — extract a helper
- **Per-test reset:** Calling reset/cleanup between individual tests when state could carry forward
- **One-assert scenarios:** A scenario file with a single assertion — this is a unit test, not a scenario

### Relationship to tiers
| Tier | What runs |
|------|-----------|
| T1 | Scenarios covering the current feature |
| T2 | Scenarios covering current + related features |
| T3 | All scenarios |

### Scenario lifecycle
1. **Created** during V2 (scenario-first) — written as regression scenarios from the start
2. **Extended** during V2 of later features that share setup context with an existing scenario
3. **Consolidated** during Integration Check — review for redundancy, merge overlapping scenarios, extract shared helpers
4. **Marked needs-update** when a covered feature is revised or cut
5. **Replaced** when a better flow design emerges

### Regression failure triage
When a regression scenario fails after a new feature is developed:
- **Expected change:** The failure involves UI/code/flow changed by the current feature → update scenario to match
- **Real regression:** The failure is in untouched code/flow → fix the implementation
- **Ambiguous:** Use Codex QA to help determine if the change should affect the scenario

## Verification Fallback Chain

When a command says "Run verification", follow this decision tree:

1. `$INTERACTION_TEST_CMD` configured → use it (regression scenarios run via `bash .claude/hooks/regression-runner.sh`)
2. Project has runnable artifact → manual verification:
   - [ ] Start the app/server/CLI
   - [ ] Interact with the affected feature
   - [ ] Verify expected behavior
   - [ ] Check for errors in output/logs
   - [ ] Stop the server
3. No runnable artifact → skip
