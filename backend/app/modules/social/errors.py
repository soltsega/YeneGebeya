"""Errors raised by the social services, in the shared error envelope."""


class SocialError(Exception):
    status_code = 400
    code = "BAD_REQUEST"
    message = "The request could not be processed."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message


class NotAuthenticated(SocialError):
    status_code = 401
    code = "UNAUTHORIZED"
    message = "Please sign in to continue."


class Forbidden(SocialError):
    status_code = 403
    code = "FORBIDDEN"
    message = "You cannot delete this comment."


class ListingNotFound(SocialError):
    status_code = 404
    code = "NOT_FOUND"
    message = "The listing was not found."


class CommentNotFound(SocialError):
    status_code = 404
    code = "NOT_FOUND"
    message = "The comment was not found."
