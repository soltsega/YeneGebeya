"""Errors raised by the users authentication services.

Each error carries the HTTP status and ``code`` used in the shared error
envelope ``{"error": {"code": ..., "message": ...}}``.
"""


class UsersError(Exception):
    status_code = 400
    code = "BAD_REQUEST"
    message = "The request could not be processed."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message


class InvalidCredentialsError(UsersError):
    status_code = 401
    code = "INVALID_CREDENTIALS"
    message = "Invalid email or password."


class AccountSuspendedError(UsersError):
    status_code = 403
    code = "ACCOUNT_SUSPENDED"
    message = "This account has been suspended."

    def __init__(self, reason: str | None = None) -> None:
        self.reason = reason
        message = f"This account has been suspended: {reason}" if reason else None
        super().__init__(message)


class AccountLockedError(UsersError):
    status_code = 429
    code = "ACCOUNT_LOCKED"
    message = "Too many failed login attempts. Please try again later."
