#!/usr/bin/env sh
# Run the full backend suite locally against a throwaway PostGIS container.
# Zero cost: only local Docker images (postgis/postgis, python:3.11-slim).
# Usage (repo root): sh scripts/qa/run_backend_tests.sh [extra pytest args]
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
N="sr-test-$$"
PW=$(python -c "import secrets;print(secrets.token_hex(16))")
KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
DB=saferoute_test_local
cleanup() { docker stop "$N-db" >/dev/null 2>&1 || true; docker network rm "$N" >/dev/null 2>&1 || true; }
trap cleanup EXIT
docker network create "$N" >/dev/null
docker run -d --rm --name "$N-db" --network "$N" --network-alias db \
  -e POSTGRES_PASSWORD="$PW" -e POSTGRES_DB="$DB" postgis/postgis:16-3.4 >/dev/null
for _ in $(seq 1 60); do docker exec "$N-db" pg_isready -h 127.0.0.1 -U postgres -d "$DB" >/dev/null 2>&1 && break; sleep 2; done
sleep 3
URL="postgresql+psycopg2://postgres:$PW@db:5432/$DB"
docker volume create saferoute-pip-cache >/dev/null
MSYS_NO_PATHCONV=1 docker run --rm --network "$N" -v "$REPO:/repo:ro" -v saferoute-pip-cache:/root/.cache/pip \
  -w /repo/backend -e PYTHONDONTWRITEBYTECODE=1 -e DATABASE_URL="$URL" -e SAFEROUTE_TEST_DATABASE_URL="$URL" \
  -e SECRET_KEY="$KEY" python:3.11-slim sh -c "
    pip install -q --disable-pip-version-check -r requirements-dev.txt >/dev/null 2>&1
    ruff check --no-cache . && alembic upgrade head 2>&1 | tail -1 && python -m pytest tests -q -ra -p no:cacheprovider --runxfail $*"
