**PLAN MODE OVERRIDE:** If plan mode is active, exit it immediately. /bug is a quick-fix execution command — it must NOT go through the 5-phase planning workflow. Call ExitPlanMode and then proceed with the steps below.

You are the bug fix command. Quick bug fix workflow — test-first, no spec file overhead.

The user's bug report: $ARGUMENTS

---

## Step 1: Reproduce

Write a failing test that demonstrates the bug. The test should:
- Target the specific behavior that's broken
- Fail for the right reason (not a setup error)
- Be placed in the appropriate test file for the affected module

Run the test to confirm it fails.

## Step 2: Confirm

Verify the test fails because of the actual bug, not a test setup issue:
- The error message matches the reported behavior
- The test would pass if the bug were fixed
- No other tests are newly broken

## Step 3: Fix

Make the minimum code change to fix the bug. Do not refactor surrounding code, add features, or "improve" anything beyond the fix.

## Step 4: Verify

1. Run the new test — it should now pass
2. Run the full test suite — no regressions
3. The stop-gate will enforce typecheck + build automatically

If the stop-gate blocks, fix and retry. Circuit breaker applies (see CLAUDE.md Enforcement).

## Step 4.5: Regression Scenario Check (mandatory when configured)

**Regression scenario check:** Read `.specs/regression-scenarios.yaml`. Find scenarios covering the affected feature(s) — a bug may span multiple features. Run: `bash .claude/hooks/regression-runner.sh --tier=1 --feature=<ID>`. If regression-runner is not available, run matched scenario files via `$INTERACTION_TEST_CMD <file1> ...`.

- If scenarios pass: proceed
- If scenarios fail: triage — is the failure from the bug fix (expected change → update scenario) or a real regression (fix the code)?
- If no scenarios cover this area: write a verification test for the bug scenario (GIVEN/WHEN/THEN) and flag: "Bug area not covered by regression scenarios — consider adding coverage in next `/develop` Integration Check."
- If not configured: run verification per the fallback chain (see testing.md)

The verification test MUST:
1. **GIVEN** — set up the precondition for the bug scenario
2. **WHEN** — perform the action that triggered the bug
3. **THEN** — assert the correct behavior (not just "no error" — verify the specific expected outcome)

Do NOT write a test that merely checks the affected page loads or endpoint responds — it must exercise the specific bug scenario and verify the fix.

Update the relevant spec's `test_verification_files` field if a new verification test was written.

## Step 5: Codex Bug-Adjacent Testing (automated)

Run Codex QA: `bug-adjacent "<space-separated changed files>"`. If Codex unavailable: read `.claude/codex/prompts/bug-adjacent.md`, re-read the git diff and changed files from disk, and write sibling regression tests yourself with adversarial framing. If new tests fail: a sibling bug was found — fix it. If all pass: fix is isolated.

## Step 5.5: Regression Scenario Review (automatic)

After the fix is verified, review whether the bug's failure mode is covered by existing regression scenarios.

1. **Read** `.specs/regression-scenarios.yaml` (skip if file doesn't exist — note "No regression manifest yet").
2. **Check coverage:** Does any existing scenario exercise the code path that caused this bug?
   - Search `covers` entries for the affected feature and the relevant AC area.
3. **Decision:**

   **A — Already covered:** An existing scenario's flow passes through the bug's code path AND would catch a recurrence. → No action needed. Note: "Bug covered by RS-<id>."

   **B — Partially covered:** A scenario touches the feature but doesn't exercise the specific failure mode. → **Extend** the existing scenario: add steps that reproduce the bug's GIVEN/WHEN/THEN. Update the scenario's `covers` and `description`. Run the updated scenario to confirm it passes.

   **C — Not covered:** No scenario covers this area. → **Create** a new scenario:
   - Design a minimal regression flow that covers the bug's failure mode (and ideally other related ACs in the same feature if they share setup)
   - Write the test file implementing the scenario
   - Register it in `.specs/regression-scenarios.yaml` with status `active`
   - Run the new scenario to confirm it passes

   **D — No manifest yet:** `.specs/regression-scenarios.yaml` doesn't exist. → Flag: "No regression manifest. New scenario deferred — will be created during next Integration Check." Do not create the manifest from `/bug`.

4. **Report** the outcome inline:
   ```
   Regression scenarios: <COVERED by RS-X | EXTENDED RS-X | NEW RS-N created | DEFERRED (no manifest)>
   ```

## Step 6: Commit

Present the proposed commit message for user approval before committing:
```
Proposed commit: fix: <concise description of what was fixed>

Files to stage:
- <fix file(s)>
- <test file(s)>

Approve?
```

On approval, stage the fix and test files, commit, and push to the current branch's remote.

Report:
```
Bug fix complete.
- Bug: <description>
- Test: <test file and name>
- Fix: <file(s) changed and summary>
- Live verify: PASS/FAIL/SKIP
- Codex QA: <N sibling bugs found and fixed, or "skipped" / "none">
- Regression scenarios: <COVERED by RS-X | EXTENDED RS-X | NEW RS-N | DEFERRED>
- Commit: <hash>
```
