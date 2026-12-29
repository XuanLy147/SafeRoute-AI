#!/usr/bin/env sh
# Restore a backup made by backup.sh into a NEW, EMPTY deployment.
# Usage: sh scripts/ops/restore.sh BACKUP_DIR DB_CONTAINER APP_CONTAINER
# Refuses a database that already has users: it never overwrites live data.
set -eu
IN=${1:?backup directory}
DB=${2:?database container name}
APP=${3:?backend container name}
export MSYS_NO_PATHCONV=1
(cd "$IN" && sha256sum -c SHA256SUMS >/dev/null)
sql() { docker exec "$DB" sh -c 'psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-postgres}" -d "$POSTGRES_DB" -tAc "$1"' sh "$1"; }
if [ "$(sql "SELECT to_regclass('public.users') IS NOT NULL")" = t ] && [ "$(sql 'SELECT count(*) FROM users')" != 0 ]; then
  echo "Refusing: this database already has users. Restore into an empty deployment." >&2
  exit 1
fi
docker exec -i "$DB" sh -c 'pg_restore --clean --if-exists --no-owner --exit-on-error --single-transaction \
  -U "${POSTGRES_USER:-postgres}" -d "$POSTGRES_DB" -n public' <"$IN/database.dump"
docker exec -i "$APP" tar -C /srv/uploads -xf - <"$IN/photos.tar"
echo "Restored $(sql 'SELECT count(*) FROM reports') reports, $(sql 'SELECT count(*) FROM users') users"
