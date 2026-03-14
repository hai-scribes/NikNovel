#!/usr/bin/env bash
# Regression coverage reporter.
# Shows which ACs are covered by regression scenarios.

set -euo pipefail
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$HOOK_DIR/../.." && pwd)"
cd "$ROOT_DIR"

python3 .claude/scripts/plan.py coverage-report
