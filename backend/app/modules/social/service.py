"""Business rules for listing comments, posts, and post comments (K1, K2).

Services receive the SQLAlchemy session and never call ``commit()``.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.messaging.service import notify

from . import refs
from .errors import Forbidden, InvalidInput, NotFound
from .integration import media_url
from .models import Comment, Post
from .schemas import CommentOut, OwnerCard, PostOut


def _user_cards(db: Session, user_ids: Iterable[int]) -> dict[int, OwnerCard]:
    ids = set(user_ids)
    if not ids:
        return {}
    rows = db.execute(
        select(
            refs.users.c.id,
            refs.users.c.display_name,
            refs.users.c.photo_path,
            refs.areas.c.name.label("area"),
        )
        .select_from(
            refs.users.outerjoin(refs.areas, refs.users.c.area_id == refs.areas.c.id)
        )
        .where(refs.users.c.id.in_(ids))
    ).all()
    return {
        row.id: OwnerCard(
            id=row.id,
            display_name=row.display_name,
            photo_url=media_url(row.photo_path),
            area=row.area,
        )
        for row in rows
    }


def _comment_out(comment: Comment, author: OwnerCard) -> CommentOut:
    return CommentOut(
        id=comment.id,
        author=author,
        body=comment.body,
        created_at=comment.created_at,
    )


def _active_listing_owner(db: Session, listing_id: int) -> int:
    row = db.execute(
        select(refs.listings.c.owner_id, refs.listings.c.removed).where(
            refs.listings.c.id == listing_id
        )
    ).one_or_none()
    if row is None or row.removed:
        raise NotFound("Listing not found.")
    return int(row.owner_id)


def _active_post(db: Session, post_id: int) -> Post:
    post = db.get(Post, post_id)
    if post is None or post.removed:
        raise NotFound("Post not found.")
    return post


def list_listing_comments(
    db: Session, listing_id: int, page: int = 1, page_size: int = 20
) -> tuple[list[CommentOut], int]:
    _active_listing_owner(db, listing_id)
    conditions = [Comment.listing_id == listing_id, Comment.removed.is_(False)]
    total = int(
        db.scalar(select(func.count()).select_from(Comment).where(*conditions)) or 0
    )
    rows = (
        db.scalars(
            select(Comment)
            .where(*conditions)
            .order_by(Comment.created_at.asc(), Comment.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    authors = _user_cards(db, [c.author_id for c in rows])
    return [_comment_out(c, authors[c.author_id]) for c in rows], total


def add_listing_comment(
    db: Session, user_id: int, listing_id: int, body: str
) -> CommentOut:
    owner_id = _active_listing_owner(db, listing_id)
    text = body.strip()
    if not text:
        raise InvalidInput("Comment cannot be empty.")
    if len(text) > 500:
        raise InvalidInput("Comment must be 500 characters or fewer.")

    comment = Comment(author_id=user_id, listing_id=listing_id, body=text)
    db.add(comment)
    db.flush()

    if owner_id != user_id:
        notify(db, user_id=owner_id, type="comment", link=f"/listings/{listing_id}")

    author = _user_cards(db, [user_id])[user_id]
    return _comment_out(comment, author)


def list_posts(
    db: Session, page: int = 1, page_size: int = 20
) -> tuple[list[PostOut], int]:
    total = int(
        db.scalar(
            select(func.count()).select_from(Post).where(Post.removed.is_(False))
        )
        or 0
    )
    rows = db.scalars(
        select(Post)
        .where(Post.removed.is_(False))
        .order_by(Post.created_at.desc(), Post.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    if not rows:
        return [], total

    post_ids = [p.id for p in rows]
    counts = dict(
        db.execute(
            select(Comment.post_id, func.count())
            .where(Comment.post_id.in_(post_ids), Comment.removed.is_(False))
            .group_by(Comment.post_id)
        ).all()
    )
    authors = _user_cards(db, [p.author_id for p in rows])
    items = [
        PostOut(
            id=post.id,
            author=authors[post.author_id],
            body=post.body,
            image_url=media_url(post.image_path),
            comment_count=int(counts.get(post.id, 0)),
            created_at=post.created_at,
        )
        for post in rows
    ]
    return items, total


def create_post(
    db: Session, user_id: int, body: str, image_path: str | None = None
) -> PostOut:
    text = body.strip()
    if not text:
        raise InvalidInput("Post body cannot be empty.")
    if len(text) > 2000:
        raise InvalidInput("Post body must be 2000 characters or fewer.")

    post = Post(author_id=user_id, body=text, image_path=image_path)
    db.add(post)
    db.flush()

    author = _user_cards(db, [user_id])[user_id]
    return PostOut(
        id=post.id,
        author=author,
        body=post.body,
        image_url=media_url(post.image_path),
        comment_count=0,
        created_at=post.created_at,
    )


def delete_post(db: Session, user_id: int, post_id: int) -> None:
    post = _active_post(db, post_id)
    if post.author_id != user_id:
        raise Forbidden("Only the author can delete this post.")
    post.removed = True
    db.flush()


def list_post_comments(
    db: Session, post_id: int, page: int = 1, page_size: int = 20
) -> tuple[list[CommentOut], int]:
    _active_post(db, post_id)
    conditions = [Comment.post_id == post_id, Comment.removed.is_(False)]
    total = int(
        db.scalar(select(func.count()).select_from(Comment).where(*conditions)) or 0
    )
    rows = db.scalars(
        select(Comment)
        .where(*conditions)
        .order_by(Comment.created_at.asc(), Comment.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    authors = _user_cards(db, [c.author_id for c in rows])
    return [_comment_out(c, authors[c.author_id]) for c in rows], total


def add_post_comment(
    db: Session, user_id: int, post_id: int, body: str
) -> CommentOut:
    post = _active_post(db, post_id)
    text = body.strip()
    if not text:
        raise InvalidInput("Comment cannot be empty.")
    if len(text) > 500:
        raise InvalidInput("Comment must be 500 characters or fewer.")

    comment = Comment(author_id=user_id, post_id=post_id, body=text)
    db.add(comment)
    db.flush()

    if post.author_id != user_id:
        notify(db, user_id=post.author_id, type="comment", link=f"/posts/{post_id}")

    author = _user_cards(db, [user_id])[user_id]
    return _comment_out(comment, author)


def delete_comment(db: Session, user_id: int, comment_id: int) -> None:
    comment = db.get(Comment, comment_id)
    if comment is None or comment.removed:
        raise NotFound("Comment not found.")

    allowed = comment.author_id == user_id
    if not allowed and comment.listing_id is not None:
        owner_id = db.scalar(
            select(refs.listings.c.owner_id).where(
                refs.listings.c.id == comment.listing_id
            )
        )
        allowed = owner_id == user_id

    if not allowed:
        raise Forbidden("You cannot delete this comment.")

    comment.removed = True
    db.flush()
