#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

DUMP="${1:?Használat: scripts/restore.sh <dump-fájl>}"
test -f "$DUMP" || { echo "Nincs ilyen dump: $DUMP" >&2; exit 1; }

PG_USER="${POSTGRES_USER:-lovaspont}"
PG_DB="${POSTGRES_DB:-lovaspont}"
TARGET_DB="${TARGET_DB:-lovaspont_restore}"
START="$(date +%s)"

echo "restore start: $(date -Is)"
IFS="|" read -r HORSES INSTRUCTORS BOOKINGS < <(
  docker compose exec -T db psql -U "$PG_USER" -d "$PG_DB" -tAc \
    "SELECT (SELECT count(*) FROM horses), (SELECT count(*) FROM instructors), (SELECT count(*) FROM bookings)"
)
echo "source counts: horses=$HORSES instructors=$INSTRUCTORS bookings=$BOOKINGS"

docker compose exec -T db psql -U "$PG_USER" -d postgres -v ON_ERROR_STOP=1 \
  -c "DROP DATABASE IF EXISTS ${TARGET_DB} WITH (FORCE);" \
  -c "CREATE DATABASE ${TARGET_DB} OWNER ${PG_USER};"

docker compose exec -T db pg_restore -U "$PG_USER" -d "$TARGET_DB" --no-owner --no-privileges < "$DUMP"

IFS="|" read -r R_HORSES R_INSTRUCTORS R_BOOKINGS < <(
  docker compose exec -T db psql -U "$PG_USER" -d "$TARGET_DB" -tAc \
    "SELECT (SELECT count(*) FROM horses), (SELECT count(*) FROM instructors), (SELECT count(*) FROM bookings)"
)
SOURCE_SUM="$(docker compose exec -T db psql -U "$PG_USER" -d "$PG_DB" -tAc \
  "SELECT md5(coalesce(string_agg(id::text || rider_name || start_time::text, ',' ORDER BY id), '')) FROM bookings")"
RESTORED_SUM="$(docker compose exec -T db psql -U "$PG_USER" -d "$TARGET_DB" -tAc \
  "SELECT md5(coalesce(string_agg(id::text || rider_name || start_time::text, ',' ORDER BY id), '')) FROM bookings")"

echo "restored counts: horses=$R_HORSES instructors=$R_INSTRUCTORS bookings=$R_BOOKINGS"
echo "bookings checksum: source=$SOURCE_SUM restored=$RESTORED_SUM"

[ "$HORSES" = "$R_HORSES" ] || { echo "ló darabszám eltér" >&2; exit 1; }
[ "$INSTRUCTORS" = "$R_INSTRUCTORS" ] || { echo "oktató darabszám eltér" >&2; exit 1; }
[ "$BOOKINGS" = "$R_BOOKINGS" ] || { echo "foglalás darabszám eltér" >&2; exit 1; }
[ "$SOURCE_SUM" = "$RESTORED_SUM" ] || { echo "foglalás checksum eltér" >&2; exit 1; }

ELAPSED=$(( $(date +%s) - START ))
echo "restore verified into database: $TARGET_DB"
echo "elapsed: ${ELAPSED}s"
echo "restore end: $(date -Is)"
