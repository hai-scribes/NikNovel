You are the regression command. Run quality checks at the requested tier and report results.

The user's request: $ARGUMENTS

---

## Step 1: Determine Tier

Parse arguments to determine which tier to run:

| Argument | Tier | Scope |
|----------|------|-------|
| `quick` | T1 | Current feature's tests only |
| `related` | T2 | T1 + tests for features sharing entities with current feature |
| *(no argument)* | T3 | Full suite — all tests + typecheck + build + optional quality checks |
| `integration` | — | Full Integration Check (T3 + cross-feature review + scenario design + rule curation) |

Default is T3 (full). `integration` runs the Integration Check steps from `/develop` — use when developing features one at a time and Integration Check hasn't triggered automatically.

---

## Step 2: Load Configuration

Source `.claude/hooks/config.env`. If it doesn't exist or has placeholder values (`{{`), report:
"Pipeline not initialized. Run `/init-pipeline` first."

---

## Step 3: Run Checks by Tier

### T1: Feature Tests (quick)

1. Read the most recent spec in `.specs/features/` (or the one matching arguments)
2. Collect test names from `acceptance_criteria[].test`
3. Run only those tests
4. Report: "T1: N/N pass"
5. **Regression scenarios (T1):** Read `.specs/regression-scenarios.yaml`. Find scenarios where `covers[].feature_id` matches current feature. Run: `bash .claude/hooks/regression-runner.sh --tier=1 --feature=<ID>`. If no scenarios cover this feature: note as "No regression scenarios — run `/develop` Integration Check to create them." When `$INTERACTION_TEST_CMD` not configured: "NOT CONFIGURED".

### T2: Related Features (related)

1. Run T1 first
2. Run `python3 .claude/scripts/plan.py related-tests <feature-id>` to get related features and their test names
3. Run the collected related-feature tests (skip any already run in T1)
4. Report: "T1: N/N pass. T2: features #X, #Y verified — M/M pass."
5. **Regression scenarios (T2):** From `.specs/regression-scenarios.yaml`, find scenarios covering current feature + related features (from related-tests output). Run: `bash .claude/hooks/regression-runner.sh --tier=2 --feature=<ID>`. This naturally handles the "can't run alone" problem — scenarios are designed as complete flows. When `$INTERACTION_TEST_CMD` not configured: "NOT CONFIGURED".

If `.specs/registry.yaml` doesn't exist, fall back to T1 only and note: "No registry found — T2 scope unavailable. Run `/develop` with entity-creating features to build the registry."

### T3: Full Suite (default)

Run every check. Do NOT stop on failure — run all checks and collect results.

#### Core (always run)

1. **Typecheck:** `$TYPECHECK_CMD`
2. **Tests:** `$TEST_CMD`
3. **Build:** `$BUILD_CMD`
4. **Regression scenarios:** Run `bash .claude/hooks/regression-runner.sh --tier=3`. Additionally run any per-feature test files (in spec `test_verification_files`) not yet absorbed into scenarios. Report coverage gaps (features with no scenario coverage). When `$INTERACTION_TEST_CMD` not configured: "NOT CONFIGURED".

#### UI Quality (run if configured)

5. **Visual smoke tests:** `$SMOKE_TEST_CMD` (skip if empty)
6. **Accessibility audit:** `$A11Y_TEST_CMD` (skip if empty)

#### Production Readiness (run if configured)

7. **Security audit:** `$SECURITY_AUDIT_CMD` (skip if empty)
8. **Performance budget:** `$PERF_TEST_CMD` (skip if empty)
9. **Live comprehensive (legacy):** Covered by interaction tests (step 4) if configured. Otherwise note as "NOT CONFIGURED" in the report.

#### Deploy Preview (run if configured)

10. **[IF `$DEPLOY_PREVIEW_CMD` configured]** Deploy preview and run smoke tests:
    a. Run `$DEPLOY_PREVIEW_CMD`
    b. Run `$DEPLOY_SMOKE_CMD` against the preview
    c. Report: deployment health + smoke test results

### Integration (manual trigger for Integration Check)

When argument is `integration`: read and execute `.claude/rules/integration-check.md`. This includes T3 checks + cross-feature review + architecture review + live integration check + regression scenario consolidation + rule curation + deploy preview.

### Codex Coverage Gap Analysis (T3 only, automated)

**[IF T3 AND coverage report was generated]:** Run Codex QA: `coverage-gaps "<coverage-report-path>"`. If Codex unavailable: read `.claude/codex/prompts/coverage-gaps.md` and the coverage report, and write tests for the top 5-10 coverage gaps yourself, prioritized by risk (validation/security > business logic > handlers > utilities > UI). Tag all tests `[self-review]`. Run the test suite (includes all QA-written tests). If new tests fail: latent bug found — report it. If all pass: coverage improved. Include coverage delta in the report.

---

## Step 4: Report

Present a summary table:

### T1/T2 Report:
```
Regression: T<tier>
- T1: N/N pass (feature #X: <name>)
- T2: features #A, #B verified — M/M pass (if T2)
- Interaction: PASS/FAIL/NOT CONFIGURED
```

### T3 Report:

| # | Check | Status | Details |
|---|-------|--------|---------|
| 1 | Typecheck | PASS/FAIL | (error summary if failed) |
| 2 | Tests | PASS/FAIL | (N passed, M failed — list failing test names) |
| 3 | Build | PASS/FAIL | (error summary if failed) |
| 4 | Interaction tests | PASS/FAIL/NOT CONFIGURED | (N passed, M failed — list failing tests, or "not configured") |
| 5 | Visual smoke | PASS/FAIL/SKIP | (failures or "not configured") |
| 6 | Accessibility | PASS/FAIL/SKIP | (WCAG violations or "not configured") |
| 7 | Security | PASS/FAIL/SKIP | (vulnerabilities or "not configured") |
| 8 | Performance | PASS/FAIL/SKIP | (budget violations or "not configured") |
| 9 | Live (legacy) | PASS/FAIL/SKIP | (covered by interaction tests, or fallback result) |

**If all checks pass:** "All quality checks passed. Ready for production."

**If any checks fail:** List each failure with:
- What failed
- Specific error (file, test name, violation)
- Suggested fix

**If optional checks are skipped:** Note which checks are available but not configured, with setup hints:
- "Visual smoke tests: not configured. Add SMOKE_TEST_CMD to .claude/hooks/config.env"
