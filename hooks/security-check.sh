#!/usr/bin/env bash
# PreToolUse hook — block dangerous Bash commands before they execute
# If this script exits non-zero AND prints a block decision, the tool is blocked.

set -euo pipefail

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(data.get('tool_input', {}).get('command', ''))
" 2>/dev/null || echo "")

# ── Danger patterns ───────────────────────────────────────────────────────────
BLOCKED_PATTERNS=(
  "rm -rf /"
  "rm -rf \*"
  "DROP DATABASE"
  "DROP TABLE"
  "db.dropDatabase"
  "DELETE FROM .* WHERE 1"
  "TRUNCATE .* CASCADE"
  "git push --force origin main"
  "git push --force origin master"
  "chmod -R 777"
  "> /dev/sda"
  "dd if=/dev/zero"
  "fork bomb"
  ":(){ :|:& };:"
)

for PATTERN in "${BLOCKED_PATTERNS[@]}"; do
  if echo "$COMMAND" | grep -qi "$PATTERN"; then
    echo "{\"decision\": \"block\", \"reason\": \"Blocked dangerous command matching pattern: '$PATTERN'. If this is intentional, run it manually in your terminal.\"}"
    exit 1
  fi
done

# ── Warn on sensitive operations (allow but log) ──────────────────────────────
WARN_PATTERNS=(
  "process.env"
  "\.env"
  "password"
  "secret"
  "api_key"
  "private_key"
)

for PATTERN in "${WARN_PATTERNS[@]}"; do
  if echo "$COMMAND" | grep -qi "$PATTERN"; then
    echo "{\"type\": \"warning\", \"message\": \"Command may involve sensitive data. Verify no secrets are being logged or exposed.\"}" >&2
    break
  fi
done

exit 0
