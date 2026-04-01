#!/usr/bin/env bash
# PostToolUse hook — run type checker after editing TypeScript or Python files

set -euo pipefail

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(data.get('tool_input', {}).get('file_path', ''))
" 2>/dev/null || echo "")

if [ -z "$FILE_PATH" ]; then
  exit 0
fi

EXT="${FILE_PATH##*.}"
DIR=$(dirname "$FILE_PATH")

case "$EXT" in
  ts|tsx|mts)
    # Find nearest tsconfig
    TSCONFIG=""
    SEARCH_DIR="$DIR"
    for i in $(seq 1 5); do
      if [ -f "$SEARCH_DIR/tsconfig.json" ]; then
        TSCONFIG="$SEARCH_DIR/tsconfig.json"
        break
      fi
      SEARCH_DIR=$(dirname "$SEARCH_DIR")
    done

    if [ -n "$TSCONFIG" ] && command -v npx &>/dev/null; then
      RESULT=$(npx tsc --noEmit --project "$TSCONFIG" 2>&1 || true)
      ERROR_COUNT=$(echo "$RESULT" | grep -c "error TS" || true)
      if [ "$ERROR_COUNT" -gt 0 ]; then
        echo "{\"type\": \"warning\", \"message\": \"TypeScript: $ERROR_COUNT type error(s) found. Run: npx tsc --noEmit\"}"
      else
        echo "{\"type\": \"info\", \"message\": \"TypeScript: no type errors\"}"
      fi
    fi
    ;;
  py)
    if command -v mypy &>/dev/null; then
      RESULT=$(mypy "$FILE_PATH" --ignore-missing-imports 2>&1 || true)
      if echo "$RESULT" | grep -q "error:"; then
        echo "{\"type\": \"warning\", \"message\": \"Mypy found type errors in $FILE_PATH\"}"
      fi
    fi
    ;;
esac

exit 0
