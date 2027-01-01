"""Business rules for product exchanges (E1-E4).

Services receive the database session and never call ``commit()``.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.listings.errors import InvalidTransition as ListingInvalidTransition
from app.modules.listings.errors import ListingNotFound
from app.modules.listings.service import set_listing_status
from app.modules.messaging.service import notify

from . import refs
from .errors import Forbidden, InvalidInput, InvalidTransition, NotFound
from .integration import media_url
from .models import ExchangeOfferItem, ExchangeProposal
from .schemas import ListingCard, OwnerCard, ProposalCreate, ProposalOut


def _user_cards(db: Session, user_ids: Iterable[int]) -> dict[int, OwnerCard]:
    ids = set(user_ids)
    if not ids:
        return {}
    rows = db.execute(
        select(
            refs.users.c.id,
            refs.users.c.display_name,
            refs.users.c.photo_path,
            refs.areas.c.name.label("area"),
        )
        .select_from(
            refs.users.outerjoin(refs.areas, refs.users.c.area_id == refs.areas.c.id)
        )
        .where(refs.users.c.id.in_(ids))
    ).all()
    return {
        row.id: OwnerCard(
            id=row.id,
            display_name=row.display_name,
            photo_url=media_url(row.photo_path),
            area=row.area,
        )
        for row in rows
    }


def _listing_cards(db: Session, listing_ids: Iterable[int]) -> dict[int, ListingCard]:
    ids = set(listing_ids)
    if not ids:
        return {}
    thumb = (
        select(refs.listing_images.c.thumb_path)
        .where(
            refs.listing_images.c.listing_id == refs.listings.c.id,
            refs.listing_images.c.position == 1,
        )
        .limit(1)
        .scalar_subquery()
    )
    rows = db.execute(
        select(
            refs.listings.c.id,
            refs.listings.c.title,
            refs.listings.c.type,
            refs.listings.c.price,
            refs.listings.c.status,
            refs.listings.c.created_at,
            refs.areas.c.name.label("area"),
            refs.categories.c.name.label("category"),
            thumb.label("thumb_path"),
        )
        .select_from(
            refs.listings.join(
                refs.areas, refs.listings.c.area_id == refs.areas.c.id
            ).join(refs.categories, refs.listings.c.category_id == refs.categories.c.id)
        )
        .where(refs.listings.c.id.in_(ids))
    ).all()
    return {
        row.id: ListingCard(
            id=row.id,
            title=row.title,
            type=row.type,
            price=str(row.price) if row.price is not None else None,
            status=row.status,
            area=row.area,
            category=row.category,
            thumb_url=media_url(row.thumb_path),
            created_at=row.created_at,
        )
        for row in rows
    }


def _hydrate_proposals(
    db: Session, proposals: list[ExchangeProposal], viewer_id: int
) -> list[ProposalOut]:
    if not proposals:
        return []
    proposal_ids = [p.id for p in proposals]
    offer_rows = db.execute(
        select(ExchangeOfferItem.proposal_id, ExchangeOfferItem.listing_id).where(
            ExchangeOfferItem.proposal_id.in_(proposal_ids)
        )
    ).all()
    offered_by_prop: dict[int, list[int]] = {pid: [] for pid in proposal_ids}
    all_listing_ids: set[int] = {p.target_listing_id for p in proposals}
    for row in offer_rows:
        offered_by_prop[row.proposal_id].append(row.listing_id)
        all_listing_ids.add(row.listing_id)

    cards = _listing_cards(db, all_listing_ids)
    target_owners = dict(
        db.execute(
            select(refs.listings.c.id, refs.listings.c.owner_id).where(
                refs.listings.c.id.in_({p.target_listing_id for p in proposals})
            )
        ).all()
    )
    user_ids = {p.proposer_id for p in proposals} | set(target_owners.values())
    users = _user_cards(db, user_ids)

    out: list[ProposalOut] = []
    for prop in proposals:
        owner_id = int(target_owners[prop.target_listing_id])
        my_role = "proposer" if prop.proposer_id == viewer_id else "owner"
        out.append(
            ProposalOut(
                id=prop.id,
                status=prop.status,
                message=prop.message,
                target_listing=cards[prop.target_listing_id],
                offered_listings=[
                    cards[lid] for lid in offered_by_prop[prop.id] if lid in cards
                ],
                proposer=users[prop.proposer_id],
                owner=users[owner_id],
                my_role=my_role,
                proposer_confirmed=prop.proposer_confirmed,
                owner_confirmed=prop.owner_confirmed,
                created_at=prop.created_at,
                updated_at=prop.updated_at,
            )
        )
    return out


def _get_proposal_and_owner(
    db: Session, proposal_id: int, *, lock: bool = False
) -> tuple[ExchangeProposal, int]:
    stmt = select(ExchangeProposal).where(ExchangeProposal.id == proposal_id)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    proposal = db.scalar(stmt)
    if proposal is None:
        raise NotFound()
    owner_id = db.scalar(
        select(refs.listings.c.owner_id).where(
            refs.listings.c.id == proposal.target_listing_id
        )
    )
    if owner_id is None:
        raise NotFound()
    return proposal, int(owner_id)


def create_proposal(
    db: Session, proposer_id: int, payload: ProposalCreate
) -> ProposalOut:
    offered_ids = list(dict.fromkeys(payload.offered_listing_ids))
    if not (1 <= len(offered_ids) <= 5):
        raise InvalidInput("Offer between 1 and 5 listings.")
    if payload.target_listing_id in offered_ids:
        raise InvalidInput("You cannot offer the target listing itself.")

    target = db.execute(
        select(
            refs.listings.c.id,
            refs.listings.c.owner_id,
            refs.listings.c.type,
            refs.listings.c.status,
            refs.listings.c.removed,
            refs.users.c.status.label("owner_status"),
        )
        .select_from(
            refs.listings.join(refs.users, refs.listings.c.owner_id == refs.users.c.id)
        )
        .where(refs.listings.c.id == payload.target_listing_id)
    ).one_or_none()
    if target is None or target.removed or target.owner_status != "active":
        raise NotFound("Target listing not found.")
    if target.type != "exchange":
        raise InvalidInput("Target listing is not an exchange listing.")
    if target.status != "available":
        raise InvalidTransition("Target listing is not available.")
    if int(target.owner_id) == proposer_id:
        raise InvalidInput("You cannot propose an exchange on your own listing.")

    offered_rows = db.execute(
        select(
            refs.listings.c.id,
            refs.listings.c.owner_id,
            refs.listings.c.type,
            refs.listings.c.status,
            refs.listings.c.removed,
        ).where(refs.listings.c.id.in_(offered_ids))
    ).all()
    if len(offered_rows) != len(offered_ids):
        raise InvalidInput("One or more offered listings do not exist.")
    for item in offered_rows:
        if (
            item.removed
            or int(item.owner_id) != proposer_id
            or item.status != "available"
            or item.type != "exchange"
        ):
            raise InvalidInput(
                "All offered listings must be your own available exchange items."
            )

    proposal = ExchangeProposal(
        target_listing_id=payload.target_listing_id,
        proposer_id=proposer_id,
        message=payload.message.strip() if payload.message else None,
    )
    try:
        with db.begin_nested():
            db.add(proposal)
            db.flush()
            for lid in offered_ids:
                db.add(ExchangeOfferItem(proposal_id=proposal.id, listing_id=lid))
            db.flush()
    except IntegrityError:
        raise InvalidTransition(
            "You already have a pending proposal for this listing."
        ) from None

    notify(
        db,
        user_id=int(target.owner_id),
        type="exchange_proposed",
        link=f"/exchanges/{proposal.id}",
    )
    db.flush()
    return _hydrate_proposals(db, [proposal], proposer_id)[0]


def list_proposals(
    db: Session,
    user_id: int,
    *,
    box: str,
    listing_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ProposalOut], int]:
    if box == "sent":
        conditions = [ExchangeProposal.proposer_id == user_id]
        base = select(ExchangeProposal)
    else:
        conditions = [refs.listings.c.owner_id == user_id]
        base = select(ExchangeProposal).join(
            refs.listings,
            ExchangeProposal.target_listing_id == refs.listings.c.id,
        )

    if listing_id is not None:
        conditions.append(
            or_(
                ExchangeProposal.target_listing_id == listing_id,
                ExchangeProposal.id.in_(
                    select(ExchangeOfferItem.proposal_id).where(
                        ExchangeOfferItem.listing_id == listing_id
                    )
                ),
            )
        )

    count_stmt = select(func.count()).select_from(base.where(*conditions).subquery())
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        base.where(*conditions)
        .order_by(ExchangeProposal.created_at.desc(), ExchangeProposal.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return _hydrate_proposals(db, list(rows), user_id), total


def get_proposal(db: Session, user_id: int, proposal_id: int) -> ProposalOut:
    proposal, owner_id = _get_proposal_and_owner(db, proposal_id)
    if user_id not in (proposal.proposer_id, owner_id):
        raise Forbidden()
    return _hydrate_proposals(db, [proposal], user_id)[0]


def accept_proposal(db: Session, user_id: int, proposal_id: int) -> ProposalOut:
    proposal, owner_id = _get_proposal_and_owner(db, proposal_id, lock=True)
    if user_id != owner_id:
        raise Forbidden("Only the listing owner can accept this proposal.")
    if proposal.status != "pending":
        raise InvalidTransition("Only pending proposals can be accepted.")

    offered_ids = list(
        db.scalars(
            select(ExchangeOfferItem.listing_id).where(
                ExchangeOfferItem.proposal_id == proposal.id
            )
        ).all()
    )
    involved_ids = sorted({proposal.target_listing_id, *offered_ids})

    # Lock and reserve every involved listing in ascending id order (BR-03/04).
    try:
        for lid in involved_ids:
            set_listing_status(db, lid, "reserved")
    except (ListingInvalidTransition, ListingNotFound) as exc:
        raise InvalidTransition(str(exc)) from exc

    proposal.status = "accepted"
    db.flush()

    # Close competing pending proposals touching any of the reserved listings.
    competing = db.execute(
        text(
            """
            SELECT DISTINCT ep.id, ep.proposer_id
            FROM exchange_proposals ep
            LEFT JOIN exchange_offer_items eoi ON eoi.proposal_id = ep.id
            WHERE ep.id <> :pid
              AND ep.status = 'pending'
              AND (ep.target_listing_id = ANY(:lids) OR eoi.listing_id = ANY(:lids))
            """
        ),
        {"pid": proposal.id, "lids": involved_ids},
    ).all()
    if competing:
        competing_ids = [row.id for row in competing]
        db.execute(
            text(
                "UPDATE exchange_proposals SET status = 'closed' WHERE id = ANY(:ids)"
            ),
            {"ids": competing_ids},
        )
        for row in competing:
            notify(
                db,
                user_id=int(row.proposer_id),
                type="exchange_closed",
                link=f"/exchanges/{row.id}",
            )

    notify(
        db,
        user_id=proposal.proposer_id,
        type="exchange_accepted",
        link=f"/exchanges/{proposal.id}",
    )
    db.flush()
    return _hydrate_proposals(db, [proposal], user_id)[0]


def reject_proposal(db: Session, user_id: int, proposal_id: int) -> ProposalOut:
    proposal, owner_id = _get_proposal_and_owner(db, proposal_id, lock=True)
    if user_id != owner_id:
        raise Forbidden("Only the listing owner can reject this proposal.")
    if proposal.status != "pending":
        raise InvalidTransition("Only pending proposals can be rejected.")
    proposal.status = "rejected"
    notify(
        db,
        user_id=proposal.proposer_id,
        type="exchange_rejected",
        link=f"/exchanges/{proposal.id}",
    )
    db.flush()
    return _hydrate_proposals(db, [proposal], user_id)[0]


def withdraw_proposal(db: Session, user_id: int, proposal_id: int) -> ProposalOut:
    proposal, owner_id = _get_proposal_and_owner(db, proposal_id, lock=True)
    if user_id != proposal.proposer_id:
        raise Forbidden("Only the proposer can withdraw this proposal.")
    if proposal.status != "pending":
        raise InvalidTransition("Only pending proposals can be withdrawn.")
    proposal.status = "withdrawn"
    notify(
        db,
        user_id=owner_id,
        type="exchange_withdrawn",
        link=f"/exchanges/{proposal.id}",
    )
    db.flush()
    return _hydrate_proposals(db, [proposal], user_id)[0]


def confirm_exchange(db: Session, user_id: int, proposal_id: int) -> ProposalOut:
    proposal, owner_id = _get_proposal_and_owner(db, proposal_id, lock=True)
    if user_id not in (proposal.proposer_id, owner_id):
        raise Forbidden()
    if proposal.status != "accepted":
        raise InvalidTransition("Only accepted exchanges can be confirmed.")

    if user_id == proposal.proposer_id:
        proposal.proposer_confirmed = True
    else:
        proposal.owner_confirmed = True

    if proposal.proposer_confirmed and proposal.owner_confirmed:
        offered_ids = list(
            db.scalars(
                select(ExchangeOfferItem.listing_id).where(
                    ExchangeOfferItem.proposal_id == proposal.id
                )
            ).all()
        )
        for lid in sorted({proposal.target_listing_id, *offered_ids}):
            set_listing_status(db, lid, "unavailable", "exchanged")
        proposal.status = "completed"
        for recipient in (proposal.proposer_id, owner_id):
            notify(
                db,
                user_id=recipient,
                type="exchange_completed",
                link=f"/exchanges/{proposal.id}",
            )

    db.flush()
    return _hydrate_proposals(db, [proposal], user_id)[0]


def cancel_exchange(db: Session, user_id: int, proposal_id: int) -> ProposalOut:
    proposal, owner_id = _get_proposal_and_owner(db, proposal_id, lock=True)
    if user_id not in (proposal.proposer_id, owner_id):
        raise Forbidden()
    if proposal.status != "accepted":
        raise InvalidTransition("Only accepted exchanges can be cancelled.")

    offered_ids = list(
        db.scalars(
            select(ExchangeOfferItem.listing_id).where(
                ExchangeOfferItem.proposal_id == proposal.id
            )
        ).all()
    )
    for lid in sorted({proposal.target_listing_id, *offered_ids}):
        set_listing_status(db, lid, "available")

    proposal.status = "cancelled"
    other = owner_id if user_id == proposal.proposer_id else proposal.proposer_id
    notify(
        db,
        user_id=other,
        type="exchange_cancelled",
        link=f"/exchanges/{proposal.id}",
    )
    db.flush()
    return _hydrate_proposals(db, [proposal], user_id)[0]
