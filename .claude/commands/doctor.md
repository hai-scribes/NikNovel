You are the pipeline health check command. Diagnose the pipeline setup and fix any issues.

---

## Step 1: Run verify-setup.sh

Run `bash .claude/hooks/verify-setup.sh` and read the output.

## Step 2: Diagnose failures

For each FAIL item:
1. Investigate the root cause (missing dependency? wrong command? missing config?)
2. Propose a fix
3. On user approval, apply the fix
4. Re-run verify-setup.sh to confirm

For each WARN item:
- Explain what it means and whether action is needed

## Step 2.5: Plan Script Check

1. **pyyaml installed:** Run `python3 -c "import yaml"`. If it fails: FAIL — "pyyaml not installed. Run: pip3 install pyyaml"
2. **plan.py runs:** Run `python3 .claude/scripts/plan.py --help`. If it fails: FAIL — report error.
3. **product.yaml consistency (if exists):** Run `python3 .claude/scripts/plan.py status`. Check for errors. If product.yaml exists but plan.py can't parse it: WARN.

## Step 3: AI-level checks (beyond what the script can verify)

These require judgment, not just exit codes:
1. **config.env accuracy:** Read config.env commands and compare against the project's actual config files (package.json scripts, Cargo.toml, etc.). Flag mismatches.
2. **testing.md completeness:** Check if test location, naming conventions, and mocking strategy are filled in. If not, detect from existing tests and fill them.
3. **patterns.md completeness:** Check if code patterns are filled in. If not, scan existing source files for conventions and fill them.
4. **CLAUDE.md stack section:** Verify Language, Framework, Database, etc. are filled in accurately.
5. **Source pattern coverage:** Verify SOURCE_PATTERN matches the project's actual source directories.
6. **Live verification readiness:** Assess whether you can start the app and interact with it to verify features:
   a. Is `DEV_SERVER_CMD` configured?
   b. If `DEV_SERVER_CMD` is set: can you start it? Does it respond? Stop it after confirming.
   c. If not set: does the project produce a runnable artifact? (Check for start scripts, entry points, CLI binaries.) If yes, suggest a `DEV_SERVER_CMD` value and offer to set it. If no (pure library, type definitions), confirm live verification is not applicable.
   d. Report: "Live verification: READY / NOT CONFIGURED (suggest fix) / NOT APPLICABLE (reason)"
7. **Interaction test readiness:** Is `INTERACTION_TEST_CMD` configured? If yes, run it to confirm it works. If not, does the project have a runnable artifact? Suggest setup via `/init-pipeline` if applicable.

## Step 3.5: Regression Scenario Health

If `.specs/regression-scenarios.yaml` exists, run these checks. If it doesn't exist and features have status `done`, note: "No regression scenarios — run `/develop` Integration Check to create them."

Run `bash .claude/hooks/regression-validator.sh` first for mechanical checks. Then perform AI-level checks:

1. **[CHECK] Manifest exists:** `.specs/regression-scenarios.yaml` exists and is valid YAML
2. **[CHECK] No broken references:** All `test_file` paths in manifest exist on disk
3. **[CHECK] No orphaned tests:** All files in regression test directory are tracked in manifest
4. **[CHECK] Feature coverage:** Every feature with status `done` has at least one scenario covering it
5. **[CHECK] AC coverage:** For each done feature, every AC is covered by at least one scenario
6. **[CHECK] No stale scenarios:** No scenarios with status `needs-update` or `outdated`
7. **[CHECK] Scenarios runnable:** `$INTERACTION_TEST_CMD` is configured AND all scenario files pass syntax check
8. **[CHECK] Scripts exist (if >3 done features):** `regression-coverage.sh`, `regression-runner.sh`, `regression-validator.sh` — WARN if missing
9. **[WARN] Coverage threshold:** Flag features with <100% AC coverage in scenarios
10. **[WARN] Scenario size:** Flag scenarios covering >6 features (may be too large to maintain)

**Severity:**
- Checks 1-3: FAIL if broken (manifest integrity)
- Checks 4-7: FAIL if broken (coverage/runnability)
- Check 8: WARN if missing (automation optional but recommended)
- Checks 9-10: WARN (advisory)

## Step 4: Report

Show the verify-setup.sh output, plus any AI-level findings and fixes applied.
