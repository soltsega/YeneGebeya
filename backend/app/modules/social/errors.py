"""Domain errors for the social (community) module."""


class SocialError(Exception):
    status_code: int = 400
    code: str = "SOCIAL_ERROR"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.code
        super().__init__(self.message)


class NotAuthenticated(SocialError):
    status_code = 401
    code = "UNAUTHORIZED"

    def __init__(self, message: str = "Please sign in to continue.") -> None:
        super().__init__(message)


class Forbidden(SocialError):
    status_code = 403
    code = "FORBIDDEN"

    def __init__(
        self, message: str = "You do not have permission for this action."
    ) -> None:
        super().__init__(message)


class NotFound(SocialError):
    status_code = 404
    code = "NOT_FOUND"

    def __init__(self, message: str = "Item not found.") -> None:
        super().__init__(message)


class InvalidInput(SocialError):
    status_code = 422
    code = "VALIDATION_ERROR"
