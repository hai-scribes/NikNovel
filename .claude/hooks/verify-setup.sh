#!/usr/bin/env bash
# Verify pipeline setup is complete and functional.
# Run after /init-pipeline or anytime via /doctor.
# Exit 0 = all pass, exit 1 = issues found.

set -euo pipefail
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$HOOK_DIR/../.." && pwd)"
cd "$ROOT_DIR"

PASS=0; FAIL=0; WARN=0

check() {
  local label="$1" cmd="$2"
  printf "  %-40s " "$label"
  if eval "$cmd" >/dev/null 2>&1; then
    echo "PASS"; PASS=$((PASS + 1))
  else
    echo "FAIL"; FAIL=$((FAIL + 1))
  fi
}

warn() {
  local label="$1" msg="$2"
  printf "  %-40s WARN: %s\n" "$label" "$msg"; WARN=$((WARN + 1))
}

echo "Pipeline Health Check"
echo "====================="
echo ""

# -- Section 1: Pipeline files exist --
echo "Pipeline files:"
check "config.env" "[ -f .claude/hooks/config.env ]"
check "typecheck.sh (executable)" "[ -x .claude/hooks/typecheck.sh ]"
check "stop-gate.sh (executable)" "[ -x .claude/hooks/stop-gate.sh ]"
check "verify-setup.sh (executable)" "[ -x .claude/hooks/verify-setup.sh ]"
check "regression-runner.sh (executable)" "[ -x .claude/hooks/regression-runner.sh ]"
check "regression-coverage.sh (executable)" "[ -x .claude/hooks/regression-coverage.sh ]"
check "regression-validator.sh (executable)" "[ -x .claude/hooks/regression-validator.sh ]"
check "settings.json" "[ -f .claude/settings.json ]"
check "CLAUDE.md" "[ -f CLAUDE.md ]"
check "AGENTS.md" "[ -f AGENTS.md ]"
check ".specs/ directory" "[ -d .specs/features ] && [ -d .specs/designs ] && [ -d .specs/verify ]"

CMD_COUNT=0
for cmd_file in .claude/commands/*.md; do
  [ -f "$cmd_file" ] && CMD_COUNT=$((CMD_COUNT + 1))
done
if [ "$CMD_COUNT" -ge 8 ]; then
  printf "  %-40s PASS (%d found)\n" "Command files" "$CMD_COUNT"; PASS=$((PASS + 1))
else
  printf "  %-40s FAIL (%d found, need 8+)\n" "Command files" "$CMD_COUNT"; FAIL=$((FAIL + 1))
fi

check "rules/testing.md" "[ -f .claude/rules/testing.md ]"
check "rules/patterns.md" "[ -f .claude/rules/patterns.md ]"
echo ""

# -- Section 2: Hook configuration in settings.json --
echo "Hook wiring:"
check "PostToolUse hook configured" "grep -q 'typecheck.sh' .claude/settings.json 2>/dev/null"
check "Stop hook configured" "grep -q 'stop-gate.sh' .claude/settings.json 2>/dev/null"
echo ""

# -- Section 3: Toolchain smoke tests --
echo "Toolchain smoke tests:"
[ -f .claude/hooks/config.env ] && source .claude/hooks/config.env
[ -f .claude/hooks/config.local.env ] && source .claude/hooks/config.local.env

if [ -n "${TYPECHECK_CMD:-}" ]; then
  check "TYPECHECK_CMD: $TYPECHECK_CMD" "$TYPECHECK_CMD"
else
  warn "TYPECHECK_CMD" "not configured"
fi

if [ -n "${TEST_CMD:-}" ]; then
  check "TEST_CMD: $TEST_CMD" "$TEST_CMD"
else
  warn "TEST_CMD" "not configured"
fi

if [ -n "${BUILD_CMD:-}" ]; then
  check "BUILD_CMD: $BUILD_CMD" "$BUILD_CMD"
else
  warn "BUILD_CMD" "not configured"
fi
echo ""

# -- Section 4: Test infrastructure --
echo "Test infrastructure:"
TEST_FILE_COUNT=$(find . \( -name '*.test.*' -o -name '*.spec.*' -o -name '*_test.*' -o -name 'test_*.*' \) \
  -not -path '*/node_modules/*' -not -path '*/.git/*' 2>/dev/null | wc -l | tr -d ' ')
if [ "$TEST_FILE_COUNT" -gt 0 ]; then
  printf "  %-40s PASS (%s files)\n" "Test files found" "$TEST_FILE_COUNT"; PASS=$((PASS + 1))
else
  warn "Test files found" "0 files — /develop will create tests, but consider adding a baseline test"
fi

# Check if testing.md has content beyond skeleton
if grep -qvE '^\s*(#|<!--|$)' .claude/rules/testing.md 2>/dev/null; then
  printf "  %-40s PASS\n" "testing.md has content"; PASS=$((PASS + 1))
else
  warn "testing.md" "still skeleton — fill in test conventions"
fi
echo ""

# -- Section 5: Live verification readiness --
echo "Live verification:"
if [ -n "${DEV_SERVER_CMD:-}" ]; then
  printf "  %-40s PASS\n" "DEV_SERVER_CMD configured" && PASS=$((PASS + 1))
else
  warn "Live verification" "no DEV_SERVER_CMD configured — AI cannot verify features against a running app. Set in .claude/hooks/config.env"
fi
echo ""

# -- Section 6: Interaction test readiness --
echo "Interaction tests:"
if [ -n "${INTERACTION_TEST_CMD:-}" ]; then
  printf "  %-40s PASS\n" "INTERACTION_TEST_CMD configured" && PASS=$((PASS + 1))
else
  warn "Interaction tests" "not configured — will be bootstrapped on first /develop, or set manually in config.env"
fi
echo ""

# -- Section 7: Codex integration --
echo "Codex integration:"
CODEX_SOURCE="config.env"
[ -f .claude/hooks/config.local.env ] && grep -q "CODEX_ENABLED" .claude/hooks/config.local.env 2>/dev/null && CODEX_SOURCE="config.local.env (per-machine)"
if [ "${CODEX_ENABLED:-}" == "true" ]; then
  if command -v codex &>/dev/null; then
    printf "  %-40s PASS (via %s)\n" "codex CLI installed" "$CODEX_SOURCE" && PASS=$((PASS + 1))
  else
    warn "codex CLI" "CODEX_ENABLED=true but codex CLI not in PATH — falling back to self-review. Install: npm i -g @openai/codex"
  fi
else
  printf "  %-40s %s (via %s)\n" "Codex QA" "disabled" "$CODEX_SOURCE"
fi
echo ""

# -- Summary --
echo "====================="
echo "Results: $PASS passed, $FAIL failed, $WARN warnings"

if [ "$FAIL" -gt 0 ]; then
  echo ""
  echo "FIX REQUIRED: Pipeline is not fully functional."
  echo "Resolve FAIL items before running /develop."
  exit 1
elif [ "$WARN" -gt 0 ]; then
  echo ""
  echo "Pipeline functional with warnings. Review WARN items."
  exit 0
else
  echo ""
  echo "All checks passed. Ready to go."
  exit 0
fi
