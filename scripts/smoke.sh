#!/usr/bin/env bash
set -euo pipefail
BASE_URL="${1:-http://localhost:${API_PORT:-8000}}"

echo "smoke: $BASE_URL"
curl -fsS "$BASE_URL/health" | tee /tmp/lovaspont-smoke-health.json
echo
curl -fsS "$BASE_URL/horses" | jq -e 'length >= 1' >/dev/null
echo "GET /horses: ok"
curl -fsS "$BASE_URL/bookings" | jq -e 'type == "array"' >/dev/null
echo "GET /bookings: ok"
curl -fsS "$BASE_URL/metrics" | grep -q 'http_requests_total'
echo "GET /metrics: ok"
echo "smoke passed at $(date -Is)"
