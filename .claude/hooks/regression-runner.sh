#!/usr/bin/env bash
# Regression scenario runner.
# Runs regression test scenarios based on tier (T1/T2/T3).
# Usage: bash .claude/hooks/regression-runner.sh [tier] [feature_id]
#   tier: quick (T1), related (T2), full (T3, default)
#   feature_id: required for T1 and T2

set -euo pipefail
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$HOOK_DIR/../.." && pwd)"
cd "$ROOT_DIR"

[[ -f "$HOOK_DIR/config.env" ]] || exit 0
source "$HOOK_DIR/config.env"

TIER="${1:-full}"
FEATURE_ID="${2:-}"

SCENARIOS_FILE=".specs/regression-scenarios.yaml"
if [[ ! -f "$SCENARIOS_FILE" ]]; then
  echo "No regression scenarios found at $SCENARIOS_FILE"
  exit 0
fi

# Check if there are any scenarios
if command -v python3 &>/dev/null; then
  SCENARIO_COUNT=$(python3 -c "
import yaml
with open('$SCENARIOS_FILE') as f:
    data = yaml.safe_load(f) or {}
scenarios = data.get('scenarios', [])
print(len(scenarios))
" 2>/dev/null || echo "0")
else
  SCENARIO_COUNT="0"
fi

if [[ "$SCENARIO_COUNT" == "0" ]]; then
  echo "No regression scenarios defined yet."
  exit 0
fi

if [[ -z "$INTERACTION_TEST_CMD" ]]; then
  echo "INTERACTION_TEST_CMD not configured. Set it in .claude/hooks/config.env"
  exit 0
fi

echo "Running regression scenarios (tier: $TIER)..."
eval "$INTERACTION_TEST_CMD"
