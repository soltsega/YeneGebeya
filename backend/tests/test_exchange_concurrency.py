"""Concurrency tests for simultaneous exchange acceptance (E6).

Requirements:
    - FR-EX-05: Accepting a proposal reserves target + offered listings and
      closes competing pending proposals in a single database transaction.
    - NFR-RE-03: Multi-step operations run atomically; two concurrent accepts
      touching the same listing must not both succeed or deadlock.
    - BR-03 / BR-04: At most one accepted proposal per target listing; rows
      are locked with SELECT ... FOR UPDATE in ascending listing id order.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.core.database import _database_url
from app.core.tx import transaction
from app.modules.exchanges.errors import InvalidTransition
from app.modules.exchanges.schemas import ProposalCreate
from app.modules.exchanges.service import accept_proposal, create_proposal

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
SCHEMA_SQL = Path(__file__).resolve().parents[2] / "database" / "schema.sql"


@pytest.fixture
def pg_session_factory():
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to a PostgreSQL 15+ test database")
    engine = create_engine(_database_url(TEST_DATABASE_URL), pool_size=4)
    with engine.begin() as conn:
        if not inspect(conn).has_table("exchange_proposals"):
            sql = SCHEMA_SQL.read_text(encoding="utf-8").replace("%", "%%")
            conn.exec_driver_sql(sql)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield factory
    # Clean up rows created by concurrency tests (commits are real across threads).
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE notifications, exchange_offer_items, exchange_proposals, "
                "listings, users, areas, categories RESTART IDENTITY CASCADE"
            )
        )
    engine.dispose()


def _seed_user(db, area_id: int, email: str) -> int:
    return db.execute(
        text(
            "INSERT INTO users (full_name, display_name, email, password_hash, "
            "area_id) "
            "VALUES ('Test User', 'Test User', :email, 'x', :area) RETURNING id"
        ),
        {"email": email, "area": area_id},
    ).scalar_one()


def _seed_listing(db, owner_id: int, area_id: int, cat_id: int, title: str) -> int:
    return db.execute(
        text(
            "INSERT INTO listings (owner_id, title, description, category_id, "
            "condition, type, wanted_description, area_id) "
            "VALUES (:owner, :title, 'Exchange item description.', :cat, 'good', "
            "'exchange', 'Anything useful', :area) RETURNING id"
        ),
        {"owner": owner_id, "title": title, "cat": cat_id, "area": area_id},
    ).scalar_one()


def test_concurrent_accept_same_target_only_one_succeeds(pg_session_factory):
    with pg_session_factory() as db:
        area_id = db.execute(
            text("INSERT INTO areas (name) VALUES ('Conc Area') RETURNING id")
        ).scalar_one()
        cat_id = db.execute(
            text("INSERT INTO categories (name) VALUES ('Conc Cat') RETURNING id")
        ).scalar_one()
        u_a = _seed_user(db, area_id, "conc-a@example.com")
        u_b = _seed_user(db, area_id, "conc-b@example.com")
        u_c = _seed_user(db, area_id, "conc-c@example.com")
        target_a = _seed_listing(db, u_a, area_id, cat_id, "Target A")
        item_b = _seed_listing(db, u_b, area_id, cat_id, "Item B")
        item_c = _seed_listing(db, u_c, area_id, cat_id, "Item C")
        p1 = create_proposal(
            db,
            u_b,
            ProposalCreate(target_listing_id=target_a, offered_listing_ids=[item_b]),
        )
        p2 = create_proposal(
            db,
            u_c,
            ProposalCreate(target_listing_id=target_a, offered_listing_ids=[item_c]),
        )
        db.commit()

    barrier = Barrier(2)

    def worker(prop_id: int) -> str:
        with pg_session_factory() as session:
            barrier.wait(timeout=5)
            try:
                with transaction(session):
                    accept_proposal(session, u_a, prop_id)
                return "accepted"
            except InvalidTransition:
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, [p1.id, p2.id]))

    assert sorted(results) == ["accepted", "conflict"]


def test_concurrent_accept_overlapping_offered_items_no_deadlock(pg_session_factory):
    with pg_session_factory() as db:
        area_id = db.execute(
            text("INSERT INTO areas (name) VALUES ('Conc Area 2') RETURNING id")
        ).scalar_one()
        cat_id = db.execute(
            text("INSERT INTO categories (name) VALUES ('Conc Cat 2') RETURNING id")
        ).scalar_one()
        u_a = _seed_user(db, area_id, "conc2-a@example.com")
        u_b = _seed_user(db, area_id, "conc2-b@example.com")
        u_c = _seed_user(db, area_id, "conc2-c@example.com")
        target_1 = _seed_listing(db, u_a, area_id, cat_id, "Target 1")
        target_2 = _seed_listing(db, u_b, area_id, cat_id, "Target 2")
        shared_item = _seed_listing(db, u_c, area_id, cat_id, "Shared Item")
        p1 = create_proposal(
            db,
            u_c,
            ProposalCreate(
                target_listing_id=target_1, offered_listing_ids=[shared_item]
            ),
        )
        p2 = create_proposal(
            db,
            u_c,
            ProposalCreate(
                target_listing_id=target_2, offered_listing_ids=[shared_item]
            ),
        )
        db.commit()

    barrier = Barrier(2)

    def worker(args: tuple[int, int]) -> str:
        owner_id, prop_id = args
        with pg_session_factory() as session:
            barrier.wait(timeout=5)
            try:
                with transaction(session):
                    accept_proposal(session, owner_id, prop_id)
                return "accepted"
            except InvalidTransition:
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, [(u_a, p1.id), (u_b, p2.id)]))

    assert sorted(results) == ["accepted", "conflict"]
