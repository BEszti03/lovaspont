#!/usr/bin/env bash
set -euo pipefail

URL="${1:-http://localhost:${API_PORT:-8000}/health}"
ATTEMPTS="${2:-60}"

for attempt in $(seq 1 "$ATTEMPTS"); do
  code="$(curl -sS -o /dev/null -w '%{http_code}' "$URL" 2>/dev/null || true)"
  if [ "$code" = "200" ]; then
    echo "healthy after ${attempt} attempt(s): $URL"
    exit 0
  fi
  sleep 2
done

echo "health check failed after ${ATTEMPTS} attempts: $URL" >&2
exit 1
