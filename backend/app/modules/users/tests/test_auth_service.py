from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.dialects import postgresql

from app.modules.users.errors import (
    AccountLockedError,
    AccountSuspendedError,
    InvalidCredentialsError,
)
from app.modules.users.models import User
from app.modules.users.repository import get_user_by_email_for_update
from app.modules.users.security import hash_password
from app.modules.users.service import (
    FAILED_LOGIN_WINDOW,
    LOGIN_LOCK_DURATION,
    MAX_FAILED_LOGIN_ATTEMPTS,
    authenticate_user,
)


class FakeSession:
    def __init__(self, user: User | None) -> None:
        self.user = user
        self.statements = []
        self.flush_calls = 0
        self.commit_calls = 0

    def scalar(self, statement):
        self.statements.append(statement)
        return self.user

    def flush(self) -> None:
        self.flush_calls += 1

    def commit(self) -> None:
        self.commit_calls += 1
        raise AssertionError("Authentication service must never commit.")


def _make_user(
    *,
    email: str = "student@aau.edu.et",
    password: str = "SecurePass123",
    status: str = "active",
    suspension_reason: str | None = None,
    failed_login_count: int = 0,
    failed_login_window_start: datetime | None = None,
    locked_until: datetime | None = None,
) -> User:
    return User(
        full_name="Test Student",
        display_name="Student",
        email=email,
        password_hash=hash_password(password),
        role="user",
        status=status,
        suspension_reason=suspension_reason,
        failed_login_count=failed_login_count,
        failed_login_window_start=failed_login_window_start,
        locked_until=locked_until,
    )


def test_repository_uses_select_for_update():
    captured = {}

    class CapturingSession:
        def scalar(self, statement):
            captured["statement"] = statement
            return None

    get_user_by_email_for_update(CapturingSession(), "student@aau.edu.et")
    compiled = str(
        captured["statement"].compile(dialect=postgresql.dialect())
    )
    assert "FOR UPDATE" in compiled


def test_first_failed_login_starts_window_and_flushes_without_commit():
    now = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    user = _make_user()
    db = FakeSession(user)

    with pytest.raises(InvalidCredentialsError) as exc_info:
        authenticate_user(db, user.email, "WrongPass123", now=now)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_CREDENTIALS"
    assert user.failed_login_count == 1
    assert user.failed_login_window_start == now
    assert user.locked_until is None
    assert db.flush_calls == 1
    assert db.commit_calls == 0


def test_five_failures_within_window_lock_account_and_sixth_returns_429():
    start = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    user = _make_user()
    db = FakeSession(user)

    for attempt in range(1, MAX_FAILED_LOGIN_ATTEMPTS):
        with pytest.raises(InvalidCredentialsError):
            authenticate_user(
                db,
                user.email,
                "WrongPass123",
                now=start + timedelta(minutes=attempt - 1),
            )
        assert user.failed_login_count == attempt
        assert user.failed_login_window_start == start
        assert user.locked_until is None

    fifth_time = start + timedelta(minutes=14)
    with pytest.raises(InvalidCredentialsError):
        authenticate_user(db, user.email, "WrongPass123", now=fifth_time)

    assert user.failed_login_count == MAX_FAILED_LOGIN_ATTEMPTS
    assert user.failed_login_window_start == start
    assert user.locked_until == fifth_time + LOGIN_LOCK_DURATION

    # Both wrong and right passwords must be rejected with 429 while locked.
    for password in ("WrongPass123", "SecurePass123"):
        with pytest.raises(AccountLockedError) as exc_info:
            authenticate_user(
                db,
                user.email,
                password,
                now=fifth_time + timedelta(minutes=1),
            )
        assert exc_info.value.status_code == 429
        assert exc_info.value.code == "ACCOUNT_LOCKED"

    assert db.commit_calls == 0


def test_failure_after_window_expires_resets_window_instead_of_locking():
    start = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    user = _make_user(
        failed_login_count=4,
        failed_login_window_start=start,
    )
    db = FakeSession(user)
    after_window = start + FAILED_LOGIN_WINDOW

    with pytest.raises(InvalidCredentialsError):
        authenticate_user(db, user.email, "WrongPass123", now=after_window)

    assert user.failed_login_count == 1
    assert user.failed_login_window_start == after_window
    assert user.locked_until is None
    assert db.flush_calls == 1
    assert db.commit_calls == 0


def test_failure_after_lock_expires_starts_fresh_window():
    lock_time = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    user = _make_user(
        failed_login_count=5,
        failed_login_window_start=lock_time - timedelta(minutes=5),
        locked_until=lock_time + LOGIN_LOCK_DURATION,
    )
    db = FakeSession(user)
    after_lock = lock_time + LOGIN_LOCK_DURATION

    with pytest.raises(InvalidCredentialsError):
        authenticate_user(db, user.email, "WrongPass123", now=after_lock)

    assert user.failed_login_count == 1
    assert user.failed_login_window_start == after_lock
    assert user.locked_until is None


def test_successful_login_resets_failure_state():
    now = datetime(2026, 12, 26, 10, 20, tzinfo=UTC)
    user = _make_user(
        failed_login_count=3,
        failed_login_window_start=now - timedelta(minutes=2),
        locked_until=now - timedelta(seconds=1),
    )
    db = FakeSession(user)

    result = authenticate_user(db, "  STUDENT@AAU.EDU.ET ", "SecurePass123", now=now)

    assert result is user
    assert user.failed_login_count == 0
    assert user.failed_login_window_start is None
    assert user.locked_until is None
    assert db.flush_calls == 1
    assert db.commit_calls == 0


def test_suspended_account_rejected_independently_of_lockout():
    now = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    user = _make_user(
        status="suspended",
        suspension_reason="Spam listings",
        failed_login_count=5,
        failed_login_window_start=now - timedelta(minutes=2),
        locked_until=now + LOGIN_LOCK_DURATION,
    )
    db = FakeSession(user)

    for password in ("SecurePass123", "WrongPass123"):
        with pytest.raises(AccountSuspendedError) as exc_info:
            authenticate_user(db, user.email, password, now=now)
        assert exc_info.value.status_code == 403
        assert exc_info.value.code == "ACCOUNT_SUSPENDED"
        assert "Spam listings" in exc_info.value.message

    assert user.failed_login_count == 5
    assert db.flush_calls == 0
    assert db.commit_calls == 0


def test_unknown_email_uses_generic_error_message():
    now = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    user = _make_user()

    with pytest.raises(InvalidCredentialsError) as missing_exc:
        authenticate_user(
            FakeSession(None), "missing@aau.edu.et", "SecurePass123", now=now
        )

    with pytest.raises(InvalidCredentialsError) as wrong_pw_exc:
        authenticate_user(
            FakeSession(user), user.email, "WrongPass123", now=now
        )

    assert missing_exc.value.status_code == 401
    assert missing_exc.value.code == "INVALID_CREDENTIALS"
    assert missing_exc.value.message == wrong_pw_exc.value.message


def test_naive_datetime_rejected():
    user = _make_user()
    with pytest.raises(ValueError, match="timezone-aware"):
        authenticate_user(
            FakeSession(user),
            user.email,
            "SecurePass123",
            now=datetime(2026, 12, 26, 10, 0),
        )
