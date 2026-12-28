"""Fixtures for social (community) tests."""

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
from app.modules.social.errors import NotAuthenticated  # noqa: E402
from app.modules.social.integration import current_user  # noqa: E402

SCHEMA_SQL = Path(__file__).resolve().parents[5] / "database" / "schema.sql"
TEST_USER_HEADER = "X-Test-User-Id"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to a PostgreSQL 15+ test database")
    engine = create_engine(_database_url(TEST_DATABASE_URL))
    with engine.begin() as conn:
        if not inspect(conn).has_table("posts"):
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

    def override_user(
        x_test_user_id: str | None = Header(default=None),
    ) -> SimpleNamespace:
        if not x_test_user_id:
            raise NotAuthenticated()
        return SimpleNamespace(id=int(x_test_user_id))

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[current_user] = override_user
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def as_user() -> Callable[[int], dict[str, str]]:
    return lambda user_id: {TEST_USER_HEADER: str(user_id)}


@pytest.fixture
def refs_data(db: Session) -> SimpleNamespace:
    area_id = db.execute(
        text("INSERT INTO areas (name) VALUES ('6 Kilo') RETURNING id")
    ).scalar_one()
    cat_id = db.execute(
        text("INSERT INTO categories (name) VALUES ('Books') RETURNING id")
    ).scalar_one()
    return SimpleNamespace(area_id=area_id, cat_id=cat_id)


@pytest.fixture
def make_user(db: Session, refs_data: SimpleNamespace) -> Callable[..., int]:
    counter = iter(range(1, 10_000))

    def factory(display_name: str | None = None) -> int:
        n = next(counter)
        name = display_name or f"User {n}"
        return db.execute(
            text(
                """
                INSERT INTO users (full_name, display_name, email, password_hash,
                                   area_id, status)
                VALUES (:name, :name, :email, 'secret', :area, 'active')
                RETURNING id
                """
            ),
            {
                "name": name,
                "email": f"social-test-{n}@example.com",
                "area": refs_data.area_id,
            },
        ).scalar_one()

    return factory


@pytest.fixture
def make_listing(db: Session, refs_data: SimpleNamespace) -> Callable[..., int]:
    def factory(
        owner_id: int, title: str = "Calculus book", removed: bool = False
    ) -> int:
        return db.execute(
            text(
                """
                INSERT INTO listings (owner_id, title, description, category_id,
                                      condition, type, price, area_id, removed)
                VALUES (:owner, :title, 'A solid textbook for review.', :cat,
                        'good', 'sale', 250, :area, :removed)
                RETURNING id
                """
            ),
            {
                "owner": owner_id,
                "title": title,
                "cat": refs_data.cat_id,
                "area": refs_data.area_id,
                "removed": removed,
            },
        ).scalar_one()

    return factory
