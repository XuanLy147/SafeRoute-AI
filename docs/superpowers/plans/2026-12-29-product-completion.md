# SafeRoute product completion plan

> **For agentic workers:** executed natively, task by task, on `feature/h-product-completion`.
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** fix the product gaps found in the 2026-12-29 senior review, so the core promise (compare
routes by recorded hazards) is correct in production and reports have a full life cycle.

**Architecture:** one evidence scorer for every environment; the report life cycle and
notifications are computed by the server and only shown by Android; report sending becomes
idempotent so Android can safely queue it with WorkManager.

**Tech stack:** FastAPI, SQLAlchemy, Alembic, PostGIS; Android Java 17 + XML, WorkManager.

**Spec:** the review findings, restated as tasks below, plus `AGENTS.md`.

## Global constraints

- Zero cost forever: no paid API, card-required tier, Firebase or cloud deploy.
- New reports start `PENDING_VERIFICATION`; only REVIEWER/ADMIN make official decisions.
- Never say a route is safe; only "fewer recorded hazards".
- No self-vote, self-review or self-confirmation. Public responses never reveal who sent or reviewed.
- Few icons, no emoji, Vietnamese UI text in string resources.
- Commit locally per task. No push or merge without the owner's approval.

## Decisions

| Topic | Value |
|---|---|
| Scoring revision | `recorded-hazards-v2-2026-12-29`, status `EXPERIMENTAL` in every environment |
| Same hazard | same family (cracks D00/D10/D20/"Nứt đường" together) within 15 m, counted once |
| `Repair` | listed near the route, contributes 0 points |
| Freshness | 1.0 up to 7 days, 0.7 up to 30, 0.4 up to 180, since the last confirmation |
| Leaves map and scoring | verified: 180 days without confirmation; pending: 30 days |
| Allowed categories | D00, D10, D20, D40, Repair, Nứt đường, Ngập nước, Vật cản, Đường gồ ghề |
| New status | `RESOLVED`, only from `VERIFIED`, only by a reviewer who did not send the report |
| Forgotten password | an admin issues a one-time code (30 minutes); no mail service is needed |

## Review focus

1. Ten people report one pothole from slightly different GPS points: counted once.
2. The app loses the network after the server saved the report: retry returns the same report.
3. A hazard is confirmed again after 170 days: it stays on the map.
4. A user deletes the account while verified reports exist: hazards stay, identity goes.
5. Sign-in on a second phone after a password change: the old token stops working.

## Tasks

### Task 1: One scoring path
Files: `backend/app/modules/routing/{evidence_scoring,hazards,router,service,schemas}.py`,
`core/config.py`, `main.py`, `moderation/router.py`; delete `modules/risk/`, `routing/adapter.py`.
Produces: `REVISION`, `assess_comparison(result, now=None)`, `cluster(hazards)`.
- [x] Tests: production compare returns `SAFETY_LOWEST_RISK`; clustering at 10 m and 40 m; Repair is 0
- [x] Implement, remove the legacy scorer, its settings and the Google adapter
- [x] Full backend suite passes; commit

### Task 2: Report life cycle
Files: migration `0005_report_lifecycle`, `entities.py`, `reports/`, `review/`, `moderation/`.
Produces: `active_filter(now)`; `PUT /reports/{id}/condition {state: STILL_THERE|FIXED}`;
`GET /review/fixed-claims`; `last_confirmed_at`, `still_there_count`, `fixed_count`, `is_expired`.
- [x] Tests: allowed categories; RESOLVED transitions; expiry; confirmation extends life
- [x] Implement; migration up, down and up again; commit

### Task 3: Notifications and idempotent sending
Produces: `GET /notifications` → `{unread, items[]}`, `POST /notifications/read`;
`client_request_id` (UUID) on `POST /reports`.
- [x] Tests: decision notifies only the submitter; same request id returns the same report
- [x] Implement; commit

### Task 4: Account
Produces: `POST /auth/change-password`, `POST /auth/reset-password`, `DELETE /auth/me`,
`POST /admin/users/{id}/reset-code`; token claim `ver`.
- [x] Tests: old token refused; code works once and expires; deletion anonymises; last admin kept
- [x] Implement; commit

### Task 5: Operations
- [x] `scripts/ops/backup.sh` and `restore.sh`, proven by a real backup and restore round trip
- [x] Android CI failures on Linux fixed; reproduced with a dual-stack localhost (`-PtestHostsFile`), not in a Linux container
- [x] README, runbook, OpenAPI export; commit

### Task 6: Android
- [x] Detail: "still there" / "fixed", reviewer marks as resolved, new status styling
- [x] Notifications screen with unread mark; placeholder entries removed
- [x] Change password, forgotten password, delete account
- [x] Offline queue with WorkManager; submission logic leaves `ReportWizardFragment`
- [x] JVM tests, lint, screenshots reviewed; commit

### Task 7: Final gate
- [x] Backend, Android, lint, zero-cost and contract gates; live end-to-end on a production-mode backend
- [x] Code review of the whole branch, fixes, report

## Not solvable in code alone

- AI accuracy on Vietnamese roads needs labelled phone photos taken by people.
- The licence of the third-party checkpoint must be confirmed with its author.
- A public server needs a machine the owner controls; motorbike routing needs a self-hosted OSRM.

## Result (2026-12-29)

| Check | Result |
|---|---|
| Backend suite and lint | 195 passed |
| New backend tests on the code before the review fixes | 7 failed, as they should |
| Android JVM tests | 132 passed; 5 screenshot tests run only with `-Pscreenshots` |
| Android lint, debug, test and signed release APK | PASS, 0 lint errors |
| Live check: two production-mode deployments, real AI and OSRM, backup and restore | PASS |
| Container, contract and zero-cost gates | PASS |
| Whole-branch review | 19 findings, all fixed |

Run on a Redmi phone over USB against a local server, evening of 2026-12-29:

| On the phone | Result |
|---|---|
| Registration, map, pins, list, opening a report | works after the fixes below |
| Photo of someone else's report, vote, "still there / repaired" | works |
| Notification and bell dot after a decision | works |
| Report written while the server was down | sent by itself 8 s after it returned, once |
| Password change, account deletion | works; old session and old password refused |
| Route comparison with a hazard on one route | recommends the route without it |
| Rotation | map and pins kept; landscape is cramped |

Defects this run found, all fixed:

- Positions of stored reports were read as 0,0 since phase F (`shapely` removed, error swallowed), so no hazard pin
  was ever visible and the training export had no usable area. Tests had passed on the echo of the request.
- Returning to a map screen showed the whole world; the panel covered pins; route lines were too thick.
- Two windows checking one session signed the slower one out of its check.
- One write failed once after a pause. The cause is probably a connection the server had just closed: the attempt to
  reproduce it (9 writes around the 5 s limit) did not fail. Idle limits now differ (server 75 s, app 30 s).

Not run: GitHub Actions (nothing pushed), other phone models, camera and GPS on the road.
