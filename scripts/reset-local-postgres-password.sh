#!/usr/bin/env bash
# Sets a new password for the "postgres" user of the LOCAL PostgreSQL 17
# (EnterpriseDB installer), for when the old one is lost. Then saves
# TEST_DATABASE_URL in .env and prepares the test database.
#
# How: for a few seconds, PostgreSQL lets "postgres" connect from this Mac without
# a password; the new password is set; the old access rules are always put back.
set -euo pipefail

PG=/Library/PostgreSQL/17
DATA="$PG/data"
HBA="$DATA/pg_hba.conf"
BACKUP="$HBA.before-reset"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

read -r -s -p "New password for the local postgres user (8+ letters and numbers): " pw; echo
read -r -s -p "Type it again: " pw2; echo
[[ "$pw" == "$pw2" ]] || { echo "The two passwords differ. Nothing was changed." >&2; exit 1; }
[[ "$pw" =~ ^[A-Za-z0-9]{8,}$ ]] || {
  echo "Use at least 8 letters and numbers only. Nothing was changed." >&2; exit 1; }

cd /tmp  # the postgres user can't read your home folder

echo "Your Mac password is needed to change PostgreSQL's access rules for a moment."
sudo cp -p "$HBA" "$BACKUP"
restore() {
  sudo cp -p "$BACKUP" "$HBA"
  sudo -u postgres "$PG/bin/pg_ctl" reload -D "$DATA" >/dev/null
  sudo rm -f "$BACKUP"
  echo "PostgreSQL's access rules are back as they were."
}
trap restore EXIT

# Rules are read top to bottom: this first line lets only "postgres", only through
# this Mac's local socket, in without a password.
sudo sh -c "{ echo 'local all postgres trust'; cat '$BACKUP'; } > '$HBA'"
sudo -u postgres "$PG/bin/pg_ctl" reload -D "$DATA" >/dev/null
sleep 1

# The password goes in through stdin (printf is built into bash), so it never
# appears in a command line that other programs could see.
printf '\\set pw %s\nalter user postgres password :%s;\n' "$pw" "'pw'" \
  | "$PG/bin/psql" -X -q -h /tmp -U postgres -d postgres -v ON_ERROR_STOP=1
echo "New password set."

trap - EXIT
restore

# Save the test database address in .env (git-ignored), replacing an older line.
line="TEST_DATABASE_URL=postgresql://postgres:${pw}@127.0.0.1:5432/researchgraph_test"
touch "$ROOT/.env"
grep -v '^TEST_DATABASE_URL=' "$ROOT/.env" > "$ROOT/.env.tmp" || true
echo "$line" >> "$ROOT/.env.tmp"
mv "$ROOT/.env.tmp" "$ROOT/.env"
echo "Saved TEST_DATABASE_URL in .env."

"$ROOT/scripts/test-db.sh"
