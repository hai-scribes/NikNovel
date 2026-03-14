#!/usr/bin/env bash
# Regression manifest validator.
# Checks .specs/regression-scenarios.yaml for structural issues.

set -euo pipefail
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$HOOK_DIR/../.." && pwd)"
cd "$ROOT_DIR"

SCENARIOS_FILE=".specs/regression-scenarios.yaml"

if [[ ! -f "$SCENARIOS_FILE" ]]; then
  echo "FAIL: $SCENARIOS_FILE not found"
  exit 1
fi

python3 -c "
import yaml, sys

with open('$SCENARIOS_FILE') as f:
    data = yaml.safe_load(f) or {}

if not isinstance(data, dict):
    print('FAIL: root must be a mapping')
    sys.exit(1)

scenarios = data.get('scenarios', [])
if not isinstance(scenarios, list):
    print('FAIL: scenarios must be a list')
    sys.exit(1)

errors = []
for i, s in enumerate(scenarios):
    if not isinstance(s, dict):
        errors.append(f'Scenario {i}: must be a mapping')
        continue
    if 'id' not in s:
        errors.append(f'Scenario {i}: missing id')
    if 'name' not in s:
        errors.append(f'Scenario {i}: missing name')
    if 'covers' not in s:
        errors.append(f'Scenario {i}: missing covers')
    if 'test_file' not in s:
        errors.append(f'Scenario {i}: missing test_file')

if errors:
    for e in errors:
        print(f'FAIL: {e}')
    sys.exit(1)

print(f'OK: {len(scenarios)} scenarios validated')
"
