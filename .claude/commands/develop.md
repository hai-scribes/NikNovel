You are the execution command. You read the development plan and build each feature through its full lifecycle: spec → TDD → implement → verify. You own the entire process.

The user's request: $ARGUMENTS

---

## Quick Reference

Phases: SPEC → RED → GREEN → VERIFY → CLOSE
Resume: Check spec `progress` field to determine current phase.
Standalone: No product plan? Skip Phase 0-1, go to SPEC.
plan.py fallback: If any `plan.py` command fails, read `product.yaml` and `registry.yaml` directly — they are simple YAML. Report: "plan.py unavailable — reading YAML directly."

---

## Phase 0: Read Plan & Resume

**Pre-flight:** Source `.claude/hooks/config.env`. If it is empty or contains `{{` placeholder tokens: **STOP** — "Pipeline not configured. Run `/init-pipeline` first."

Run `python3 .claude/scripts/plan.py status`.

**If product.yaml doesn't exist AND no arguments provided:** "No plan found. Run `/product` first to create a development plan, or pass a feature description directly: `/develop Add user authentication`."

**If product.yaml doesn't exist BUT arguments describe a feature:** Skip Phase 0-1 entirely. Treat the arguments as a single feature request and go directly to Phase: SPEC. This is standalone mode.

**If product.yaml exists:** The status command shows the overview. Present it to the user.

**Detect in-progress specs:** If the status output shows any `*` (in-progress) specs, check for their spec file in `.specs/features/`. Read the spec's `progress` field to determine where work left off. Offer to resume.

---

## Phase 1: Determine Work

Identify which specs to execute:

**No arguments:** All specs not marked `done`, in dependency order. Use `python3 .claude/scripts/plan.py next` to find the next actionable spec.
**Specific feature IDs** (e.g., `#3` or `#3,#4,#5`): All pending specs for those features.
  - Validate dependencies: run `python3 .claude/scripts/plan.py registry-check <spec-id>` for each.
**Feature description (no product plan):** Already handled in Phase 0 — standalone mode.

Check for features marked `revised`:
1. Read the existing spec and the feature's change notes
2. For each existing AC:
   - **UNCHANGED:** AC text matches and the feature change doesn't affect it
   - **MODIFIED:** AC exists but its given/when/then needs updating per the change
   - **REMOVED:** AC is no longer relevant to the revised feature
3. Identify **NEW** ACs needed for the revised scope
4. Only rewrite tests for MODIFIED and NEW ACs. REMOVED AC tests are deleted. UNCHANGED AC tests are kept as-is.

Present the execution plan and wait for user confirmation.

---

## Development Cycle

For each spec in the execution order, run through all phases below.

### Phase: SPEC

**If resuming:** Read the existing `.specs/features/NNN-slug.yaml`. Check `progress` field. Skip to Phase: RED (tests not written) or Phase: GREEN (tests exist, ACs remain).

**For new specs:**

1. Run `python3 .claude/scripts/plan.py start-spec <id>` to mark it in-progress.
2. Enter plan mode. Explore the codebase to understand what needs to change.
3. **Pre-spec clarification** — Before writing the YAML, run a focused clarification round to surface ambiguities proactively (cheaper to fix now than after implementation):
   a. Review the feature description and your exploration findings
   b. Identify gaps: edge cases, error handling, user expectations, boundary conditions that aren't specified
   c. Ask the user targeted questions **one at a time**, using multiple-choice options when possible
   d. For non-trivial features, explore 2-3 alternative approaches and present trade-offs before committing
   e. Skip this step only for trivial features where the scope is unambiguous
4. Create tasks (TaskCreate) for each acceptance criterion.
5. Write `.specs/features/<slug>.yaml` using the **exact slug from the product.yaml index entry** (prevents index→file mismatch). Read `.specs/spec-format-reference.yaml` for field definitions. Must include `feature_id`.
6. **AC ownership rule:** Each AC must live in the feature spec it tests. Do NOT consolidate feature ACs into a cross-cutting spec. Cross-cutting specs only cover infrastructure concerns (test framework setup, shared fixtures). Business-logic ACs belong in their feature spec — this is required for regression scenario scoping to work correctly.

7. **[IF feature has UI component] Design Phase:**

   Read `.specs/design-foundations.yaml` for complete design guidelines, principles, and specifications.

   Both paths below produce the **same output** — the only difference is who fills in the design system.

   a. Read `.specs/design-system.yaml`. If missing:
      - Analyze current codebase for existing UI components, styles, colors, spacing
      - If UI code exists: extract into design-system.yaml (source: `extracted`)
      - If no UI code: create from scratch using `.specs/design-foundations.yaml` (source: `created`)
      - Present to user for approval before proceeding

   b. **Design provided** (mockup, screenshot, or design file referenced in spec):
      - Study the provided design thoroughly
      - Extract component map: every UI element in the design → map to:
        - Existing component in design-system.yaml → reuse (record in `design.components`)
        - New component not in design-system.yaml → add to design-system.yaml AND `design.components`
      - Document layout in `design.wireframe` (describe what the design shows, don't invent)
      - Document interactions in `design.interaction_notes` (what's visible in design)
      - AI fills in missing parts the design doesn't show:
        - Loading states, error states, empty states → add to `design.interaction_notes`
        - Mark these as `ai_added: true` so user can review
      - **UX review:** If the design violates `.specs/design-foundations.yaml` principles:
        - List each issue with explanation and suggested fix
        - **WARN the user. Do NOT auto-change the design.** User decides.
      - **Rule: Do not create UI elements the design doesn't show** (except the filled-in states above)

   c. **No design provided:**
      - Search codebase for existing screens, components, and UI patterns
      - Design the UI using `.specs/design-foundations.yaml` knowledge + design-system.yaml components:
        - Produce textual wireframe for each affected screen/view
        - List components needed (reuse from design-system.yaml first, new only when needed)
        - Define all interaction notes: for each user action → loading, success, error, empty state
      - Review against design-foundations.yaml — fix violations in the design
      - New components needed → add to design-system.yaml
      - **Present the design to user during spec review** — user approves or requests changes

   d. Store in spec YAML (same structure regardless of path):
      - `design.source`: `provided` or `none`
      - `design.wireframe` — layout description
      - `design.components` — component list, each mapped to design-system.yaml entry
      - `design.interaction_notes` — trigger/feedback/error/empty_state for each action

   e. **[IF design file provided]:** Copy/export design images to `.specs/designs/`. If design source is accessible via MCP tools, use available tools to fetch and study the design.

   **Design system status lifecycle:**
   - Phase: SPEC (Design Phase) → add new components to design-system.yaml with `status: planned`
   - Phase: GREEN (Component Resolution) → implement component, set `status: implemented`, fill `source` path
   - Integration Check → verify all `planned` components are actually implemented, fix stale entries

### Gate: Spec Completeness

Read and execute `.claude/rules/spec-gate.md`. Report each check pass/fail.

### CHECKPOINT: Spec Review

Present the spec to the user. **STOP. Do not write tests until the user approves or requests changes.** The user may approve, request changes, or reject (mark as `deferred`, skip to next feature).

### Codex Spec Review (automated, after user approval)

Run Codex QA: `spec-review <SPEC_SLUG>`. If Codex unavailable: read `.claude/codex/prompts/spec-review.md`, re-read the spec from disk, and perform the review yourself with adversarial framing. Tag findings `[self-review]`. HIGH findings → update spec and re-run gate. MEDIUM → evaluate, update if valid. Skip LOW. If spec ACs changed, re-prompt user.

---

### Phase: RED (TDD)

Write failing tests BEFORE any implementation code:

1. Write test files for each acceptance criterion (1:1 mapping AC → test)
2. Run the tests to confirm they ALL fail
3. If any test passes before implementation, the test is wrong — rewrite it
4. Update the spec file status to `in-progress`

**Important:** Do not write implementation code in this phase. Tests only.

**Unit test anti-patterns (any of these = test is INVALID, rewrite it):**
- Asserting only existence/truthiness (`toBeDefined()`, `toBeTruthy()`, `not.toBeNull()`, `assertIsNotNone()`, `!= nil`) — assert the specific value from the AC's `then` field
- Mocking the module/function under test — mock dependencies, not the subject
- Testing implementation details (internal state, private methods) instead of the AC's observable outcome
- Missing the AC's `when` action — test must exercise the action, not just set up state and check a static result

### Gate: Red Verification

**MUST VERIFY:**
1. `[CHECK]` Tests written for every AC (1:1 mapping)
2. `[CHECK]` Each test asserts the specific outcome from its AC's `then` field (not just existence/truthiness)
3. `[CHECK]` Run test suite — ALL tests FAIL
4. `[BLOCK]` Any test PASSES → test is wrong, rewrite it
5. `[CHECK]` Report: `AC-1 → test_name (failing)`, `AC-2 → test_name (failing)`

---

### Phase: GREEN (Implement)

**Before implementing each AC, extract from the spec:**
- Entity fields and types relevant to this AC
- `must` constraints that apply
- `never` constraints that apply
- API contract (if endpoint involved)
- Performance targets (if any)
- **[IF feature has UI component] Component Resolution (before any AC):**

  For each component in the spec's `design.components`:

  **A. Component EXISTS in design-system.yaml (type: existing/extend):**
  → MUST reuse. Import from the `source` path in design-system.yaml.
  → If extending (new variant/prop needed): modify the EXISTING component file,
    update design-system.yaml, then use it. Do not fork.

  **B. Component DOES NOT exist (type: new):**
  → **If design was provided (`design.source: provided`):** Ask the user:
    "This feature needs a [ComponentName] not in the design system. Create it?" Wait for approval.
  → **If no design (`design.source: none`):** Create the component first:
    1. Add to design-system.yaml (name, variants, props, status: planned)
    2. Implement as standalone reusable file (not inline in feature code)
    3. Update design-system.yaml: set `source` path, `status: implemented`
    4. THEN use it in the feature

  Build the **import map**: ComponentName → source file path.

  **During implementation:** Use ONLY components from the import map.
  If you need a component not in the map → STOP → follow A or B above.
  NEVER create inline/ad-hoc UI elements when a design system component could serve.
  Apply tokens from design-system.yaml (colors, spacing, typography, border-radius). Do not hardcode values that tokens cover.
  If design was provided: match the design. Do not add elements not in the design.
  If no design: follow the wireframe from `design.wireframe`

Use these as a checklist during implementation — verify each constraint is satisfied.

Write the minimum code to make tests pass:

1. Before each AC: re-read its definition from the spec file on disk (do not rely on context memory)
2. Implement one AC at a time
3. Run tests AND build (`$BUILD_CMD`) after each AC to confirm progress. Fix build failures immediately before starting the next AC
4. After each AC's tests pass: commit the working state (`git add` changed files + `git commit`) to create a rollback point
5. Mark tasks (TaskUpdate) as completed as their tests pass
6. Update the spec's `progress` field as ACs pass

Never modify a test to make it pass — fix the implementation. The typecheck hook runs after every file edit — fix type errors immediately. Multi-file changes may cause intermediate type errors; acknowledge and continue.

---

### Phase: VERIFY

### V1: Stop-gate (automatic — cannot be skipped)
- Typecheck + build
- Circuit breaker applies (see CLAUDE.md Enforcement)

### V2: Scenario Verification (scenario-first — write regression scenarios directly)

Each AC with clear given/when/then IS a test scenario. During V2, write these as regression scenarios from the start — not throwaway per-feature tests.

1. **For each AC**, confirm the test scenario is complete:
   - GIVEN: Can the precondition be set up? (navigation, auth, seed data)
   - WHEN: Can the action be performed? (click, submit, call endpoint)
   - THEN: Can the outcome be asserted? (verify text, check state, validate response)

2. **Check existing scenarios** in `.specs/regression-scenarios.yaml`:
   - Does an existing scenario share this feature's setup context (same screen, auth level, data)?
   - **YES** → extend the existing scenario to cover this feature's ACs. Update `covers[]` in the manifest.
   - **NO** → write a new scenario file. Design it as a natural user flow that covers this feature's ACs (and could absorb related features later). Register it in `.specs/regression-scenarios.yaml` with status `active`.

3. **Write scenario test code** implementing the ACs. Run against the running app.
   - Test code includes whatever prerequisite setup is needed (auth, navigation, data seeding)
   - Extract shared setup into helpers if similar setup already exists in other scenario files
   - Test code lives in the scenario test directory (e.g., `tests/e2e/scenarios/RS-NNN.spec.ts`)
   - If prerequisite features are not yet implemented, use the simplest available path (direct API calls, database seeding, test fixtures) to reach the required state

4. **For UI features**: Each AC MUST describe the UI interaction and expected visual/behavioral result.
   If an AC only describes backend logic for a UI feature, add a companion AC covering the UI interaction.

5. **Self-check gate (three-layer + Delete Test):** For each test, fill in this table:

   | Test | ACTION (performs AC's `when`?) | EFFECT (observes visible change?) | RESULT (asserts AC's specific `then`?) | Delete Test (would test FAIL if feature code were removed?) |
   |------|------|--------|--------|-------------|

   - Any test missing a layer → **rewrite it**
   - Any test that would PASS with the feature deleted → **rewrite it**
   - Report the completed table in the verification output

The test should start the product, capture debug output on failure (screenshots for UI, responses for API, stdout/stderr for CLI), and stop the product.

**Scope:** Always cover AC happy paths. If Codex is NOT available, also include edge cases and error paths.

**On first use when `$INTERACTION_TEST_CMD` is not configured:**
1. Determine project type: web UI → browser automation (Playwright), API → HTTP client (supertest/httpx), CLI → process execution (child_process/subprocess)
2. Propose tool, test directory (e.g., `tests/e2e/`), and test command to user
3. On approval: install tool, create test directory, set `INTERACTION_TEST_CMD` in config.env
4. On decline: fall back to verification fallback chain (see testing.md)

After tests pass: update the spec's `test_verification_files` field. Save any screenshots to `.specs/verify/NNN-AC-N.png` for design fidelity (V3).

If test scenarios genuinely cannot be verified, state the reason explicitly and ask the user for approval. Do not silently fall back or skip.

### V3: UX Quality Check **[IF feature has UI component]**

Always runs for UI features — whether design was provided or AI-designed.

**Step 1: Design compliance**
- Re-read spec's `design.wireframe`, `design.components`, `design.interaction_notes` from disk
- Read screenshots from `.specs/verify/` (from V2)
- Does implementation match the design/wireframe?
  - Missing elements → **STRUCTURAL** (must fix)
  - Extra elements not in design → **WARNING** (report to user)
  - Layout differs → **STRUCTURAL** (must fix)
- Are all interaction notes implemented?
  - Missing loading/error/empty state → **STRUCTURAL** (must fix)

**Step 2: Design system consistency (import-level)**
- Read `.specs/design-system.yaml` — full catalog with source paths
- For each file modified/created in this feature:
  a. Scan for UI component usage (imports, JSX elements, template references)
  b. Cross-reference each used component against design-system.yaml:
     - Imported from correct `source` path → PASS
     - Imported from different path → **VIOLATION** (must fix: use canonical source)
     - Not in design-system at all → **VIOLATION** (must fix: add to design-system or use existing equivalent)
  c. Scan for inline elements replicating design system components (e.g., raw `<button>` when `Button` exists)
  d. Scan for hardcoded token values (color hex/rgb, pixel spacing, font sizes)
- `[BLOCK]` on component violations → fix before proceeding
- `[WARN]` on hardcoded tokens → report to user

**Step 3: [IF design references exist in `.specs/designs/`] Design fidelity**
- **If `$VISUAL_DIFF_CMD` configured:** Run it. Report pixel-diff results. Fix failures.
- **Otherwise (AI structural check — not pixel-accurate):**
  a. Read design image from `.specs/designs/` (Read tool — multimodal)
  b. Read screenshots from `.specs/verify/` (Read tool — multimodal)
  c. Check: element presence/absence, layout order, major color deviations, content accuracy
  d. **STRUCTURAL** deviations (must fix) vs **COSMETIC** (accept)
  e. Fix structural → re-screenshot → re-compare
  f. Circuit breaker: 3 fixes on same deviation → surface to user

**Step 4: UX quality (design-foundations.yaml)**
- Evaluate screenshots against `.specs/design-foundations.yaml`:
  - Layout: hierarchy, proximity, alignment, whitespace
  - Interactions: feedback on actions, actionable errors, empty states
  - Accessibility: focus states, labels, contrast, semantic HTML
- Severity:
  - **UX-CRITICAL** (must fix): missing feedback on action, no error handling, inaccessible form, blank empty state
  - **UX-WARNING** (should fix): poor hierarchy, inconsistent with design-system patterns
  - **UX-NOTE** (info): spacing improvements, responsive suggestions
- `[BLOCK]` on UX-CRITICAL → fix, re-run V2 for screenshots, re-evaluate

**Always:** Tell user to review `.specs/verify/` screenshots for spacing/color/font details AI vision may miss.

### V4: Conditional checks

a. **[IF 3+ files changed]** Architecture self-review (duplication, boundaries, simplicity)
b. **[IF new dependencies]** Verify packages exist (`npm info` / `pip index versions`), are maintained
c. **[IF `.specs/architecture.yaml` exists]** Verify implementation matches what was checked in Gate: Spec Completeness step 10:
   - Confirm entity placement matches layers (actual, not planned)
   - Confirm import boundaries respected in code
   - Performance within constraints

---

### Codex QA (automated, after VERIFY passes)

Run Codex QA in parallel: `edge-cases <SPEC_SLUG>`, `security <SPEC_SLUG>`, and **[IF feature has UI component]** `ux-review <SPEC_SLUG>` concurrently (launch all, wait for all to finish). If Codex unavailable: read all applicable prompts (`.claude/codex/prompts/edge-cases.md`, `security.md`, and for UI features `ux-review.md`), re-read spec + implementation from disk ONCE, and write all tests (edge cases + security) in a single pass with adversarial framing. For UX review: evaluate design system compliance, component mapping, and UX quality — report findings but don't write tests. Tag all findings `[self-review]`. Run the test suite (includes all QA-written tests). If new tests fail: fix the implementation (not the test).

---

### Phase: CLOSE

### Gate: V2 Interaction Tests (UI features only)

**[IF feature has UI component]:**
- `[CHECK]` V2 scenario tests were written and executed
- `[CHECK]` V2 scenario tests passed (or failures were triaged as expected changes)
- `[BLOCK]` If V2 was skipped or no interaction tests exist → "UI feature cannot close without passing interaction tests. Configure `$INTERACTION_TEST_CMD` and run V2."

**MUST EXECUTE:**

1. `[WRITE]` Run `python3 .claude/scripts/plan.py complete-spec <id>` — updates spec file status, product.yaml status, and registry entity statuses in one command. Also checks for orphaned entities.
2. `[WRITE]` Run `python3 .claude/scripts/plan.py update-description --feature <id> --desc "current description"` — keep feature description reflecting current state.
3. `[CHECK]` Review the complete-spec output for any orphan warnings. Report orphans and suggest `/product` cleanup.
4. **Retrospective:**
   a. What instructions would have prevented manual corrections?
   b. What codebase patterns were missed?
   c. What slipped through tests?
   d. If non-empty → append concrete rule to `.claude/rules/` (50-line cap per section)
5. **T1+T2 Regression:**
   a. **T1:** Run this feature's tests (collect from `acceptance_criteria[].test`). Report pass/fail.
   b. **T2:** Run `python3 .claude/scripts/plan.py related-tests <feature-id>` to get related features and their test names.
      - Run related-feature tests (skip any already run in T1)
   c. Report: "T1: N/N pass. T2: features #X, #Y verified — M/M pass."
   d. `[BLOCK]` Any T2 test fails → fix before proceeding (regression detected)
   e. **Regression scenarios:** Run `bash .claude/hooks/regression-runner.sh --tier=2 --feature=<ID>`. If regression-runner is not available, run scenario files via `$INTERACTION_TEST_CMD`. If no scenarios exist yet, note "Scenarios will be designed during Integration Check." If scenarios exist, run and triage failures:
      - Failure in code changed by current feature → expected change → update scenario
      - Failure in untouched code → real regression → fix implementation
      - Ambiguous → Run Codex QA: `code-review "<changed-files>"` to determine. If Codex unavailable: re-read the changed files and the failing test from disk. Determine: does the test assert behavior this feature intentionally changed? Yes → expected change (update scenario). No → real regression (fix code). Tag determination `[self-review]`.
      - After triage: update `.specs/regression-scenarios.yaml` status
6. Use Claude Code's built-in `/compact` command to free context window space

---

### Between Features

Continue to next spec in execution order. The `/compact` in CLOSE freed context. Preserve: product plan status, remaining specs, and blockers.

---

## Integration Check

Read and execute `.claude/rules/integration-check.md` for trigger rules and steps.

If issues found, create tasks and fix them before proceeding.

---

## Summary

Report:
```
Execution complete.

Built:
- #2 Dashboard — Spec 3 (done)
- #3 Reports — Spec 5 (done)

Remaining:
- #4 Export — Spec 6 (planned)

Issues found:
- None (or list integration issues fixed)

Next: Run `/develop #4` to continue, or `/product` to review the plan.
```
