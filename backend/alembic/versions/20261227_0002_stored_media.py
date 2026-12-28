"""Add stored_media table so uploaded/seeded images persist in PostgreSQL.

Revision ID: 20261227_0002
Revises: 20261226_0002
"""

from alembic import op

revision = "20261227_0002"
down_revision = "20261226_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(
        """
        CREATE TABLE IF NOT EXISTS stored_media (
            path         text PRIMARY KEY,
            content_type text NOT NULL,
            data         bytea NOT NULL,
            created_at   timestamptz NOT NULL DEFAULT now()
        );
        """
    )


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP TABLE IF EXISTS stored_media;")
