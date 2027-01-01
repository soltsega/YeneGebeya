(
    """HTTP routes for community features: listing comments, """
    """posts, post comments (K1, K2)."""
)

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db

from . import service
from .integration import (
    CurrentUser,
    EnvelopeRoute,
    current_user,
    save_post_image,
    transaction,
)
from .schemas import CommentIn, CommentOut, ErrorResponse, Page, PostOut

ERROR_RESPONSES = {
    401: {"model": ErrorResponse, "description": "Unauthorized"},
    403: {"model": ErrorResponse, "description": "Forbidden"},
    404: {"model": ErrorResponse, "description": "Not Found"},
    409: {"model": ErrorResponse, "description": "Conflict"},
    422: {"model": ErrorResponse, "description": "Unprocessable Entity"},
}

router = APIRouter(
    tags=["community"],
    route_class=EnvelopeRoute,
    responses=ERROR_RESPONSES,
)

Db = Annotated[Session, Depends(get_db)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.get(
    "/listings/{listing_id}/comments",
    operation_id="list_listing_comments",
    response_model=Page[CommentOut],
    summary="List Listing Comments",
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
    summary="Add Listing Comment",
)
def add_listing_comment(
    db: Db,
    user: User,
    listing_id: int,
    payload: CommentIn,
) -> CommentOut:
    with transaction(db):
        return service.add_listing_comment(db, user.id, listing_id, payload.body)


@router.delete(
    "/comments/{comment_id}",
    operation_id="delete_comment",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Comment",
)
def delete_comment(db: Db, user: User, comment_id: int) -> Response:
    """The comment's author, or the listing's owner for listing comments."""
    with transaction(db):
        service.delete_comment(db, user.id, comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/posts",
    operation_id="list_posts",
    response_model=Page[PostOut],
    summary="List Posts",
)
def list_posts(
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[PostOut]:
    """Public feed, newest first."""
    items, total = service.list_posts(db, page, page_size)
    return Page[PostOut](items=items, page=page, page_size=page_size, total=total)


@router.post(
    "/posts",
    operation_id="create_post",
    status_code=status.HTTP_201_CREATED,
    response_model=PostOut,
    summary="Create Post",
)
def create_post(
    db: Db,
    user: User,
    body: Annotated[str, Form(min_length=1, max_length=2000)],
    image: Annotated[
        UploadFile | None,
        File(description="Optional JPEG, PNG or WebP, max 5 MB"),
    ] = None,
) -> PostOut:
    """multipart/form-data."""
    image_path = (
        save_post_image(image) if image is not None and image.filename else None
    )
    with transaction(db):
        return service.create_post(db, user.id, body, image_path=image_path)


@router.delete(
    "/posts/{post_id}",
    operation_id="delete_post",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Post",
)
def delete_post(db: Db, user: User, post_id: int) -> Response:
    """Author only."""
    with transaction(db):
        service.delete_post(db, user.id, post_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/posts/{post_id}/comments",
    operation_id="list_post_comments",
    response_model=Page[CommentOut],
    summary="List Post Comments",
)
def list_post_comments(
    db: Db,
    post_id: int,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[CommentOut]:
    items, total = service.list_post_comments(db, post_id, page, page_size)
    return Page[CommentOut](items=items, page=page, page_size=page_size, total=total)


@router.post(
    "/posts/{post_id}/comments",
    operation_id="add_post_comment",
    status_code=status.HTTP_201_CREATED,
    response_model=CommentOut,
    summary="Add Post Comment",
)
def add_post_comment(
    db: Db,
    user: User,
    post_id: int,
    payload: CommentIn,
) -> CommentOut:
    with transaction(db):
        return service.add_post_comment(db, user.id, post_id, payload.body)
