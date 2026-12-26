#!/usr/bin/env bash
# Prepares the local test database: PostgreSQL 17 (the EnterpriseDB installer in
# /Library/PostgreSQL/17) with pgmq 1.5.1, the same versions as our Supabase project.
# Safe to run again. Needs TEST_DATABASE_URL in .env, for example:
#   TEST_DATABASE_URL=postgresql://postgres:YOUR-PASSWORD@127.0.0.1:5432/researchgraph_test
set -euo pipefail

PGMQ_VERSION=1.5.1
PG_BIN="${PG_BIN:-/Library/PostgreSQL/17/bin}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

url="${TEST_DATABASE_URL:-}"
if [[ -z "$url" && -f "$ROOT/.env" ]]; then
  url="$(grep -E '^TEST_DATABASE_URL=' "$ROOT/.env" | tail -1 | cut -d= -f2- || true)"
fi
if [[ -z "$url" ]]; then
  echo "Add TEST_DATABASE_URL to .env first (see the top of this script)." >&2
  exit 1
fi

"$PG_BIN/pg_isready" -q -h 127.0.0.1 -p 5432 || {
  echo "PostgreSQL isn't running on port 5432. Start it, then try again." >&2
  exit 1
}

# pgmq is plain SQL plus a control file. "make install" copies them into PostgreSQL's
# extension folder, which belongs to the system, so it asks for your Mac password.
ext_dir="$("$PG_BIN/pg_config" --sharedir)/extension"
if [[ ! -f "$ext_dir/pgmq--${PGMQ_VERSION}.sql" ]]; then
  echo "Installing pgmq ${PGMQ_VERSION} into PostgreSQL (your Mac password is needed)..."
  work="$(mktemp -d)"
  curl -sSfL "https://github.com/pgmq/pgmq/archive/refs/tags/v${PGMQ_VERSION}.tar.gz" \
    | tar -xz -C "$work"
  make -C "$work/pgmq-${PGMQ_VERSION}/pgmq-extension" PG_CONFIG="$PG_BIN/pg_config"
  sudo make -C "$work/pgmq-${PGMQ_VERSION}/pgmq-extension" install PG_CONFIG="$PG_BIN/pg_config"
  rm -rf "$work"
fi

# Create the test database if it doesn't exist (connects to "postgres" to do it).
db="${url##*/}"
db="${db%%\?*}"
admin_url="${url%/*}/postgres"
if ! "$PG_BIN/psql" "$admin_url" -tAc "select 1 from pg_database where datname = '$db'" \
    | grep -q 1; then
  "$PG_BIN/psql" "$admin_url" -c "create database \"$db\""
fi

echo "Test database ready: $db (PostgreSQL $("$PG_BIN/pg_config" --version | cut -d' ' -f2), pgmq ${PGMQ_VERSION})"
