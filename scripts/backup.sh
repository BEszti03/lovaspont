#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

PG_USER="${POSTGRES_USER:-lovaspont}"
PG_DB="${POSTGRES_DB:-lovaspont}"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
DUMP="backups/lovaspont-${STAMP}.dump"
mkdir -p backups

echo "backup start: $(date -Is)"
IFS="|" read -r HORSES INSTRUCTORS BOOKINGS < <(
  docker compose exec -T db psql -U "$PG_USER" -d "$PG_DB" -tAc \
    "SELECT (SELECT count(*) FROM horses), (SELECT count(*) FROM instructors), (SELECT count(*) FROM bookings)"
)
echo "source counts: horses=$HORSES instructors=$INSTRUCTORS bookings=$BOOKINGS"

docker compose exec -T db pg_dump -U "$PG_USER" -d "$PG_DB" -Fc > "$DUMP"
test -s "$DUMP" || { echo "üres dump" >&2; exit 1; }

SIZE="$(stat -c %s "$DUMP")"
SHA="$(sha256sum "$DUMP" | cut -d' ' -f1)"
echo "dump: $DUMP"
echo "size: $SIZE bytes"
echo "sha256: $SHA"
echo "backup end: $(date -Is)"
