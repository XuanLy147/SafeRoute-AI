#!/usr/bin/env sh
# Back up the database and the private photos of a Docker Compose deployment.
# Usage: sh scripts/ops/backup.sh DB_CONTAINER APP_CONTAINER [output dir, default backups/]
# The archive holds personal data (emails, photos): keep it private, never commit it.
set -eu
DB=${1:?database container name}
APP=${2:?backend container name}
ROOT=${3:-backups}
export MSYS_NO_PATHCONV=1
umask 077
OUT="$ROOT/saferoute-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT"
# Database first: a photo uploaded meanwhile is then only an extra file, never a missing one.
docker exec "$DB" sh -c 'pg_dump -U "${POSTGRES_USER:-postgres}" -d "$POSTGRES_DB" -Fc' >"$OUT/database.dump"
docker exec "$APP" tar -C /srv/uploads -cf - . >"$OUT/photos.tar"
docker exec -i "$DB" pg_restore --list <"$OUT/database.dump" >/dev/null
tar -tf - <"$OUT/photos.tar" >/dev/null # stdin: tar reads "C:/..." as a host name
(cd "$OUT" && sha256sum database.dump photos.tar >SHA256SUMS)
echo "$OUT"
