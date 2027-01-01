"""Read-only references to tables owned by other modules."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)

metadata = MetaData()

areas = Table(
    "areas",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", Text, nullable=False),
)

users = Table(
    "users",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("display_name", String(50), nullable=False),
    Column("photo_path", Text),
    Column("area_id", Integer),
    Column("status", Text, nullable=False),
)

listings = Table(
    "listings",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("owner_id", BigInteger, nullable=False),
    Column("removed", Boolean, nullable=False),
)
