"""Business rules for listings.

Public entry points for other modules:

* ``set_listing_status(db, listing_id, new_status, closed_reason=None)``: the
  only way to change a listing's status (implementation brief, section 7).
  Frozen signature.
* ``InvalidTransition`` and ``ListingNotFound``: the errors it raises.

The other functions serve this module's router. Services receive the session
and never commit (NFR-RE-03).
"""

from decimal import Decimal
from typing import Final

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.core import storage
from app.modules.messaging.service import notify

from . import refs
from .errors import (
    Forbidden,
    InvalidInput,
    InvalidTransition,
    ListingNotFound,
    ListingReserved,
    WrongListingType,
)
from .images import process_upload
from .integration import media_url
from .models import Listing, ListingImage
from .schemas import (
    ImageOut,
    ListingCard,
    ListingCreate,
    ListingDetail,
    ListingUpdate,
    MyInterest,
    OwnerCard,
    ViewerActions,
)

__all__ = ["InvalidTransition", "ListingNotFound", "set_listing_status"]

# (current status, new status) -> closed reasons allowed for that move
# (implementation brief, section 6).
_TRANSITIONS: Final[dict[tuple[str, str], frozenset[str | None]]] = {
    ("available", "reserved"): frozenset({None}),
    ("available", "unavailable"): frozenset({"sold", "withdrawn"}),
    ("reserved", "available"): frozenset({None}),
    ("reserved", "unavailable"): frozenset({"given_away", "exchanged"}),
}

# Matches the closed_reason_matches_type constraint. "withdrawn" fits any type.
_REASON_TYPE: Final[dict[str, str]] = {
    "sold": "sale",
    "given_away": "giveaway",
    "exchanged": "exchange",
}


def set_listing_status(
    db: Session,
    listing_id: int,
    new_status: str,
    closed_reason: str | None = None,
) -> Listing:
    """Move a listing to ``new_status`` under a row lock. Never commits.

    The lock is held until the caller's transaction ends. A caller changing
    several listings must call this in ascending ``listing_id`` order.

    This function does not check who is asking: callers check ownership first.
    Only the giveaway and exchange cancel flows may move a listing from
    reserved back to available (binding decision 5).

    Raises ``ListingNotFound`` if the listing does not exist, or was removed
    and is not reserved. Raises ``InvalidTransition`` if the move or the
    closed reason is not allowed.
    """
    # Save the caller's pending changes first, because populate_existing below
    # reloads the row and would otherwise discard them.
    db.flush()
    listing = db.scalar(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    # A removed listing can still be released if it was reserved.
    if listing is None or (listing.removed and listing.status != "reserved"):
        raise ListingNotFound()

    allowed_reasons = _TRANSITIONS.get((listing.status, new_status))
    if allowed_reasons is None or (listing.removed and new_status == "reserved"):
        raise InvalidTransition(
            f"A {listing.status} listing cannot be changed to {new_status}."
        )
    required_type = _REASON_TYPE.get(closed_reason)
    if closed_reason not in allowed_reasons or (
        required_type is not None and listing.type != required_type
    ):
        raise InvalidTransition("That closing reason is not allowed for this listing.")

    listing.status = new_status
    listing.closed_reason = closed_reason
    db.flush()
    return listing


def _lock_own_listing(db: Session, user_id: int, listing_id: int) -> Listing:
    """Lock a listing the user is about to change (FR-LM-08)."""
    listing = db.scalar(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if listing is None or listing.removed:
        raise ListingNotFound()
    if listing.owner_id != user_id:
        raise Forbidden()
    return listing


def _check_type_fields(
    type: str, price: Decimal | None, wanted_description: str | None
) -> None:
    """FR-LM-02 and FR-LM-03: which fields each listing type takes."""
    if type == "sale":
        if price is None:
            raise InvalidInput("price: a sale listing needs a price.")
        if price != price.quantize(Decimal("0.01")):
            raise InvalidInput("price: use at most 2 decimal places.")
    elif price is not None:
        raise InvalidInput("price: only sale listings have a price.")
    if type == "exchange":
        if not wanted_description:
            raise InvalidInput("wanted_description: say what you want in return.")
    elif wanted_description is not None:
        raise InvalidInput("wanted_description: only for exchange listings.")


def _check_reference(db: Session, source, field: str, item_id: int) -> None:
    active = db.scalar(select(source.c.is_active).where(source.c.id == item_id))
    if not active:
        raise InvalidInput(f"{field}: choose one from the list.")


def create_listing(db: Session, owner_id: int, data: ListingCreate) -> Listing:
    """FR-LM-01 to 03. The new listing is Available."""
    _check_type_fields(data.type, data.price, data.wanted_description)
    _check_reference(db, refs.categories, "category_id", data.category_id)
    _check_reference(db, refs.areas, "area_id", data.area_id)
    listing = Listing(owner_id=owner_id, **data.model_dump())
    db.add(listing)
    db.flush()
    db.refresh(listing)
    return listing


def update_listing(
    db: Session, user_id: int, listing_id: int, data: ListingUpdate
) -> Listing:
    """FR-LM-05: the owner edits an Available listing. The type never changes."""
    listing = _lock_own_listing(db, user_id, listing_id)
    if listing.status != "available":
        raise InvalidTransition("Only an available listing can be edited.")

    changes = data.model_dump(exclude_unset=True)
    for field in ("title", "description", "category_id", "condition", "area_id"):
        if field in changes and changes[field] is None:
            raise InvalidInput(f"{field}: this field is required.")
    _check_type_fields(
        listing.type,
        changes.get("price", listing.price),
        changes.get("wanted_description", listing.wanted_description),
    )
    # A listing may keep a category that was deactivated after it was posted.
    if changes.get("category_id", listing.category_id) != listing.category_id:
        _check_reference(db, refs.categories, "category_id", changes["category_id"])
    if changes.get("area_id", listing.area_id) != listing.area_id:
        _check_reference(db, refs.areas, "area_id", changes["area_id"])

    for field, value in changes.items():
        setattr(listing, field, value)
    db.flush()
    return listing


def close_listing(db: Session, user_id: int, listing_id: int, reason: str) -> Listing:
    """L4: the owner marks a sale sold, or withdraws an available listing."""
    listing = _lock_own_listing(db, user_id, listing_id)
    if listing.status == "reserved":
        raise ListingReserved()
    if listing.status != "available":
        raise InvalidTransition("This listing is already closed.")
    if reason == "sold" and listing.type != "sale":
        raise WrongListingType()
    return set_listing_status(db, listing_id, "unavailable", reason)


def _images(db: Session, listing_id: int) -> list[ImageOut]:
    images = refs.listing_images
    rows = db.execute(
        select(images)
        .where(images.c.listing_id == listing_id)
        .order_by(images.c.position)
    )
    return [
        ImageOut(
            id=row.id,
            url=media_url(row.file_path),
            thumb_url=media_url(row.thumb_path),
            position=row.position,
        )
        for row in rows
    ]


def _name(db: Session, source, item_id: int) -> str:
    return db.scalar(select(source.c.name).where(source.c.id == item_id))


def owner_detail(db: Session, listing: Listing) -> ListingDetail:
    """The listing as its owner sees it. Callers check ownership first."""
    users, areas = refs.users, refs.areas
    owner = db.execute(
        select(
            users.c.id,
            users.c.display_name,
            users.c.photo_path,
            areas.c.name.label("area"),
        )
        .select_from(users)
        .outerjoin(areas, areas.c.id == users.c.area_id)
        .where(users.c.id == listing.owner_id)
    ).one()
    is_giveaway = listing.type == "giveaway"
    interest_count = 0
    if is_giveaway:
        interests = refs.giveaway_interests
        interest_count = db.scalar(
            select(func.count())
            .select_from(interests)
            .where(interests.c.listing_id == listing.id)
        )
    images = _images(db, listing.id)
    return ListingDetail(
        id=listing.id,
        title=listing.title,
        type=listing.type,
        price=None if listing.price is None else f"{listing.price:.2f}",
        status=listing.status,
        area=_name(db, areas, listing.area_id),
        category=_name(db, refs.categories, listing.category_id),
        thumb_url=images[0].thumb_url if images else None,
        created_at=listing.created_at,
        description=listing.description,
        condition=listing.condition,
        wanted_description=listing.wanted_description,
        closed_reason=listing.closed_reason,
        images=images,
        owner=OwnerCard(
            id=owner.id,
            display_name=owner.display_name,
            photo_url=media_url(owner.photo_path),
            area=owner.area,
        ),
        interest_count=interest_count,
        viewer_actions=ViewerActions(
            can_edit=listing.status == "available",
            can_express_interest=False,
            can_withdraw_interest=False,
            can_propose_exchange=False,
            can_message=False,
            can_comment=True,
            can_report=False,
        ),
        my_interest=MyInterest(exists=False, selected=False) if is_giveaway else None,
    )


def list_my_listings(
    db: Session, owner_id: int, status: str | None, page: int, page_size: int
) -> tuple[list[ListingCard], int]:
    """The owner's listings that are not removed, newest first."""
    filters = [Listing.owner_id == owner_id, Listing.removed.is_(False)]
    if status:
        filters.append(Listing.status == status)
    total = db.scalar(select(func.count()).select_from(Listing).where(*filters))

    images = refs.listing_images
    thumb = (
        select(images.c.thumb_path)
        .where(images.c.listing_id == Listing.id)
        .order_by(images.c.position)
        .limit(1)
        .scalar_subquery()
    )
    rows = db.execute(
        select(
            Listing,
            refs.areas.c.name.label("area"),
            refs.categories.c.name.label("category"),
            thumb.label("thumb"),
        )
        .join(refs.areas, refs.areas.c.id == Listing.area_id)
        .join(refs.categories, refs.categories.c.id == Listing.category_id)
        .where(*filters)
        .order_by(Listing.created_at.desc(), Listing.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    cards = [
        ListingCard(
            id=item.id,
            title=item.title,
            type=item.type,
            price=None if item.price is None else f"{item.price:.2f}",
            status=item.status,
            area=area,
            category=category,
            thumb_url=media_url(thumb_path),
            created_at=item.created_at,
        )
        for item, area, category, thumb_path in rows
    ]
    return cards, total


def delete_listing(db: Session, user_id: int, listing_id: int) -> None:
    """Soft-delete a listing, closing pending proposals/interests and notifying
    users.
    """
    listing = _lock_own_listing(db, user_id, listing_id)
    if listing.status == "reserved":
        raise ListingReserved()

    listing.removed = True

    # Close pending exchange proposals involving this listing and notify
    # proposers/owners.
    proposals = db.execute(
        text(
            """
            SELECT DISTINCT ep.id, ep.proposer_id, tl.owner_id AS target_owner_id
            FROM exchange_proposals ep
            JOIN listings tl ON tl.id = ep.target_listing_id
            LEFT JOIN exchange_offer_items eoi ON eoi.proposal_id = ep.id
            WHERE ep.status = 'pending'
              AND (ep.target_listing_id = :lid OR eoi.listing_id = :lid)
            """
        ),
        {"lid": listing_id},
    ).all()

    if proposals:
        proposal_ids = [row.id for row in proposals]
        db.execute(
            text(
                "UPDATE exchange_proposals SET status = 'closed' WHERE id = ANY(:ids)"
            ),
            {"ids": proposal_ids},
        )
        for row in proposals:
            for recipient in {row.proposer_id, row.target_owner_id}:
                if recipient != user_id:
                    notify(
                        db,
                        user_id=int(recipient),
                        type="exchange_closed",
                        link=f"/exchanges/{row.id}",
                    )

    # Close giveaway interests and notify interested users.
    interested_users = db.scalars(
        select(refs.giveaway_interests.c.user_id).where(
            refs.giveaway_interests.c.listing_id == listing_id
        )
    ).all()
    if interested_users:
        db.execute(
            delete(refs.giveaway_interests).where(
                refs.giveaway_interests.c.listing_id == listing_id
            )
        )
        for uid in interested_users:
            if uid != user_id:
                notify(
                    db,
                    user_id=int(uid),
                    type="content_removed",
                    link=f"/listings/{listing_id}",
                )

    db.flush()


def upload_listing_image(
    db: Session, user_id: int, listing_id: int, upload
) -> ImageOut:
    """Attach up to 5 validated, resized images to an owner's listing (L2)."""
    listing = _lock_own_listing(db, user_id, listing_id)
    existing_count = int(
        db.scalar(
            select(func.count())
            .select_from(ListingImage)
            .where(ListingImage.listing_id == listing.id)
        )
        or 0
    )
    if existing_count >= 5:
        raise InvalidInput("A listing can have at most 5 images.")

    file_path, thumb_path = process_upload(upload)
    image = ListingImage(
        listing_id=listing.id,
        file_path=file_path,
        thumb_path=thumb_path,
        position=existing_count + 1,
    )
    db.add(image)
    db.flush()
    return ImageOut(
        id=image.id,
        url=media_url(image.file_path) or "",
        thumb_url=media_url(image.thumb_path) or "",
        position=image.position,
    )


def delete_listing_image(
    db: Session, user_id: int, listing_id: int, image_id: int
) -> None:
    """Delete one listing image and re-number positions 1..N."""
    _lock_own_listing(db, user_id, listing_id)
    image = db.get(ListingImage, image_id)
    if image is None or image.listing_id != listing_id:
        raise ListingNotFound("Listing image not found.")

    old_file, old_thumb = image.file_path, image.thumb_path
    db.delete(image)
    db.flush()

    remaining = db.scalars(
        select(ListingImage)
        .where(ListingImage.listing_id == listing_id)
        .order_by(ListingImage.position.asc(), ListingImage.id.asc())
    ).all()
    for idx, item in enumerate(remaining, start=1):
        item.position = idx
    db.flush()

    storage.delete_path(old_file)
    storage.delete_path(old_thumb)