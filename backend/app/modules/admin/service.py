"""Database-backed service functions for reports and admin moderation.

Services receive the SQLAlchemy Session and do not commit; callers wrap mutations
in ``app.core.tx.transaction(db)``.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import storage
from app.modules.admin import errors
from app.modules.admin.schemas import (
    AdminActionOut,
    AdminUserOut,
    CategoryAdmin,
    OwnerCard,
    Page,
    ReportCreate,
    ReportDetail,
    ReportOut,
    TargetPreview,
)
from app.modules.messaging.service import notify


def _owner_card_from_row(row, prefix: str = "u_") -> OwnerCard:
    return OwnerCard(
        id=row[f"{prefix}id"],
        display_name=row[f"{prefix}display_name"],
        photo_url=storage.url(row[f"{prefix}photo_path"]),
        area=row[f"{prefix}area"],
    )


def _fetch_owner_card(db: Session, user_id: int) -> OwnerCard | None:
    row = (
        db.execute(
            text(
                """
                SELECT u.id, u.display_name, u.photo_path, a.name AS area
                FROM users u
                LEFT JOIN areas a ON a.id = u.area_id
                WHERE u.id = :uid
                """
            ),
            {"uid": user_id},
        )
        .mappings()
        .first()
    )
    if not row:
        return None
    return OwnerCard(
        id=row["id"],
        display_name=row["display_name"],
        photo_url=storage.url(row["photo_path"]),
        area=row["area"],
    )


def _ensure_target_exists(db: Session, target_type: str, target_id: int) -> None:
    if target_type == "listing":
        row = db.execute(
            text("SELECT id FROM listings WHERE id = :tid AND removed = false"),
            {"tid": target_id},
        ).first()
    elif target_type == "user":
        row = db.execute(
            text("SELECT id FROM users WHERE id = :tid"),
            {"tid": target_id},
        ).first()
    elif target_type == "post":
        row = db.execute(
            text("SELECT id FROM posts WHERE id = :tid AND removed = false"),
            {"tid": target_id},
        ).first()
    elif target_type == "comment":
        row = db.execute(
            text("SELECT id FROM comments WHERE id = :tid AND removed = false"),
            {"tid": target_id},
        ).first()
    else:
        raise errors.bad_request("INVALID_TARGET_TYPE", "Unsupported target type.")
    if not row:
        raise errors.not_found(f"{target_type.capitalize()} not found.")


def _fetch_report_out(db: Session, report_id: int) -> ReportOut:
    row = (
        db.execute(
            text(
                """
                SELECT r.id, r.target_type, r.target_id, r.reason, r.details, r.status,
                       r.created_at, r.handled_at,
                       u.id AS u_id, u.display_name AS u_display_name,
                       u.photo_path AS u_photo_path, a.name AS u_area
                FROM reports r
                JOIN users u ON u.id = r.reporter_id
                LEFT JOIN areas a ON a.id = u.area_id
                WHERE r.id = :rid
                """
            ),
            {"rid": report_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise errors.not_found("Report not found.")
    return ReportOut(
        id=row["id"],
        target_type=row["target_type"],
        target_id=row["target_id"],
        reason=row["reason"],
        details=row["details"],
        status=row["status"],
        reporter=_owner_card_from_row(row),
        created_at=row["created_at"],
        handled_at=row["handled_at"],
    )


def create_report(db: Session, reporter_id: int, body: ReportCreate) -> ReportOut:
    _ensure_target_exists(db, body.target_type, body.target_id)
    existing = db.execute(
        text(
            """
            SELECT id FROM reports
            WHERE reporter_id = :reporter_id
              AND target_type = :target_type
              AND target_id = :target_id
              AND status = 'open'
            """
        ),
        {
            "reporter_id": reporter_id,
            "target_type": body.target_type,
            "target_id": body.target_id,
        },
    ).first()
    if existing:
        raise errors.conflict(
            "ALREADY_REPORTED", "You already have an open report on this target."
        )

    details = body.details.strip() if body.details else None
    try:
        row = db.execute(
            text(
                """
                INSERT INTO reports (
                    reporter_id, target_type, target_id, reason, details
                )
                VALUES (:reporter_id, :target_type, :target_id, :reason, :details)
                RETURNING id
                """
            ),
            {
                "reporter_id": reporter_id,
                "target_type": body.target_type,
                "target_id": body.target_id,
                "reason": body.reason,
                "details": details,
            },
        ).first()
    except IntegrityError as exc:
        raise errors.conflict(
            "ALREADY_REPORTED", "You already have an open report on this target."
        ) from exc

    return _fetch_report_out(db, row.id)


def list_reports(
    db: Session,
    *,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> Page[ReportOut]:
    where_sql = "WHERE r.status = :status" if status_filter else ""
    params: dict = {"limit": page_size, "offset": (page - 1) * page_size}
    if status_filter:
        params["status"] = status_filter

    total = db.execute(
        text(f"SELECT COUNT(*) FROM reports r {where_sql}"),
        params,
    ).scalar_one()

    rows = (
        db.execute(
            text(
                f"""
                SELECT r.id, r.target_type, r.target_id, r.reason, r.details, r.status,
                       r.created_at, r.handled_at,
                       u.id AS u_id, u.display_name AS u_display_name,
                       u.photo_path AS u_photo_path, a.name AS u_area
                FROM reports r
                JOIN users u ON u.id = r.reporter_id
                LEFT JOIN areas a ON a.id = u.area_id
                {where_sql}
                ORDER BY r.created_at DESC, r.id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    items = [
        ReportOut(
            id=row["id"],
            target_type=row["target_type"],
            target_id=row["target_id"],
            reason=row["reason"],
            details=row["details"],
            status=row["status"],
            reporter=_owner_card_from_row(row),
            created_at=row["created_at"],
            handled_at=row["handled_at"],
        )
        for row in rows
    ]
    return Page(items=items, page=page, page_size=page_size, total=total)


def _build_target_preview(
    db: Session, target_type: str, target_id: int
) -> TargetPreview:
    if target_type == "listing":
        row = (
            db.execute(
                text(
                    """
                    SELECT l.title, l.description, l.owner_id,
                           (SELECT li.thumb_path FROM listing_images li
                            WHERE li.listing_id = l.id
                            ORDER BY li.position ASC, li.id ASC LIMIT 1) AS thumb_path
                    FROM listings l
                    WHERE l.id = :tid
                    """
                ),
                {"tid": target_id},
            )
            .mappings()
            .first()
        )
        if row:
            return TargetPreview(
                title=row["title"],
                summary=(row["description"] or "")[:160],
                thumb_url=storage.url(row["thumb_path"]),
                owner=_fetch_owner_card(db, row["owner_id"]),
            )
    elif target_type == "user":
        owner = _fetch_owner_card(db, target_id)
        row = (
            db.execute(
                text("SELECT display_name, status FROM users WHERE id = :tid"),
                {"tid": target_id},
            )
            .mappings()
            .first()
        )
        if row and owner:
            return TargetPreview(
                title=row["display_name"],
                summary=f"Account status: {row['status']}",
                thumb_url=owner.photo_url,
                owner=owner,
            )
    elif target_type == "post":
        row = (
            db.execute(
                text("SELECT author_id, body, photo_path FROM posts WHERE id = :tid"),
                {"tid": target_id},
            )
            .mappings()
            .first()
        )
        if row:
            owner = _fetch_owner_card(db, row["author_id"])
            return TargetPreview(
                title=f"Post by {owner.display_name}"
                if owner
                else f"Post #{target_id}",
                summary=(row["body"] or "")[:160],
                thumb_url=storage.url(row["photo_path"]),
                owner=owner,
            )
    elif target_type == "comment":
        row = (
            db.execute(
                text("SELECT author_id, post_id, body FROM comments WHERE id = :tid"),
                {"tid": target_id},
            )
            .mappings()
            .first()
        )
        if row:
            owner = _fetch_owner_card(db, row["author_id"])
            return TargetPreview(
                title=f"Comment on post #{row['post_id']}",
                summary=(row["body"] or "")[:160],
                thumb_url=None,
                owner=owner,
            )

    return TargetPreview(title="[Unavailable]", summary="", thumb_url=None, owner=None)


def get_report_detail(db: Session, report_id: int) -> ReportDetail:
    report = _fetch_report_out(db, report_id)
    earlier = db.execute(
        text(
            """
            SELECT COUNT(*) FROM reports
            WHERE target_type = :ttype AND target_id = :tid AND id <> :rid
            """
        ),
        {"ttype": report.target_type, "tid": report.target_id, "rid": report_id},
    ).scalar_one()
    preview = _build_target_preview(db, report.target_type, report.target_id)
    return ReportDetail(
        **report.model_dump(),
        target_preview=preview,
        earlier_reports_on_target=earlier,
    )


def remove_content(
    db: Session, admin_id: int, report_id: int, reason: str
) -> ReportOut:
    report = (
        db.execute(
            text(
                "SELECT id, target_type, target_id, "
                "status FROM reports WHERE id = :rid FOR UPDATE"
            ),
            {"rid": report_id},
        )
        .mappings()
        .first()
    )
    if not report:
        raise errors.not_found("Report not found.")
    if report["status"] != "open":
        raise errors.conflict(
            "REPORT_ALREADY_HANDLED", "Report has already been handled."
        )

    ttype = report["target_type"]
    tid = report["target_id"]
    if ttype == "user":
        raise errors.unprocessable(
            "INVALID_TARGET", "User reports must be handled by suspending the user."
        )

    owner_id: int | None = None
    link = "/"
    if ttype == "listing":
        row = (
            db.execute(
                text(
                    "SELECT owner_id, status, "
                    "removed FROM listings WHERE id = :tid FOR UPDATE"
                ),
                {"tid": tid},
            )
            .mappings()
            .first()
        )
        if not row:
            raise errors.not_found("Listing not found.")
        if row["status"] == "reserved":
            raise errors.conflict(
                "LISTING_RESERVED",
                "Cannot remove a reserved listing before cancelling the reservation.",
            )
        db.execute(
            text(
                "UPDATE listings SET removed = true, status = 'unavailable', "
                "closed_reason = 'withdrawn' WHERE id = :tid"
            ),
            {"tid": tid},
        )
        owner_id = row["owner_id"]
        link = f"/listings/{tid}"
    elif ttype == "post":
        row = db.execute(
            text("UPDATE posts SET removed = true WHERE id = :tid RETURNING author_id"),
            {"tid": tid},
        ).first()
        if not row:
            raise errors.not_found("Post not found.")
        owner_id = row.author_id
        link = "/community"
    elif ttype == "comment":
        row = db.execute(
            text(
                "UPDATE comments SET removed = true WHERE id = :tid RETURNING author_id"
            ),
            {"tid": tid},
        ).first()
        if not row:
            raise errors.not_found("Comment not found.")
        owner_id = row.author_id
        link = "/community"

    clean_reason = reason.strip()
    db.execute(
        text(
            """
            UPDATE reports
            SET status = 'resolved',
                handled_by = :admin_id,
                action_taken = :reason,
                handled_at = now()
            WHERE id = :rid
            """
        ),
        {"admin_id": admin_id, "reason": clean_reason, "rid": report_id},
    )
    db.execute(
        text(
            """
            INSERT INTO admin_actions (
                admin_id, action, target_type, target_id, report_id, reason
            )
            VALUES (:admin_id, 'remove_content', :ttype, :tid, :rid, :reason)
            """
        ),
        {
            "admin_id": admin_id,
            "ttype": ttype,
            "tid": tid,
            "rid": report_id,
            "reason": clean_reason,
        },
    )
    if owner_id is not None:
        notify(db, owner_id, "content_removed", link)

    return _fetch_report_out(db, report_id)


def dismiss_report(db: Session, admin_id: int, report_id: int) -> ReportOut:
    report = (
        db.execute(
            text(
                "SELECT id, target_type, target_id, "
                "status FROM reports WHERE id = :rid FOR UPDATE"
            ),
            {"rid": report_id},
        )
        .mappings()
        .first()
    )
    if not report:
        raise errors.not_found("Report not found.")
    if report["status"] != "open":
        raise errors.conflict(
            "REPORT_ALREADY_HANDLED", "Report has already been handled."
        )

    db.execute(
        text(
            """
            UPDATE reports
            SET status = 'dismissed',
                handled_by = :admin_id,
                action_taken = 'dismissed',
                handled_at = now()
            WHERE id = :rid
            """
        ),
        {"admin_id": admin_id, "rid": report_id},
    )
    db.execute(
        text(
            """
            INSERT INTO admin_actions (
                admin_id, action, target_type, target_id, report_id, reason
            )
            VALUES (:admin_id, 'dismiss_report', :ttype, :tid, :rid, NULL)
            """
        ),
        {
            "admin_id": admin_id,
            "ttype": report["target_type"],
            "tid": report["target_id"],
            "rid": report_id,
        },
    )
    return _fetch_report_out(db, report_id)


def list_users(
    db: Session,
    *,
    status_filter: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> Page[AdminUserOut]:
    clauses: list[str] = []
    params: dict = {"limit": page_size, "offset": (page - 1) * page_size}
    if status_filter:
        clauses.append("status = :status")
        params["status"] = status_filter
    if q and q.strip():
        clauses.append("(display_name ILIKE :q OR email ILIKE :q)")
        params["q"] = f"%{q.strip()}%"

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    total = db.execute(
        text(f"SELECT COUNT(*) FROM users {where_sql}"), params
    ).scalar_one()
    rows = (
        db.execute(
            text(
                f"""
                SELECT id, display_name, email, status, suspension_reason, created_at
                FROM users
                {where_sql}
                ORDER BY created_at DESC, id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return Page(
        items=[AdminUserOut(**row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


def suspend_user(
    db: Session,
    admin_id: int,
    user_id: int,
    *,
    reason: str,
    report_id: int | None = None,
) -> AdminUserOut:
    if user_id == admin_id:
        raise errors.bad_request(
            "CANNOT_SUSPEND_SELF", "You cannot suspend your own account."
        )

    clean_reason = reason.strip()
    row = (
        db.execute(
            text(
                """
                UPDATE users
                SET status = 'suspended',
                    suspension_reason = :reason
                WHERE id = :uid
                RETURNING id, display_name, email, status, suspension_reason, created_at
                """
            ),
            {"uid": user_id, "reason": clean_reason},
        )
        .mappings()
        .first()
    )
    if not row:
        raise errors.not_found("User not found.")

    if report_id is not None:
        updated_report = db.execute(
            text(
                """
                UPDATE reports
                SET status = 'resolved',
                    handled_by = :admin_id,
                    action_taken = :reason,
                    handled_at = now()
                WHERE id = :rid
                RETURNING id
                """
            ),
            {"admin_id": admin_id, "reason": clean_reason, "rid": report_id},
        ).first()
        if not updated_report:
            raise errors.not_found("Report not found.")

    db.execute(
        text(
            """
            INSERT INTO admin_actions (
                admin_id, action, target_type, target_id, report_id, reason
            )
            VALUES (:admin_id, 'suspend_user', 'user', :uid, :rid, :reason)
            """
        ),
        {
            "admin_id": admin_id,
            "uid": user_id,
            "rid": report_id,
            "reason": clean_reason,
        },
    )
    notify(db, user_id, "account_suspended", "/profile")
    return AdminUserOut(**row)


def reinstate_user(db: Session, admin_id: int, user_id: int) -> AdminUserOut:
    row = (
        db.execute(
            text(
                """
                UPDATE users
                SET status = 'active',
                    suspension_reason = NULL
                WHERE id = :uid
                RETURNING id, display_name, email, status, suspension_reason, created_at
                """
            ),
            {"uid": user_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise errors.not_found("User not found.")

    db.execute(
        text(
            """
            INSERT INTO admin_actions (
                admin_id, action, target_type, target_id, report_id, reason
            )
            VALUES (:admin_id, 'reinstate_user', 'user', :uid, NULL, NULL)
            """
        ),
        {"admin_id": admin_id, "uid": user_id},
    )
    notify(db, user_id, "account_reinstated", "/profile")
    return AdminUserOut(**row)


def list_categories(db: Session) -> list[CategoryAdmin]:
    rows = (
        db.execute(
            text("SELECT id, name, is_active FROM categories ORDER BY id ASC")
        )
        .mappings()
        .all()
    )
    return [CategoryAdmin(**row) for row in rows]


def add_category(db: Session, admin_id: int, name: str) -> CategoryAdmin:
    clean_name = name.strip()
    existing = db.execute(
        text("SELECT id FROM categories WHERE LOWER(name) = LOWER(:name)"),
        {"name": clean_name},
    ).first()
    if existing:
        raise errors.conflict(
            "CATEGORY_EXISTS", "A category with this name already exists."
        )

    row = (
        db.execute(
            text(
                """
                INSERT INTO categories (name, is_active)
                VALUES (:name, true)
                RETURNING id, name, is_active
                """
            ),
            {"name": clean_name},
        )
        .mappings()
        .first()
    )
    db.execute(
        text(
            """
            INSERT INTO admin_actions (
                admin_id, action, target_type, target_id, report_id, reason
            )
            VALUES (:admin_id, 'category_added', 'category', :cid, NULL, :name)
            """
        ),
        {"admin_id": admin_id, "cid": row["id"], "name": clean_name},
    )
    return CategoryAdmin(**row)


def update_category(
    db: Session, admin_id: int, category_id: int, *, name: str, is_active: bool
) -> CategoryAdmin:
    current = (
        db.execute(
            text(
                "SELECT id, name, is_active FROM categories WHERE id = :cid FOR UPDATE"
            ),
            {"cid": category_id},
        )
        .mappings()
        .first()
    )
    if not current:
        raise errors.not_found("Category not found.")

    clean_name = name.strip()
    dup = db.execute(
        text(
            "SELECT id FROM categories WHERE LOWER(name) = LOWER(:name) AND id <> :cid"
        ),
        {"name": clean_name, "cid": category_id},
    ).first()
    if dup:
        raise errors.conflict(
            "CATEGORY_EXISTS", "A category with this name already exists."
        )

    row = (
        db.execute(
            text(
                """
                UPDATE categories
                SET name = :name, is_active = :is_active
                WHERE id = :cid
                RETURNING id, name, is_active
                """
            ),
            {"cid": category_id, "name": clean_name, "is_active": is_active},
        )
        .mappings()
        .first()
    )
    action = (
        "category_deactivated"
        if current["is_active"] and not is_active
        else "category_renamed"
    )
    db.execute(
        text(
            """
            INSERT INTO admin_actions (
                admin_id, action, target_type, target_id, report_id, reason
            )
            VALUES (:admin_id, :action, 'category', :cid, NULL, :name)
            """
        ),
        {
            "admin_id": admin_id,
            "action": action,
            "cid": category_id,
            "name": clean_name,
        },
    )
    return CategoryAdmin(**row)


def list_actions(
    db: Session, *, page: int = 1, page_size: int = 20
) -> Page[AdminActionOut]:
    total = db.execute(text("SELECT COUNT(*) FROM admin_actions")).scalar_one()
    rows = (
        db.execute(
            text(
                """
                SELECT aa.id, aa.action, aa.target_type, aa.target_id,
                       aa.report_id, aa.reason, aa.created_at,
                       u.id AS u_id, u.display_name AS u_display_name,
                       u.photo_path AS u_photo_path, a.name AS u_area
                FROM admin_actions aa
                JOIN users u ON u.id = aa.admin_id
                LEFT JOIN areas a ON a.id = u.area_id
                ORDER BY aa.created_at DESC, aa.id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            {"limit": page_size, "offset": (page - 1) * page_size},
        )
        .mappings()
        .all()
    )
    items = [
        AdminActionOut(
            id=row["id"],
            admin=_owner_card_from_row(row),
            action=row["action"],
            target_type=row["target_type"],
            target_id=row["target_id"],
            report_id=row["report_id"],
            reason=row["reason"],
            created_at=row["created_at"],
        )
        for row in rows
    ]
    return Page(items=items, page=page, page_size=page_size, total=total)
