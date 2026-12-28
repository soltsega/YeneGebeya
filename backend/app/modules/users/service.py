"""Authentication and login lockout service for the users module.

Services receive the SQLAlchemy session and never call ``commit()``.
"""

from datetime import UTC, datetime, timedelta
from functools import lru_cache

from sqlalchemy.orm import Session

from app.modules.users.errors import (
    AccountLockedError,
    AccountSuspendedError,
    InvalidCredentialsError,
)
from app.modules.users.models import User
from app.modules.users.repository import get_user_by_email_for_update
from app.modules.users.security import hash_password, verify_password

MAX_FAILED_LOGIN_ATTEMPTS = 5
FAILED_LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LOCK_DURATION = timedelta(minutes=15)


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    # Matches the configured Argon2id cost so missing emails take similar time.
    return hash_password("timing-normalization-placeholder-1")


def _utc_now(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(UTC)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be a timezone-aware datetime.")
    return now.astimezone(UTC)


def _reset_failed_login_state(user: User) -> None:
    user.failed_login_count = 0
    user.failed_login_window_start = None
    user.locked_until = None


def _record_failed_login(user: User, now: datetime) -> None:
    lock_expired = user.locked_until is not None and user.locked_until <= now
    window_expired = (
        user.failed_login_window_start is None
        or (now - user.failed_login_window_start) >= FAILED_LOGIN_WINDOW
    )

    if lock_expired or window_expired or user.failed_login_count <= 0:
        user.failed_login_count = 1
        user.failed_login_window_start = now
        user.locked_until = None
    else:
        user.failed_login_count += 1
        if user.failed_login_count >= MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + LOGIN_LOCK_DURATION


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    *,
    now: datetime | None = None,
) -> User:
    """Authenticate a user with row-locked brute-force protection.

    Locks the user row with ``SELECT ... FOR UPDATE`` before inspecting or
    updating login failure state so concurrent attempts cannot bypass the
    lockout threshold. Never commits the session.

    Note for callers: when ``InvalidCredentialsError`` is raised for an
    existing active account, the updated failure counter/lock is flushed into
    the active transaction. Commit that transaction (rather than rolling it
    back) so the failure state persists and releases the row lock.

    Raises:
        AccountSuspendedError: HTTP 403 if the account is suspended, checked
            independently of lockout state.
        AccountLockedError: HTTP 429 if the account is currently locked.
        InvalidCredentialsError: HTTP 401 with a generic message if the email
            does not exist or the password is incorrect.
    """
    current_time = _utc_now(now)
    normalized_email = email.strip().lower()

    user = get_user_by_email_for_update(db, normalized_email)
    if user is None:
        verify_password(password, _dummy_password_hash())
        raise InvalidCredentialsError()

    if user.status == "suspended":
        raise AccountSuspendedError(user.suspension_reason)

    if user.locked_until is not None and user.locked_until > current_time:
        raise AccountLockedError()

    if not verify_password(password, user.password_hash):
        _record_failed_login(user, current_time)
        db.flush()
        raise InvalidCredentialsError()

    _reset_failed_login_state(user)
    db.flush()
    return user
