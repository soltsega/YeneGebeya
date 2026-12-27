"""Read-only references to tables owned by other modules."""

from sqlalchemy import column, table

users = table(
    "users",
    column("id"),
    column("display_name"),
    column("photo_path"),
    column("area_id"),
)
areas = table("areas", column("id"), column("name"))
listings = table("listings", column("id"), column("owner_id"), column("removed"))
