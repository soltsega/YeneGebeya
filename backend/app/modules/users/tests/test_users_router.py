"""Integration tests for the auth and users HTTP router."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL or "postgresql+psycopg://test@localhost/test")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, inspect, text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import get_db  # noqa: E402
from app.main import app  # noqa: E402

SCHEMA_SQL = Path(__file__).resolve().parents[5] / "database" / "schema.sql"


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to run users router integration tests")
    url = TEST_DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url)
    with engine.begin() as conn:
        if not inspect(conn).has_table("users"):
            conn.exec_driver_sql(
                SCHEMA_SQL.read_text(encoding="utf-8").replace("%", "%%")
            )
        conn.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "failed_login_window_start timestamptz"
            )
        )
    yield engine
    engine.dispose()


@pytest.fixture
def client(db_engine: Engine) -> Iterator[tuple[TestClient, Session]]:
    conn = db_engine.connect()
    outer = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")

    def override_get_db() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, session
    app.dependency_overrides.clear()
    session.close()
    outer.rollback()
    conn.close()


def test_register_login_profile_and_public_user(
    client: tuple[TestClient, Session],
) -> None:
    http, session = client
    session.execute(
        text("INSERT INTO areas (name) VALUES ('Bole') ON CONFLICT (name) DO NOTHING")
    )
    area_id = session.execute(
        text("SELECT id FROM areas WHERE name = 'Bole'")
    ).scalar_one()
    session.flush()

    reg = http.post(
        "/api/v1/auth/register",
        json={
            "email": "selam@example.com",
            "password": "Password1",
            "full_name": "Selam Tesfaye",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["token"]
    user_id = reg.json()["user"]["id"]

    # Get & update /me
    me = http.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "selam@example.com"

    upd = http.put(
        "/api/v1/me",
        json={"display_name": "Selam Tesfaye", "area_id": area_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert upd.status_code == 200
    assert upd.json()["display_name"] == "Selam Tesfaye"

    # Public user profile must NOT include email
    pub = http.get(f"/api/v1/users/{user_id}")
    assert pub.status_code == 200
    assert "email" not in pub.json()
    assert pub.json()["display_name"] == "Selam Tesfaye"

    # Change password and sign in with new password
    pw = http.put(
        "/api/v1/me/password",
        json={"current_password": "Password1", "new_password": "Password2"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert pw.status_code == 204

    login_ok = http.post(
        "/api/v1/auth/login",
        json={"email": "selam@example.com", "password": "Password2"},
    )
    assert login_ok.status_code == 200

    # Logout returns 204
    out = http.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert out.status_code == 204
