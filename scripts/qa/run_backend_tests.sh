#!/usr/bin/env sh
# Run the full backend suite locally against a throwaway PostGIS container.
# Zero cost: only local Docker images (postgis/postgis, python:3.11-slim).
# Dependencies are installed once per requirements change; test files run in parallel
# groups, each against its own migrated database.
# Usage (repo root): sh scripts/qa/run_backend_tests.sh [pytest args, e.g. -k name]
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
GROUPS_N=${TEST_GROUPS:-4}
HASH=$(cat "$REPO/backend/requirements.txt" "$REPO/backend/requirements-dev.txt" | sha256sum | cut -c1-12)
IMAGE="saferoute-backend-test:$HASH"
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  docker build -q -t "$IMAGE" -f - "$REPO/backend" >/dev/null <<'DOCKER'
FROM python:3.11-slim
COPY requirements.txt requirements-dev.txt /req/
RUN pip install -q --disable-pip-version-check --no-cache-dir -r /req/requirements-dev.txt
DOCKER
fi
N="sr-test-$$"
PW=$(python -c "import secrets;print(secrets.token_hex(16))")
KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
OUT=$(mktemp -d)
cleanup() {
  docker rm -f "$N-db" >/dev/null 2>&1 || true
  docker network rm "$N" >/dev/null 2>&1 || true
  rm -rf "$OUT"
}
trap cleanup EXIT
docker network create "$N" >/dev/null
MSYS_NO_PATHCONV=1 docker run -d --name "$N-db" --network "$N" --network-alias db --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_PASSWORD="$PW" -e POSTGRES_DB=saferoute_test_base postgis/postgis:16-3.4 -c fsync=off >/dev/null
for _ in $(seq 1 60); do docker exec "$N-db" pg_isready -h 127.0.0.1 -U postgres -d saferoute_test_base >/dev/null 2>&1 && break; sleep 1; done
run() { # database, command
  url="postgresql+psycopg2://postgres:$PW@db:5432/$1"
  MSYS_NO_PATHCONV=1 docker run --rm --network "$N" -v "$REPO:/repo:ro" -w /repo/backend \
    -e PYTHONDONTWRITEBYTECODE=1 -e DATABASE_URL="$url" -e SAFEROUTE_TEST_DATABASE_URL="$url" \
    -e SECRET_KEY="$KEY" "$IMAGE" sh -c "$2"
}
run saferoute_test_base "ruff check --no-cache . && alembic upgrade head 2>&1 | tail -1"
i=0
while [ "$i" -lt "$GROUPS_N" ]; do
  docker exec "$N-db" createdb -U postgres -T saferoute_test_base "saferoute_test_$i"
  files=$(cd "$REPO/backend" && ls tests/test_*.py | awk -v n="$GROUPS_N" -v i="$i" 'NR % n == i' | tr '\n' ' ')
  (run "saferoute_test_$i" "python -m pytest $files -q -ra -p no:cacheprovider --runxfail $*"
   echo $? >"$OUT/$i.code") >"$OUT/$i.log" 2>&1 &
  i=$((i + 1))
done
wait
status=0
i=0
while [ "$i" -lt "$GROUPS_N" ]; do
  code=$(cat "$OUT/$i.code" 2>/dev/null || echo 1)
  # 5 = nothing selected in this group (normal with -k).
  case "$code" in 0|5) tail -1 "$OUT/$i.log" ;; *) cat "$OUT/$i.log"; status=1 ;; esac
  i=$((i + 1))
done
exit $status
