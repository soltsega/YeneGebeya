"""Domain errors for the reports and admin module."""

from fastapi import HTTPException, status


def _err(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code, detail={"code": code, "message": message}
    )


def not_found(message: str = "Resource not found.") -> HTTPException:
    return _err(status.HTTP_404_NOT_FOUND, "NOT_FOUND", message)


def conflict(code: str, message: str) -> HTTPException:
    return _err(status.HTTP_409_CONFLICT, code, message)


def bad_request(code: str, message: str) -> HTTPException:
    return _err(status.HTTP_400_BAD_REQUEST, code, message)


def unprocessable(code: str, message: str) -> HTTPException:
    return _err(status.HTTP_422_UNPROCESSABLE_ENTITY, code, message)
