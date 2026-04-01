#!/usr/bin/env bash
# PostToolUse hook — auto-lint after every Write/Edit
# Receives JSON on stdin: {"tool_name":"Write","tool_input":{...},"tool_response":{...}}

set -euo pipefail

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
inp = data.get('tool_input', {})
# Write tool uses 'file_path', Edit uses 'file_path' too
print(inp.get('file_path', ''))
" 2>/dev/null || echo "")

if [ -z "$FILE_PATH" ]; then
  exit 0
fi

EXT="${FILE_PATH##*.}"

case "$EXT" in
  ts|tsx|js|jsx|mts|cts)
    # TypeScript/JavaScript — ESLint
    if command -v npx &>/dev/null && [ -f "$(pwd)/package.json" ]; then
      npx eslint --fix "$FILE_PATH" --max-warnings=0 2>/dev/null || true
      npx prettier --write "$FILE_PATH" 2>/dev/null || true
      echo "{\"type\": \"info\", \"message\": \"ESLint + Prettier ran on $FILE_PATH\"}"
    fi
    ;;
  py)
    # Python — Ruff
    if command -v ruff &>/dev/null; then
      ruff check --fix "$FILE_PATH" 2>/dev/null || true
      ruff format "$FILE_PATH" 2>/dev/null || true
      echo "{\"type\": \"info\", \"message\": \"Ruff lint + format ran on $FILE_PATH\"}"
    fi
    ;;
  json)
    # JSON — validate syntax
    python3 -c "import json,sys; json.load(open('$FILE_PATH'))" 2>/dev/null && \
      echo "{\"type\": \"info\", \"message\": \"JSON syntax valid: $FILE_PATH\"}" || \
      echo "{\"type\": \"warning\", \"message\": \"Invalid JSON syntax in $FILE_PATH\"}"
    ;;
esac

exit 0
