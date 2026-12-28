
"""Database operations for users."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import User


def get_user_by_email(db: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    return db.scalar(statement)


def get_user_by_email_for_update(db: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email).with_for_update()
    return db.scalar(statement)


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def create_user(
    db: Session,
    *,
    full_name: str,
    display_name: str,
    email: str,
    password_hash: str,
) -> User:
    user = User(
        full_name=full_name,
        display_name=display_name,
        email=email,
        password_hash=password_hash,
    )
    db.add(user)
    db.flush()
    return user

