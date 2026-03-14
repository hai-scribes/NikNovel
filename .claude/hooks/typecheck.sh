#!/usr/bin/env bash
# PostToolUse hook: runs typecheck after source file edits.
# Reads tool input from stdin JSON to determine the file path.
# Stack-specific commands loaded from config.env.

set -euo pipefail

HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$HOOK_DIR/../.." && pwd)"

# Load stack configuration (skip if not yet initialized)
[[ -f "$HOOK_DIR/config.env" ]] || exit 0
source "$HOOK_DIR/config.env"

# Skip if not configured
[[ -z "$TYPECHECK_CMD" || -z "$FILE_EXTENSIONS" ]] && exit 0

# Read tool input from stdin
INPUT=$(cat)

# Extract the file path from the tool input (prefer jq, fall back to sed)
if command -v jq &>/dev/null; then
  FILE_PATH=$(echo "$INPUT" | jq -r '.file_path // .filePath // empty' 2>/dev/null)
else
  FILE_PATH=$(echo "$INPUT" | sed -n 's/.*"filePath"\s*:\s*"\([^"]*\)".*/\1/p' 2>/dev/null)
  if [[ -z "$FILE_PATH" ]]; then
    FILE_PATH=$(echo "$INPUT" | sed -n 's/.*"file_path"\s*:\s*"\([^"]*\)".*/\1/p' 2>/dev/null)
  fi
fi

# Only run for configured file extensions
if [[ ! "$FILE_PATH" =~ \.($FILE_EXTENSIONS)$ ]]; then
  exit 0
fi

# Monorepo: scope typecheck to modified package
if [[ "$MONOREPO" == "true" && "$FILE_PATH" == *"$MONOREPO_PACKAGE_PATTERN"* ]]; then
  PACKAGE_DIR=$(echo "$FILE_PATH" | sed -n "s|\(.*${MONOREPO_PACKAGE_PATTERN}[^/]*\)/.*|\1|p")
  if [[ -n "$PACKAGE_DIR" && -d "$PACKAGE_DIR" ]]; then
    cd "$PACKAGE_DIR"
  else
    cd "$ROOT_DIR"
  fi
else
  cd "$ROOT_DIR"
fi

# Run typecheck
if ! eval "$TYPECHECK_CMD" 2>&1; then
  echo ""
  echo "Type errors found. Fix them before continuing."
  exit 2
fi
