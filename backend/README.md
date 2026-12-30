# SafeRoute backend — TV345 integration

Python 3.11/FastAPI, real PostgreSQL/PostGIS, approved YOLO checkpoint and an
OSRM routing adapter.

Start with [local setup](../docs/handoff/LOCAL_DEVELOPMENT.md) and
[release evidence](../docs/handoff/RELEASE_READINESS.md). API contract is generated
in docs/api/openapi.json; handoff documents are in docs/handoff/.

From repository root, supply random POSTGRES_PASSWORD and SECRET_KEY then run:
`docker compose -f backend/docker-compose.yml up --build`.
Root build context is required to package model ai/weights/best.pt. Alembic owns schema;
no create_all, implicit demo accounts or in-memory persistence fallback exists.

Host development: install requirements.txt plus requirements-ai.txt in an isolated
Python 3.11 venv. Configure DATABASE_URL/SECRET_KEY in environment or backend/.env,
then from backend run `python -m alembic upgrade head` and
`python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --timeout-keep-alive 75`
(the app drops idle connections after 30 s; the server must keep them longer).

/health is liveness; /ready checks DB/schema and reports AI/risk readiness.
Image URLs require a Bearer token: any signed-in user for a public report, only the
uploader and reviewers for a rejected or unsent one. Routes are scored by one
recorded-hazard policy in every environment, labelled EXPERIMENTAL. Routing needs no key and has
no fixture fallback. AI unavailable returns 503 and
manual reporting remains available.

Verification from repository root: `sh scripts/qa/run_backend_tests.sh`, `python scripts/qa/verify_ai.py`, `python scripts/qa/verify_contract.py`,
and `ruff check backend`. Do not run HTTP suites against a personal/production DB.
Zero-cost policy: no cloud deploy or paid API keys; see infra/README.md and
`python scripts/qa/verify_zero_cost.py`.
