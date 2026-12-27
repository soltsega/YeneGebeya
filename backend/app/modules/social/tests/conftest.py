"""Reuse the listings fixtures (PostgreSQL, rolled back after each test)."""

from app.modules.listings.tests.conftest import db, engine  # noqa: F401
