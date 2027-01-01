"""Integration tests for reports and admin moderation endpoints."""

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
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402

SCHEMA_SQL = Path(__file__).resolve().parents[5] / "database" / "schema.sql"


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to run admin integration tests")
    url = TEST_DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url)
    with engine.begin() as conn:
        if not inspect(conn).has_table("reports"):
            conn.exec_driver_sql(
                SCHEMA_SQL.read_text(encoding="utf-8").replace("%", "%%")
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


def _create_user(
    session: Session, email: str, name: str, role: str = "user"
) -> tuple[int, str]:
    session.execute(
        text(
            "INSERT INTO areas (name) VALUES ('Test Area') "
            "ON CONFLICT (name) DO NOTHING"
        )
    )
    area_id = session.execute(text("SELECT id FROM areas LIMIT 1")).scalar_one()
    uid = session.execute(
        text(
            """
            INSERT INTO users (
                full_name, email, password_hash, display_name, area_id, role
            )
            VALUES (:name, :email, :pw, :name, :area_id, :role)
            RETURNING id
            """
        ),
        {
            "email": email,
            "pw": hash_password("Password1"),
            "name": name,
            "area_id": area_id,
            "role": role,
        },
    ).scalar_one()
    session.flush()
    token, _ = create_access_token(uid)
    return uid, token


def test_report_and_admin_moderation_flow(client: tuple[TestClient, Session]) -> None:
    http, session = client
    admin_id, admin_token = _create_user(
        session, "admin@test.local", "Admin", role="admin"
    )
    seller_id, seller_token = _create_user(session, "seller@test.local", "Seller")
    reporter_id, reporter_token = _create_user(session, "rep@test.local", "Reporter")

    session.execute(
        text(
            "INSERT INTO categories (name) VALUES ('Books') "
            "ON CONFLICT (name) DO NOTHING"
        )
    )
    cat_id = session.execute(text("SELECT id FROM categories LIMIT 1")).scalar_one()
    area_id = session.execute(text("SELECT id FROM areas LIMIT 1")).scalar_one()
    listing_id = session.execute(
        text(
            """
            INSERT INTO listings (
                owner_id, type, title, description, condition, price, category_id,
                area_id, status
            )
            VALUES (
                :owner_id, 'sale', 'Used Textbook', 'Clean condition', 'good',
                250, :cat_id, :area_id, 'available'
            )
            RETURNING id
            """
        ),
        {"owner_id": seller_id, "cat_id": cat_id, "area_id": area_id},
    ).scalar_one()
    session.flush()

    # Create report
    res = http.post(
        "/api/v1/reports",
        json={
            "target_type": "listing",
            "target_id": listing_id,
            "reason": "spam",
            "details": "Duplicate",
        },
        headers={"Authorization": f"Bearer {reporter_token}"},
    )
    assert res.status_code == 201
    report_id = res.json()["id"]

    # Duplicate open report blocked with 409
    dup = http.post(
        "/api/v1/reports",
        json={"target_type": "listing", "target_id": listing_id, "reason": "spam"},
        headers={"Authorization": f"Bearer {reporter_token}"},
    )
    assert dup.status_code == 409

    # Non-admin blocked from admin endpoints
    assert (
        http.get(
            "/api/v1/admin/reports",
            headers={"Authorization": f"Bearer {reporter_token}"},
        ).status_code
        == 403
    )

    # Admin lists and inspects report detail
    listed = http.get(
        "/api/v1/admin/reports?status=open",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    detail = http.get(
        f"/api/v1/admin/reports/{report_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert detail.status_code == 200
    assert detail.json()["target_preview"]["title"] == "Used Textbook"

    # Admin removes content
    removed = http.post(
        f"/api/v1/admin/reports/{report_id}/remove",
        json={"reason": "Spam duplicate"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert removed.status_code == 200
    assert removed.json()["status"] == "resolved"

    # Seller got notified
    notif_count = session.execute(
        text(
            "SELECT COUNT(*) FROM notifications WHERE recipient_id = :uid "
            "AND type = 'content_removed'"
        ),
        {"uid": seller_id},
    ).scalar_one()
    assert notif_count == 1

    # Admin suspends & reinstates seller; cannot suspend self
    assert (
        http.post(
            f"/api/v1/admin/users/{admin_id}/suspend",
            json={"reason": "Self"},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )

    susp = http.post(
        f"/api/v1/admin/users/{seller_id}/suspend",
        json={"reason": "Repeated spam"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert susp.status_code == 200
    assert susp.json()["status"] == "suspended"

    reinst = http.post(
        f"/api/v1/admin/users/{seller_id}/reinstate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert reinst.status_code == 200
    assert reinst.json()["status"] == "active"

    # Admin categories + audit log
    cat_res = http.post(
        "/api/v1/admin/categories",
        json={"name": "Instruments"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert cat_res.status_code == 201
    new_cat_id = cat_res.json()["id"]

    upd_res = http.put(
        f"/api/v1/admin/categories/{new_cat_id}",
        json={"name": "Musical Gear", "is_active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["is_active"] is False

    actions = http.get(
        "/api/v1/admin/actions", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert actions.status_code == 200
    assert actions.json()["total"] >= 5
