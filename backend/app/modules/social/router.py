"""HTTP routes for comments. Thin: validate, call the service, return."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db

from . import service
from .integration import CurrentUser, EnvelopeRoute, current_user, transaction
from .schemas import CommentIn, CommentOut, ErrorResponse, Page

ERROR_RESPONSES = {
    401: {"model": ErrorResponse, "description": "Unauthorized"},
    403: {"model": ErrorResponse, "description": "Forbidden"},
    404: {"model": ErrorResponse, "description": "Not Found"},
    409: {"model": ErrorResponse, "description": "Conflict"},
    422: {"model": ErrorResponse, "description": "Unprocessable Entity"},
}

router = APIRouter(
    tags=["community"], route_class=EnvelopeRoute, responses=ERROR_RESPONSES
)

Db = Annotated[Session, Depends(get_db)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.get(
    "/listings/{listing_id}/comments",
    operation_id="list_listing_comments",
    response_model=Page[CommentOut],
)
def list_listing_comments(
    db: Db,
    listing_id: int,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[CommentOut]:
    items, total = service.list_listing_comments(db, listing_id, page, page_size)
    return Page[CommentOut](items=items, page=page, page_size=page_size, total=total)


@router.post(
    "/listings/{listing_id}/comments",
    operation_id="add_listing_comment",
    status_code=status.HTTP_201_CREATED,
    response_model=CommentOut,
)
def add_listing_comment(
    db: Db, user: User, listing_id: int, payload: CommentIn
) -> CommentOut:
    with transaction(db):
        result = service.add_listing_comment(db, user.id, listing_id, payload.body)
    return result


@router.delete(
    "/comments/{comment_id}",
    operation_id="delete_comment",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_comment(db: Db, user: User, comment_id: int) -> None:
    with transaction(db):
        service.delete_comment(db, user.id, comment_id)
