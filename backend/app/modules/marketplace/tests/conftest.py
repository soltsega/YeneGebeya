"""Fixtures for marketplace tests."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
os.environ.setdefault(
    "DATABASE_URL", TEST_DATABASE_URL or "postgresql+psycopg://test@localhost/test"
)

from fastapi import Header  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, inspect, text  # noqa: E402
from sqlalchemy.engine import Connection, Engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import _database_url, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.marketplace.integration import optional_current_user  # noqa: E402

SCHEMA_SQL = Path(__file__).resolve().parents[5] / "database" / "schema.sql"
TEST_USER_HEADER = "X-Test-User-Id"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to a PostgreSQL 15+ test database")
    engine = create_engine(_database_url(TEST_DATABASE_URL))
    with engine.begin() as conn:
        if not inspect(conn).has_table("listings"):
            sql = SCHEMA_SQL.read_text(encoding="utf-8").replace("%", "%%")
            conn.exec_driver_sql(sql)
    yield engine
    engine.dispose()


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()


@pytest.fixture
def db(connection: Connection) -> Iterator[Session]:
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    yield session
    session.close()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_db() -> Iterator[Session]:
        db.commit()
        yield db

    def override_viewer(
        x_test_user_id: str | None = Header(default=None),
    ) -> SimpleNamespace | None:
        return SimpleNamespace(id=int(x_test_user_id)) if x_test_user_id else None

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[optional_current_user] = override_viewer
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def as_user() -> Callable[[int], dict[str, str]]:
    return lambda user_id: {TEST_USER_HEADER: str(user_id)}


@pytest.fixture
def refs_data(db: Session) -> SimpleNamespace:
    area_a = db.execute(
        text("INSERT INTO areas (name) VALUES ('6 Kilo') RETURNING id")
    ).scalar_one()
    area_b = db.execute(
        text("INSERT INTO areas (name) VALUES ('Bole') RETURNING id")
    ).scalar_one()
    cat_books = db.execute(
        text("INSERT INTO categories (name) VALUES ('Books') RETURNING id")
    ).scalar_one()
    cat_tech = db.execute(
        text("INSERT INTO categories (name) VALUES ('Electronics') RETURNING id")
    ).scalar_one()
    return SimpleNamespace(
        area_a=area_a,
        area_b=area_b,
        cat_books=cat_books,
        cat_tech=cat_tech,
    )


@pytest.fixture
def make_user(db: Session, refs_data: SimpleNamespace) -> Callable[..., int]:
    counter = iter(range(1, 10_000))

    def factory(
        display_name: str | None = None,
        status: str = "active",
        area_id: int | None = None,
    ) -> int:
        n = next(counter)
        name = display_name or f"User {n}"
        return db.execute(
            text(
                """
                INSERT INTO users (full_name, display_name, email, password_hash,
                                   area_id, status, suspension_reason)
                VALUES (:name, :name, :email, 'secret', :area, :status, :reason)
                RETURNING id
                """
            ),
            {
                "name": name,
                "email": f"mp-test-{n}@example.com",
                "area": area_id or refs_data.area_a,
                "status": status,
                "reason": "test" if status == "suspended" else None,
            },
        ).scalar_one()

    return factory


@pytest.fixture
def make_listing(db: Session, refs_data: SimpleNamespace) -> Callable[..., int]:
    def factory(
        owner_id: int,
        *,
        title: str = "Calculus book",
        description: str = "Great textbook for first-year students.",
        listing_type: str = "sale",
        price: float | None = 300,
        wanted: str | None = None,
        condition: str = "good",
        category_id: int | None = None,
        area_id: int | None = None,
        status: str = "available",
        closed_reason: str | None = None,
        removed: bool = False,
        thumb: str | None = None,
    ) -> int:
        if listing_type != "sale":
            price = None
        if listing_type == "exchange" and wanted is None:
            wanted = "Scientific calculator"
        if status == "unavailable" and closed_reason is None:
            closed_reason = "withdrawn"
        listing_id = db.execute(
            text(
                """
                INSERT INTO listings (owner_id, title, description, category_id,
                                      condition, type, price, wanted_description,
                                      area_id, status, closed_reason, removed)
                VALUES (:owner, :title, :desc, :cat, :cond, :type, :price,
                        :wanted, :area, :status, :reason, :removed)
                RETURNING id
                """
            ),
            {
                "owner": owner_id,
                "title": title,
                "desc": description,
                "cat": category_id or refs_data.cat_books,
                "cond": condition,
                "type": listing_type,
                "price": price,
                "wanted": wanted,
                "area": area_id or refs_data.area_a,
                "status": status,
                "reason": closed_reason,
                "removed": removed,
            },
        ).scalar_one()
        if thumb:
            db.execute(
                text(
                    """
                    INSERT INTO listing_images (
                        listing_id, file_path, thumb_path, position
                    )
                    VALUES (:id, 'full.jpg', :thumb, 1)
                    """
                ),
                {"id": listing_id, "thumb": thumb},
            )
        return listing_id

    return factory
