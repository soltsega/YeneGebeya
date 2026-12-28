"""Read-only discovery rules for marketplace browsing and listing details (M1, M2)."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import refs
from .errors import ListingNotFound, UserNotFound
from .integration import media_url
from .schemas import (
    ImageOut,
    ListingCard,
    ListingDetail,
    MyInterest,
    OwnerCard,
    ViewerActions,
)

MAX_PAGE_SIZE = 100


def _first_thumb_subquery():
    return (
        select(refs.listing_images.c.thumb_path)
        .where(
            refs.listing_images.c.listing_id == refs.listings.c.id,
            refs.listing_images.c.position == 1,
        )
        .limit(1)
        .scalar_subquery()
    )


def _card_from_row(row) -> ListingCard:
    return ListingCard(
        id=row.id,
        title=row.title,
        type=row.type,
        price=str(row.price) if row.price is not None else None,
        status=row.status,
        area=row.area_name,
        category=row.category_name,
        thumb_url=media_url(row.thumb_path),
        created_at=row.created_at,
    )


def browse_listings(
    db: Session,
    *,
    q: str | None = None,
    listing_type: str | None = None,
    category_id: int | None = None,
    condition: str | None = None,
    area_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ListingCard], int, int]:
    """Return available listings (not removed, owner active), newest first.

    Returns ``(items, total, effective_page)``. An out-of-range page resets to
    page 1 per SRS 3.2.3.5 and ``docs/openapi.json``.
    """
    listing = refs.listings
    owner = refs.users

    conditions = [
        listing.c.status == "available",
        listing.c.removed.is_(False),
        owner.c.status == "active",
    ]

    if q and q.strip():
        needle = f"%{q.strip()}%"
        conditions.append(
            or_(
                listing.c.title.ilike(needle),
                listing.c.description.ilike(needle),
            )
        )
    if listing_type is not None:
        conditions.append(listing.c.type == listing_type)
    if category_id is not None:
        conditions.append(listing.c.category_id == category_id)
    if condition is not None:
        conditions.append(listing.c.condition == condition)
    if area_id is not None:
        conditions.append(listing.c.area_id == area_id)

    base_from = (
        listing.join(owner, listing.c.owner_id == owner.c.id)
        .join(refs.areas, listing.c.area_id == refs.areas.c.id)
        .join(refs.categories, listing.c.category_id == refs.categories.c.id)
    )

    total = int(
        db.scalar(select(func.count()).select_from(base_from).where(*conditions)) or 0
    )

    max_page = max(1, (total + page_size - 1) // page_size)
    effective_page = 1 if page > max_page else page
    offset = (effective_page - 1) * page_size

    rows = db.execute(
        select(
            listing.c.id,
            listing.c.title,
            listing.c.type,
            listing.c.price,
            listing.c.status,
            listing.c.created_at,
            refs.areas.c.name.label("area_name"),
            refs.categories.c.name.label("category_name"),
            _first_thumb_subquery().label("thumb_path"),
        )
        .select_from(base_from)
        .where(*conditions)
        .order_by(listing.c.created_at.desc(), listing.c.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return [_card_from_row(row) for row in rows], total, effective_page


def list_user_listings(
    db: Session,
    user_id: int,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ListingCard], int, int]:
    """Return a public user's available listings, newest first."""
    user_status = db.scalar(
        select(refs.users.c.status).where(refs.users.c.id == user_id)
    )
    if user_status is None or user_status != "active":
        raise UserNotFound()

    listing = refs.listings
    conditions = [
        listing.c.owner_id == user_id,
        listing.c.status == "available",
        listing.c.removed.is_(False),
    ]
    base_from = listing.join(refs.areas, listing.c.area_id == refs.areas.c.id).join(
        refs.categories, listing.c.category_id == refs.categories.c.id
    )

    total = int(
        db.scalar(select(func.count()).select_from(base_from).where(*conditions)) or 0
    )
    max_page = max(1, (total + page_size - 1) // page_size)
    effective_page = 1 if page > max_page else page
    offset = (effective_page - 1) * page_size

    rows = db.execute(
        select(
            listing.c.id,
            listing.c.title,
            listing.c.type,
            listing.c.price,
            listing.c.status,
            listing.c.created_at,
            refs.areas.c.name.label("area_name"),
            refs.categories.c.name.label("category_name"),
            _first_thumb_subquery().label("thumb_path"),
        )
        .select_from(base_from)
        .where(*conditions)
        .order_by(listing.c.created_at.desc(), listing.c.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return [_card_from_row(row) for row in rows], total, effective_page


def get_listing_detail(
    db: Session,
    listing_id: int,
    *,
    viewer_id: int | None = None,
) -> ListingDetail:
    """Return full listing details, owner card, images, and viewer actions.

    Removed or non-available listings (or listings of suspended owners) return
    404 to everyone except the owner.
    """
    listing = refs.listings
    owner_table = refs.users
    owner_area = refs.areas.alias("owner_area")

    row = db.execute(
        select(
            listing.c.id,
            listing.c.owner_id,
            listing.c.title,
            listing.c.description,
            listing.c.type,
            listing.c.price,
            listing.c.wanted_description,
            listing.c.condition,
            listing.c.status,
            listing.c.closed_reason,
            listing.c.removed,
            listing.c.created_at,
            refs.areas.c.name.label("area_name"),
            refs.categories.c.name.label("category_name"),
            owner_table.c.display_name.label("owner_display_name"),
            owner_table.c.photo_path.label("owner_photo_path"),
            owner_table.c.status.label("owner_status"),
            owner_area.c.name.label("owner_area_name"),
        )
        .select_from(
            listing.join(owner_table, listing.c.owner_id == owner_table.c.id)
            .join(refs.areas, listing.c.area_id == refs.areas.c.id)
            .join(refs.categories, listing.c.category_id == refs.categories.c.id)
            .outerjoin(owner_area, owner_table.c.area_id == owner_area.c.id)
        )
        .where(listing.c.id == listing_id)
    ).one_or_none()

    if row is None:
        raise ListingNotFound()

    is_owner = viewer_id is not None and viewer_id == row.owner_id
    if not is_owner and (
        row.removed or row.status != "available" or row.owner_status != "active"
    ):
        raise ListingNotFound()

    image_rows = db.execute(
        select(
            refs.listing_images.c.id,
            refs.listing_images.c.file_path,
            refs.listing_images.c.thumb_path,
            refs.listing_images.c.position,
        )
        .where(refs.listing_images.c.listing_id == listing_id)
        .order_by(refs.listing_images.c.position.asc())
    ).all()

    images = [
        ImageOut(
            id=img.id,
            url=media_url(img.file_path) or "",
            thumb_url=media_url(img.thumb_path) or "",
            position=img.position,
        )
        for img in image_rows
    ]
    thumb_url = images[0].thumb_url if images else None

    interest_count = 0
    my_interest: MyInterest | None = None
    if row.type == "giveaway":
        interest_count = int(
            db.scalar(
                select(func.count())
                .select_from(refs.giveaway_interests)
                .where(refs.giveaway_interests.c.listing_id == listing_id)
            )
            or 0
        )
        if viewer_id is not None:
            interest_row = db.execute(
                select(refs.giveaway_interests.c.selected).where(
                    refs.giveaway_interests.c.listing_id == listing_id,
                    refs.giveaway_interests.c.user_id == viewer_id,
                )
            ).one_or_none()
            my_interest = MyInterest(
                exists=interest_row is not None,
                selected=bool(interest_row.selected) if interest_row else False,
            )

    is_logged_in = viewer_id is not None
    is_available = row.status == "available" and not row.removed
    has_interest = bool(my_interest and my_interest.exists)

    viewer_actions = ViewerActions(
        can_edit=is_owner and is_available,
        can_express_interest=(
            is_logged_in
            and not is_owner
            and is_available
            and row.type == "giveaway"
            and not has_interest
        ),
        can_withdraw_interest=(
            is_logged_in
            and not is_owner
            and is_available
            and row.type == "giveaway"
            and has_interest
        ),
        can_propose_exchange=(
            is_logged_in and not is_owner and is_available and row.type == "exchange"
        ),
        can_message=(
            is_logged_in
            and not is_owner
            and not row.removed
            and row.owner_status == "active"
        ),
        can_comment=is_logged_in and not row.removed,
        can_report=is_logged_in and not is_owner and not row.removed,
    )

    owner = OwnerCard(
        id=row.owner_id,
        display_name=row.owner_display_name,
        photo_url=media_url(row.owner_photo_path),
        area=row.owner_area_name,
    )

    return ListingDetail(
        id=row.id,
        title=row.title,
        type=row.type,
        price=str(row.price) if row.price is not None else None,
        status=row.status,
        area=row.area_name,
        category=row.category_name,
        thumb_url=thumb_url,
        created_at=row.created_at,
        description=row.description,
        condition=row.condition,
        wanted_description=row.wanted_description,
        closed_reason=row.closed_reason,
        images=images,
        owner=owner,
        interest_count=interest_count,
        viewer_actions=viewer_actions,
        my_interest=my_interest,
    )
