"""Bad input, races and privacy against a disposable running server (no external calls).

Build the image first: docker build -f backend/Dockerfile -t saferoute-tv345:integration .
"""
import io
import os
import secrets
import subprocess
import sys
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from PIL import Image, ImageDraw

IMAGE = "saferoute-tv345:integration"
PASSWORD = "synthetic-password"
failures = []
passed = 0


def check(name, ok, info=""):
    global passed
    if ok:
        passed += 1
    else:
        failures.append(name)
        print("FAIL", name, "|", str(info)[:300])


def refused(name, response):
    check(name, 400 <= response.status_code < 500, (response.status_code, response.text))


def together(n, action):
    """The same action from n threads at once; returns every result."""
    out = []
    threads = [threading.Thread(target=lambda i=i: out.append(action(i))) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


def photo(fmt="JPEG", exif=None):
    image = Image.new("RGB", (800, 600), (120, 120, 118))
    ImageDraw.Draw(image).ellipse((240, 240, 480, 360), fill=(40, 38, 36))
    out = io.BytesIO()
    image.save(out, fmt, **({"exif": exif} if exif else {}))
    return out.getvalue()


def probe(c, sql):
    def register(name):
        r = c.post("/api/v1/auth/register", json={"email": f"{name}@example.com", "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": "Bearer " + r.json()["access_token"]}, r.json()["user_id"]

    def body(**extra):
        return {"latitude": 10.76, "longitude": 106.66, "category_user": "D40", "severity": "HIGH",
                "description": "ổ gà", "client_request_id": str(uuid.uuid4()), **extra}

    def report(headers, **extra):
        return c.post("/api/v1/reports", json=body(**extra), headers=headers)

    def upload(headers, data, mime="image/jpeg"):
        return c.post("/api/v1/images", headers=headers, files={"file": ("p.jpg", data, mime)})

    writer, _ = register("writer")
    voter, voter_id = register("voter")
    reviewer, reviewer_id = register("reviewer")
    admin, admin_id = register("admin")
    sql(f"UPDATE users SET role='REVIEWER' WHERE id={reviewer_id}")
    sql(f"UPDATE users SET role='ADMIN' WHERE id={admin_id}")

    # Accounts
    r = c.post("/api/v1/auth/login", json={"email": "Writer@Example.com", "password": PASSWORD})
    check("login in another letter case", r.status_code == 200, r.text)
    r = c.post("/api/v1/auth/register", json={"email": "WRITER@example.com", "password": PASSWORD})
    check("letter case makes no second account", r.status_code == 409, r.text)
    r = c.post("/api/v1/auth/register", json={"email": "boss@example.com", "password": PASSWORD, "role": "ADMIN"})
    check("nobody registers as ADMIN", r.status_code == 403, r.text)
    codes = together(6, lambda i: c.post("/api/v1/auth/register", json={
        "email": "Race@example.com" if i % 2 else "race@example.com", "password": PASSWORD}).status_code)
    check("one account from simultaneous registrations", sorted(codes) == [200] + [409] * 5, codes)
    for token in ("x", "a.b.c", writer["Authorization"][7:] + "x"):
        r = c.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + token})
        check("broken token", r.status_code == 401, r.text)

    # Reports
    check("guest cannot report", report({}).status_code == 401)
    first = body()
    r = c.post("/api/v1/reports", json=first, headers=writer)
    check("new report waits for review", r.status_code == 201 and r.json()["status"] == "PENDING_VERIFICATION", r.text)
    rid = r.json()["id"]
    r = c.post("/api/v1/reports", json=first, headers=writer)
    check("sending again returns the same report", r.status_code == 200 and r.json()["id"] == rid, r.text)
    again = body()
    ids = together(8, lambda _: c.post("/api/v1/reports", json=again, headers=writer).json().get("id"))
    check("one report from simultaneous sends", len(set(ids)) == 1 and ids[0], ids)
    for name, extra in {
        "NUL in description": {"description": "a\x00b"}, "latitude 91": {"latitude": 91},
        "unknown kind": {"category_user": "xyz"}, "unknown severity": {"severity": "X"},
        "malformed photo id": {"image_id": "zz"}, "photo that does not exist": {"image_id": "0" * 32},
        "older than 7 days": {"observed_at": (datetime.now(UTC) - timedelta(days=8)).isoformat()},
        "description too long": {"description": "x" * 2001},
        "20,000 AI boxes": {"ai_detections": [{"class_code": "D40", "confidence": .9, "bbox": [.1, .1, .2, .2]}] * 20000},
    }.items():
        refused("report: " + name, report(writer, **extra))
    refused("report: latitude NaN", c.post(
        "/api/v1/reports", content=b'{"latitude":NaN,"longitude":106,"category_user":"D40"}',
        headers={**writer, "Content-Type": "application/json"}))
    r = report(writer, observed_at=(datetime.now(UTC) + timedelta(days=2)).isoformat())
    check("fast phone clock never puts a report in the future",
          r.status_code == 201 and datetime.fromisoformat(r.json()["observed_at"]) <= datetime.now(UTC) + timedelta(seconds=5), r.text)
    text = "Ổ gà sâu 😀\nSát lề phải"
    r = report(writer, description=text)
    check("Vietnamese, emoji and line breaks survive", r.status_code == 201 and r.json()["description"] == text, r.text)
    for i in ("99999999999", "0", "-1", "1" + "0" * 20):
        r = c.get("/api/v1/reports/" + i)
        check(f"report id {i}", r.status_code in (404, 422), r.text)
    refused("huge offset", c.get("/api/v1/reports", params={"offset": 10**20}))
    refused("NUL in a filter", c.get("/api/v1/reports", params={"category": "a\x00"}))
    r = c.get("/api/v1/reports", params={"category": "ổ gà"})
    check("filter by the Vietnamese name", rid in [x["id"] for x in r.json()], r.text)
    r = c.get(f"/api/v1/reports/{rid}").json()
    check("public view hides the sender", r["user_id"] is None and not r["is_mine"], r)

    # Votes
    votes = f"/api/v1/reports/{rid}/votes"
    check("no vote on your own report", c.post(votes, json={"vote": "SUPPORT"}, headers=writer).status_code == 403)
    codes = together(6, lambda _: c.post(votes, json={"vote": "SUPPORT"}, headers=voter).status_code)
    check("simultaneous votes count once", sorted(codes) == [201] + [409] * 5, codes)
    for name, sent in {"NUL": {"vote": "SUPPORT", "note": "\x00"}, "unknown": {"vote": "MAYBE"},
                       "number": {"vote": 5}, "list": {"vote": ["SUPPORT"]}, "empty": {}}.items():
        r = c.post(votes, json=sent, headers=reviewer)
        check("vote: " + name, r.status_code == 422, (r.status_code, r.text))

    # Photos
    exif = Image.Exif()
    exif[274] = 6
    exif[0x8825] = {1: "N", 2: (10.0, 46.0, 0.0), 3: "E", 4: (106.0, 40.0, 0.0)}
    picture = photo(exif=exif)
    r = upload(writer, picture)
    check("photo upload", r.status_code == 200, r.text)
    image_id, url = r.json()["image_id"], r.json()["url"]
    stored = Image.open(io.BytesIO(c.get(url, headers=writer).content))
    check("stored photo is upright without GPS", not dict(stored.getexif()) and stored.size == (600, 800), stored.size)
    check("unattached photo is private", c.get(url, headers=voter).status_code == 403 and c.get(url).status_code == 401)
    check("no report with someone else's photo", report(voter, image_id=image_id).status_code == 403)
    r = report(writer, image_id=image_id)
    check("report with a photo", r.status_code == 201, r.text)
    photo_report = r.json()["id"]
    check("a photo belongs to one report", report(writer, image_id=image_id).status_code == 409)
    check("signed-in voters see the photo", c.get(url, headers=voter).status_code == 200)
    frame, mpo = Image.new("RGB", (640, 480), (90, 90, 90)), io.BytesIO()
    frame.save(mpo, "MPO", save_all=True, append_images=[frame])
    r = upload(writer, mpo.getvalue())
    check("MPO phone photo", r.status_code == 200 and r.json()["mime"] == "image/jpeg", r.text)
    for name, data, mime in (("empty", b"", "image/jpeg"), ("text", b"hello", "image/jpeg"), ("cut off", picture[:900], "image/jpeg"),
                             ("6 MB", picture + b"0" * 6 * 1024 * 1024, "image/jpeg"), ("svg", b"<svg/>", "image/svg+xml")):
        refused("photo: " + name, upload(writer, data, mime))
    r = c.post("/api/v1/ai/detect", files={"file": ("p.jpg", picture, "image/jpeg")})
    check("AI answers for a rotated photo", r.status_code == 200, r.text)

    # Review
    status = f"/api/v1/review/reports/{rid}/status"
    check("a USER cannot review", c.patch(status, json={"status": "VERIFIED", "reason": "đúng rồi"}, headers=writer).status_code == 403)
    for name, sent in {"blank reason": {"status": "VERIFIED", "reason": "    "},
                       "back to pending": {"status": "PENDING_VERIFICATION", "reason": "abcdef"},
                       "NUL": {"status": "VERIFIED", "reason": "abc\x00def"},
                       "pending straight to resolved": {"status": "RESOLVED", "reason": "đã sửa xong"}}.items():
        refused("review: " + name, c.patch(status, json=sent, headers=reviewer))
    codes = together(6, lambda i: c.patch(status, json={
        "status": "REJECTED" if i % 2 else "VERIFIED", "reason": "kiểm tra xong"}, headers=reviewer).status_code)
    check("one decision from simultaneous reviews", sorted(codes) == [200] + [409] * 5, codes)
    inbox = c.get("/api/v1/notifications", headers=writer).json()
    check("the sender hears about it once", inbox["unread"] == 1, inbox)
    c.patch(f"/api/v1/review/reports/{photo_report}/status", json={"status": "VERIFIED", "reason": "đúng hư hỏng"}, headers=reviewer)
    r = c.post(f"/api/v1/reports/{photo_report}/votes", json={"vote": "SUPPORT"}, headers=voter)
    check("no vote after a decision", r.status_code == 409, r.text)
    condition = f"/api/v1/reports/{photo_report}/condition"
    check("no renewing your own report", c.put(condition, json={"state": "STILL_THERE"}, headers=writer).status_code == 403)
    c.put(condition, json={"state": "FIXED"}, headers=voter)
    check("'fixed' is only a hint", c.get(f"/api/v1/reports/{photo_report}").json()["status"] == "VERIFIED")

    rejected = report(writer, image_id=upload(writer, photo()).json()["image_id"]).json()
    c.patch(f"/api/v1/review/reports/{rejected['id']}/status", json={"status": "REJECTED", "reason": "ảnh không rõ"}, headers=reviewer)
    detail = f"/api/v1/reports/{rejected['id']}"
    check("a rejected report is gone for others",
          all(c.get(u, headers=h).status_code == 404 for h in ({}, voter) for u in (detail,))
          and c.get(detail + "/votes/mine", headers=voter).status_code == 404)
    check("its photo is locked, its sender still sees it",
          c.get(rejected["image_url"], headers=voter).status_code == 403 and c.get(detail, headers=writer).status_code == 200)
    listed = c.get("/api/v1/reports?status=REJECTED").json() + c.get("/api/v1/reports?limit=1000").json()
    check("it is not on the map", rejected["id"] not in [x["id"] for x in listed])

    # Staff
    for path in ("admin/users", "admin/reports", "admin/overview", "admin/role-audit"):
        got = [c.get("/api/v1/" + path, headers=h).status_code for h in (writer, reviewer, admin)]
        check(path + " is for ADMIN", got == [403, 403, 200], got)
    for path in ("review/queue", "review/history", "review/duplicates", "review/fixed-claims"):
        got = [c.get("/api/v1/" + path, headers=h).status_code for h in (writer, reviewer)]
        check(path + " is for reviewers", got == [403, 200], got)
    for path in ("admin/users", "admin/reports", "review/duplicates"):
        for q in ("\x00", "%", "99999999999", "'"):
            r = c.get("/api/v1/" + path, params={"q": q}, headers=admin)
            check(f"{path} search {q!r}", r.status_code == (422 if q == "\x00" else 200), r.text)
    r = c.patch(f"/api/v1/admin/users/{admin_id}/role", headers=admin,
                json={"role": "USER", "expected_role": "ADMIN", "reason": "thử nghiệm"})
    check("an admin cannot demote themselves", r.status_code == 409, r.text)
    code = c.post(f"/api/v1/admin/users/{voter_id}/reset-code", headers=admin).json()["code"]
    r = c.post("/api/v1/auth/reset-password", json={"email": "VOTER@example.com", "code": code.lower(), "new_password": "another-password"})
    check("reset code works in any letter case", r.status_code == 200, r.text)
    check("old sessions end with the password", c.get("/api/v1/auth/me", headers=voter).status_code == 401)
    check("the last admin stays", c.post("/api/v1/auth/delete-account", json={"password": PASSWORD}, headers=admin).status_code == 409)
    r = c.post("/api/v1/auth/delete-account", json={"password": PASSWORD}, headers=writer)
    check("account deletion", r.status_code == 200, r.text)
    r = c.get(f"/api/v1/reports/{photo_report}").json()
    check("a verified hazard stays without its writer's words", r["description"] is None, r)


def main():
    suffix = secrets.token_hex(5)
    network, password, database = "saferoute-edge-" + suffix, secrets.token_hex(20), "saferoute_test_edge"
    env = {**os.environ, "POSTGRES_PASSWORD": password, "POSTGRES_DB": database, "SECRET_KEY": secrets.token_hex(32),
           "DATABASE_URL": f"postgresql+psycopg2://postgres:{password}@db:5432/{database}", "RATE_LIMIT_ENABLED": "false"}
    ids, network_made = [], False

    def run(*args):
        done = subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8", env=env)
        if done.returncode:
            raise RuntimeError((done.stdout + done.stderr).replace(password, "[REDACTED]").replace(env["SECRET_KEY"], "[REDACTED]"))
        return done.stdout.strip()

    try:
        run("network", "create", network)
        network_made = True
        db = run("run", "-d", "--network", network, "--network-alias", "db", "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB", "postgis/postgis:16-3.4")
        ids.append(db)
        for _ in range(60):
            if subprocess.run(["docker", "exec", db, "pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", database], capture_output=True).returncode == 0:
                break
            time.sleep(1)
        run("run", "--rm", "--network", network, "-e", "DATABASE_URL", IMAGE, "alembic", "upgrade", "head")
        server = run("run", "-d", "--network", network, "-p", "127.0.0.1::8000", "-e", "DATABASE_URL", "-e", "SECRET_KEY", "-e", "RATE_LIMIT_ENABLED", IMAGE)
        ids.append(server)
        port = run("port", server, "8000/tcp").splitlines()[0].rsplit(":", 1)[1]
        # The server may drop a connection after a refused upload; never reuse one.
        with httpx.Client(base_url="http://127.0.0.1:" + port, timeout=40, limits=httpx.Limits(max_keepalive_connections=0)) as client:
            for _ in range(120):
                try:
                    if client.get("/ready").status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(1)
            probe(client, lambda query: run("exec", db, "psql", "-U", "postgres", "-d", database, "-qc", query))
        log = subprocess.run(["docker", "logs", server], capture_output=True, text=True, encoding="utf-8", errors="replace")
        broken = [line for line in (log.stdout + log.stderr).splitlines() if '" 500' in line or "Traceback" in line]
        check("no server error in the log", not broken, broken[:3])
    finally:
        for container in reversed(ids):
            subprocess.run(["docker", "rm", "-f", "-v", container], capture_output=True)
        if network_made:
            subprocess.run(["docker", "network", "rm", network], capture_output=True)
    print(f"EDGE_CASES: {'FAIL' if failures else 'PASS'} ({passed} passed, {len(failures)} failed)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
