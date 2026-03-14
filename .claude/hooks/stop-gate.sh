#!/usr/bin/env bash
# Stop hook: gates completion when source files changed.
# Protocol: exit 0 + {"decision":"block","reason":"..."} prevents stopping.
# Runs typecheck → build. Reports ALL failures (not just the first).

set -euo pipefail
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$HOOK_DIR/../.." && pwd)"
cd "$ROOT_DIR"

[[ -f "$HOOK_DIR/config.env" ]] || exit 0
source "$HOOK_DIR/config.env"

# Skip if nothing is configured at all
[[ -z "$SOURCE_PATTERN" ]] && exit 0
[[ -z "$TYPECHECK_CMD" && -z "$BUILD_CMD" ]] && exit 0

# Skip if no source files changed
if ! { git diff HEAD --name-only 2>/dev/null; git ls-files --others --exclude-standard 2>/dev/null; } | grep -qE "$SOURCE_PATTERN"; then
  exit 0
fi

FAILURES=""

if [[ -n "$TYPECHECK_CMD" ]]; then
  echo "Running typecheck..."
  if ! eval "$TYPECHECK_CMD" 2>&1; then
    FAILURES="Typecheck failed."
  fi
fi

if [[ -n "$BUILD_CMD" ]]; then
  echo "Running build..."
  if ! eval "$BUILD_CMD" 2>&1; then
    FAILURES="${FAILURES:+$FAILURES }Build failed."
  fi
fi

if [[ -n "$FAILURES" ]]; then
  echo "{\"decision\":\"block\",\"reason\":\"$FAILURES Fix all errors before stopping.\"}"
fi
