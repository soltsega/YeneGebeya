"""PostgreSQL integration tests for N1 migration and login lockout.

Requires ``TEST_DATABASE_URL`` pointing at a disposable PostgreSQL 15+ database.
Skipped automatically when ``TEST_DATABASE_URL`` is not set.
"""

import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or None
# app.core.database reads DATABASE_URL at import time; provide a placeholder so
# pytest collection works in CI (or when DATABASE_URL is exported empty).
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = (
        TEST_DATABASE_URL or "postgresql+psycopg://test@localhost/test"
    )

from app.core.database import _database_url  # noqa: E402
from app.modules.users.errors import (  # noqa: E402
    AccountLockedError,
    AccountSuspendedError,
    InvalidCredentialsError,
)
from app.modules.users.models import User  # noqa: E402
from app.modules.users.repository import create_user  # noqa: E402
from app.modules.users.security import hash_password  # noqa: E402
from app.modules.users.service import authenticate_user  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[4]


def _run_alembic(*args: str, database_url: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="module")
def pg_engine() -> Engine:
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to a disposable PostgreSQL 15+ database")
    _run_alembic("upgrade", "head", database_url=TEST_DATABASE_URL)
    engine = create_engine(_database_url(TEST_DATABASE_URL), pool_pre_ping=True)
    yield engine
    engine.dispose()


def _user_column_map(engine: Engine) -> dict[str, dict]:
    with engine.connect() as conn:
        return {col["name"]: col for col in inspect(conn).get_columns("users")}


def test_migration_upgrades_and_downgrades_failed_login_window_start(
    pg_engine: Engine,
):
    assert TEST_DATABASE_URL is not None

    cols = _user_column_map(pg_engine)
    assert "failed_login_window_start" in cols
    assert cols["failed_login_window_start"]["nullable"] is True
    assert cols["failed_login_window_start"]["type"].timezone is True

    _run_alembic("downgrade", "20261220_0001", database_url=TEST_DATABASE_URL)
    cols_after_down = _user_column_map(pg_engine)
    assert "failed_login_window_start" not in cols_after_down

    _run_alembic("upgrade", "head", database_url=TEST_DATABASE_URL)
    cols_after_up = _user_column_map(pg_engine)
    assert "failed_login_window_start" in cols_after_up
    assert cols_after_up["failed_login_window_start"]["nullable"] is True
    assert cols_after_up["failed_login_window_start"]["type"].timezone is True


def _insert_test_user(
    session_factory: sessionmaker[Session],
    *,
    password: str = "SecurePass123",
    status: str = "active",
    suspension_reason: str | None = None,
) -> tuple[int, str]:
    email = f"n1-{uuid.uuid4().hex}@aau.edu.et"
    with session_factory() as db:
        user = create_user(
            db,
            full_name="Test Student",
            display_name="Student",
            email=email,
            password_hash=hash_password(password),
        )
        if status == "suspended":
            user.status = "suspended"
            user.suspension_reason = suspension_reason or "Policy violation"
        db.commit()
        return user.id, email


def _delete_test_user(session_factory: sessionmaker[Session], user_id: int) -> None:
    with session_factory() as db:
        db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
        db.commit()


def test_lockout_window_reset_and_suspension_on_postgres(pg_engine: Engine):
    session_factory = sessionmaker(bind=pg_engine, expire_on_commit=False)
    user_id, email = _insert_test_user(session_factory)
    suspended_id, suspended_email = _insert_test_user(
        session_factory, status="suspended", suspension_reason="Repeated abuse"
    )
    try:
        t0 = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)

        # 5 failures inside 15 minutes trigger a lock; 6th attempt gets 429.
        for i in range(5):
            with session_factory() as db:
                with pytest.raises(InvalidCredentialsError):
                    authenticate_user(
                        db, email, "WrongPass123", now=t0 + timedelta(minutes=i)
                    )
                db.commit()

        with session_factory() as db:
            with pytest.raises(AccountLockedError):
                authenticate_user(
                    db, email, "SecurePass123", now=t0 + timedelta(minutes=5)
                )
            db.rollback()

        # After lock expiry, a valid login clears count, window, and lock.
        with session_factory() as db:
            authed = authenticate_user(
                db, email, "SecurePass123", now=t0 + timedelta(minutes=20)
            )
            db.commit()
            assert authed.failed_login_count == 0
            assert authed.failed_login_window_start is None
            assert authed.locked_until is None

        # Suspended account cannot authenticate.
        with session_factory() as db:
            with pytest.raises(AccountSuspendedError) as exc_info:
                authenticate_user(db, suspended_email, "SecurePass123", now=t0)
            assert "Repeated abuse" in exc_info.value.message
            db.rollback()
    finally:
        _delete_test_user(session_factory, user_id)
        _delete_test_user(session_factory, suspended_id)


def test_concurrent_failed_logins_cannot_bypass_limit(pg_engine: Engine):
    session_factory = sessionmaker(bind=pg_engine, expire_on_commit=False)
    user_id, email = _insert_test_user(session_factory)
    workers = 8
    barrier = Barrier(workers)
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)

    def attempt_login() -> str:
        barrier.wait()
        with session_factory() as db:
            try:
                authenticate_user(db, email, "WrongPass123", now=now)
                db.commit()
                return "ok"
            except InvalidCredentialsError:
                db.commit()
                return "invalid"
            except AccountLockedError:
                db.rollback()
                return "locked"

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(pool.map(lambda _: attempt_login(), range(workers)))

        assert outcomes.count("invalid") == 5
        assert outcomes.count("locked") == workers - 5

        with session_factory() as db:
            user = db.get(User, user_id)
            assert user is not None
            assert user.failed_login_count == 5
            assert user.locked_until == now + timedelta(minutes=15)
    finally:
        _delete_test_user(session_factory, user_id)
