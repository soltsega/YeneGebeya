"""Add failed_login_window_start column to users table.

Revision ID: 20261226_0002
Revises: 20261220_0001
"""

import sqlalchemy as sa

from alembic import op

revision = "20261226_0002"
down_revision = "20261220_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "failed_login_window_start",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "failed_login_window_start")
