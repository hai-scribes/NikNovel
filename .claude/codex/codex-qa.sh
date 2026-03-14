#!/usr/bin/env bash
# Codex QA runner — invokes codex CLI with the appropriate prompt.
# Usage: bash .claude/codex/codex-qa.sh <role> [args...]
#   role: spec-review, code-review, test-review
#   args: passed to the prompt template

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$ROOT_DIR"

ROLE="${1:?Usage: codex-qa.sh <role> [args...]}"
shift

PROMPT_FILE="$SCRIPT_DIR/prompts/${ROLE}.md"
if [[ ! -f "$PROMPT_FILE" ]]; then
  echo "ERROR: Prompt file not found: $PROMPT_FILE"
  echo "Available roles:"
  ls "$SCRIPT_DIR/prompts/" 2>/dev/null | sed 's/\.md$//' | sed 's/^/  /'
  exit 1
fi

# Read the prompt template
PROMPT=$(cat "$PROMPT_FILE")

# Substitute $1, $2 etc. in the prompt with remaining args
for i in $(seq 1 $#); do
  arg="${!i}"
  PROMPT="${PROMPT//\$$i/$arg}"
done

# Run codex with the prompt
codex --approval-mode full-auto --quiet "$PROMPT"
