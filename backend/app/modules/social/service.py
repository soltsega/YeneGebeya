"""Comment services. They receive the session and never commit."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.messaging.service import notify

from .errors import CommentNotFound, Forbidden, ListingNotFound
from .integration import media_url
from .models import Comment
from .refs import areas, listings, users
from .schemas import CommentOut, OwnerCard


def _listing_owner(db: Session, listing_id: int) -> int:
    """Owner of a visible listing. Removed listings count as not found."""
    owner_id = db.scalar(
        select(listings.c.owner_id).where(
            listings.c.id == listing_id, listings.c.removed.is_(False)
        )
    )
    if owner_id is None:
        raise ListingNotFound()
    return owner_id


def _to_out(db: Session, comments: list[Comment]) -> list[CommentOut]:
    rows = db.execute(
        select(
            users.c.id,
            users.c.display_name,
            users.c.photo_path,
            areas.c.name.label("area"),
        )
        .select_from(users.outerjoin(areas, areas.c.id == users.c.area_id))
        .where(users.c.id.in_({c.author_id for c in comments}))
    )
    authors = {
        row.id: OwnerCard(
            id=row.id,
            display_name=row.display_name,
            photo_url=media_url(row.photo_path),
            area=row.area,
        )
        for row in rows
    }
    return [
        CommentOut(
            id=c.id,
            author=authors[c.author_id],
            body=c.body,
            created_at=c.created_at,
        )
        for c in comments
    ]


def list_listing_comments(
    db: Session, listing_id: int, page: int, page_size: int
) -> tuple[list[CommentOut], int]:
    """Visible comments on a listing, oldest first, and the total count."""
    _listing_owner(db, listing_id)
    filters = (Comment.listing_id == listing_id, Comment.removed.is_(False))
    total = db.scalar(select(func.count()).select_from(Comment).where(*filters))
    comments = db.scalars(
        select(Comment)
        .where(*filters)
        .order_by(Comment.created_at, Comment.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return _to_out(db, list(comments)), total or 0


def add_listing_comment(
    db: Session, author_id: int, listing_id: int, body: str
) -> CommentOut:
    owner_id = _listing_owner(db, listing_id)
    comment = Comment(author_id=author_id, listing_id=listing_id, body=body)
    db.add(comment)
    db.flush()
    db.refresh(comment)
    if owner_id != author_id:
        notify(db, owner_id, "comment", f"/listings/{listing_id}")
    return _to_out(db, [comment])[0]


def delete_comment(db: Session, user_id: int, comment_id: int) -> None:
    """Hide a comment. Allowed for its author or the listing's owner."""
    comment = db.get(Comment, comment_id)
    if comment is None or comment.removed:
        raise CommentNotFound()
    if comment.author_id != user_id:
        owner_id = None
        if comment.listing_id is not None:
            owner_id = db.scalar(
                select(listings.c.owner_id).where(listings.c.id == comment.listing_id)
            )
        if owner_id != user_id:
            raise Forbidden()
    comment.removed = True
    db.flush()
