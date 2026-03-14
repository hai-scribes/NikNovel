# Codex Integration Protocol

When a command says **"Run Codex QA: \<role\> \<args\>"**, follow this protocol:

1. Check: does `.claude/codex/codex-qa.sh` exist AND is `codex` CLI in PATH?
2. **YES** → run: `bash .claude/codex/codex-qa.sh <role> <args>`
3. **NO** → perform the check yourself (self-review fallback):
   a. Read the prompt file at `.claude/codex/prompts/<role>.md`
   b. Re-read all relevant source files from disk (do NOT rely on context memory)
   c. Adopt adversarial framing: "You did NOT write this code/spec. Your job is to find flaws."
   d. Execute the instructions in the prompt file
   e. Tag all findings and generated tests with `[self-review]`
4. Handle results per the calling command's instructions — severity thresholds and actions apply identically regardless of whether Codex or self-review produced the results

## False Positive Rule

If the same QA-written test (Codex or self-review) fails after 2 fix attempts on the same root cause:
- Delete the test
- Note it as a false positive in the report
- Proceed

## Self-Review Effectiveness

Self-review (reviewing your own output) is inherently less effective than cross-model review. To compensate:
- **Re-read from disk** before reviewing — force a fresh parse, don't rely on what you remember writing
- **Adversarial persona** — "You did NOT write this. Find what's wrong."
- **Focus on structural issues** where self-review is still effective: missing validations, boundary conditions, consistency with spec, import/export mismatches
- **Tag findings `[self-review]`** so the user can assess confidence and request additional scrutiny if needed
