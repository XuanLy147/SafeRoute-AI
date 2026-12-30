"""Newest migration on data: down, up again, and no difference from the models."""

import os
import subprocess
import sys
import uuid
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.models.entities import Base

BACKEND = Path(__file__).resolve().parents[1]


def test_lifecycle_migration_round_trip_keeps_reports():
    server = make_url(os.environ["SAFEROUTE_TEST_DATABASE_URL"])
    assert server.database.startswith("saferoute_test_")
    name = "saferoute_test_mig_" + uuid.uuid4().hex[:8]
    admin = create_engine(server.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"CREATE DATABASE {name}"))
    url = server.set(database=name).render_as_string(hide_password=False)
    engine = create_engine(url)

    def alembic(*args):
        done = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, capture_output=True, text=True,
                              env={**os.environ, "DATABASE_URL": url})
        assert done.returncode == 0, done.stderr[-2000:]

    try:
        alembic("upgrade", "head")
        with engine.begin() as conn:
            user = conn.scalar(text("INSERT INTO users(email,password_hash,role,created_at) "
                                    "VALUES ('m@example.invalid','x','USER',now()) RETURNING id"))
            for status in ("VERIFIED", "RESOLVED"):
                conn.execute(text("INSERT INTO reports(user_id,category_user,status,severity,location,observed_at) VALUES "
                                  "(:u,'D40',:s,'HIGH',ST_SetSRID(ST_MakePoint(106,10),4326),now())"),
                             {"u": user, "s": status})
        alembic("downgrade", "0004_prediction_source")
        with engine.connect() as conn:
            assert conn.scalars(text("SELECT status::text FROM reports")).all() == ["VERIFIED", "VERIFIED"]
        alembic("upgrade", "head")
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM reports")) == 2
            conn.execute(text("SET search_path TO public"))
            context = MigrationContext.configure(conn, opts={
                "include_object": lambda obj, name, kind, reflected, other: not (kind == "table" and name == "spatial_ref_sys"),
                "compare_type": True, "compare_server_default": True})
            assert compare_metadata(context, Base.metadata) == []
        alembic("downgrade", "base")
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


def test_old_emails_become_lower_case_and_clashing_accounts_stop_the_migration():
    server = make_url(os.environ["SAFEROUTE_TEST_DATABASE_URL"])
    assert server.database.startswith("saferoute_test_")
    name = "saferoute_test_mail_" + uuid.uuid4().hex[:8]
    admin = create_engine(server.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"CREATE DATABASE {name}"))
    url = server.set(database=name).render_as_string(hide_password=False)
    engine = create_engine(url)

    def upgrade(revision):
        return subprocess.run([sys.executable, "-m", "alembic", "upgrade", revision], cwd=BACKEND, capture_output=True,
                              text=True, env={**os.environ, "DATABASE_URL": url})

    def emails():
        with engine.connect() as conn:
            return conn.scalars(text("SELECT email FROM users ORDER BY id")).all()

    insert = text("INSERT INTO users(email,password_hash,role,created_at) VALUES (:e,'x','USER',now())")
    try:
        assert upgrade("0005_report_lifecycle").returncode == 0
        with engine.begin() as conn:
            for email in ("An@Example.com", "binh@example.com", "an@example.com"):
                conn.execute(insert, {"e": email})
        stopped = upgrade("head")
        assert stopped.returncode != 0 and "1, 3" in stopped.stderr
        assert "an@example.com" not in stopped.stderr.lower()  # Logs name accounts by number, not by email.
        assert emails() == ["An@Example.com", "binh@example.com", "an@example.com"]
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM users WHERE id = 3"))
        assert upgrade("head").returncode == 0
        assert emails() == ["an@example.com", "binh@example.com"]
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()
