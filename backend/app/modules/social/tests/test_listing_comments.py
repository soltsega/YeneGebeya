from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import get_db
from app.main import app
from app.modules.listings.tests.conftest import insert_listing
from app.modules.social.integration import current_user


def make_user(db) -> int:
    return db.execute(
        text(
            "INSERT INTO users (full_name, display_name, email, password_hash) "
            "VALUES ('Test User', 'Tester', :email, 'x') RETURNING id"
        ),
        {"email": f"social-{uuid4().hex}@example.com"},
    ).scalar_one()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def login(user_id: int) -> None:
    app.dependency_overrides[current_user] = lambda: SimpleNamespace(id=user_id)


def post_comment(client, listing_id: int, body: str = "Is it still available?"):
    return client.post(f"/api/v1/listings/{listing_id}/comments", json={"body": body})


def test_add_list_and_notify_owner(client, db):
    listing = insert_listing(db)
    login(make_user(db))
    assert post_comment(client, listing["listing_id"]).status_code == 201
    page = client.get(f"/api/v1/listings/{listing['listing_id']}/comments").json()
    assert page["total"] == 1
    assert page["items"][0]["body"] == "Is it still available?"
    count = db.execute(
        text("SELECT count(*) FROM notifications WHERE recipient_id = :id"),
        {"id": listing["owner_id"]},
    ).scalar_one()
    assert count == 1


def test_guest_cannot_comment(client, db):
    listing = insert_listing(db)
    assert post_comment(client, listing["listing_id"]).status_code == 401


@pytest.mark.parametrize("body", ["", "   ", "x" * 501])
def test_bad_body_is_rejected(client, db, body):
    listing = insert_listing(db)
    login(make_user(db))
    assert post_comment(client, listing["listing_id"], body).status_code == 422


def test_removed_listing_is_not_found(client, db):
    listing = insert_listing(db, removed=True)
    login(make_user(db))
    assert post_comment(client, listing["listing_id"]).status_code == 404


@pytest.mark.parametrize(
    "who, expected", [("author", 204), ("owner", 204), ("stranger", 403)]
)
def test_delete_permissions(client, db, who, expected):
    listing = insert_listing(db)
    ids = {"author": make_user(db), "stranger": make_user(db)}
    ids["owner"] = listing["owner_id"]
    login(ids["author"])
    comment_id = post_comment(client, listing["listing_id"]).json()["id"]
    login(ids[who])
    assert client.delete(f"/api/v1/comments/{comment_id}").status_code == expected
    total = client.get(f"/api/v1/listings/{listing['listing_id']}/comments").json()[
        "total"
    ]
    assert total == (0 if expected == 204 else 1)
