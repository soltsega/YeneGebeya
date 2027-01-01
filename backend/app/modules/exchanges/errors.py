"""Domain errors for the exchanges module."""


class ExchangeError(Exception):
    status_code: int = 400
    code: str = "EXCHANGE_ERROR"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.code
        super().__init__(self.message)


class NotAuthenticated(ExchangeError):
    status_code = 401
    code = "UNAUTHORIZED"

    def __init__(self, message: str = "Please sign in to continue.") -> None:
        super().__init__(message)


class Forbidden(ExchangeError):
    status_code = 403
    code = "FORBIDDEN"

    def __init__(
        self, message: str = "You do not have permission for this exchange."
    ) -> None:
        super().__init__(message)


class NotFound(ExchangeError):
    status_code = 404
    code = "NOT_FOUND"

    def __init__(self, message: str = "Exchange proposal not found.") -> None:
        super().__init__(message)


class InvalidTransition(ExchangeError):
    status_code = 409
    code = "INVALID_TRANSITION"

    def __init__(
        self, message: str = "This action is not allowed in the current state."
    ) -> None:
        super().__init__(message)


class InvalidInput(ExchangeError):
    status_code = 422
    code = "VALIDATION_ERROR"
