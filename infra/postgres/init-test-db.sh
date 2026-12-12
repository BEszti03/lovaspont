#!/bin/sh
set -eu

# Csak helyi fejlesztéshez: külön adatbázis a valódi PostgreSQL-t használó
# integrációs teszteknek.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE DATABASE lovaspont_test OWNER "$POSTGRES_USER";
EOSQL
