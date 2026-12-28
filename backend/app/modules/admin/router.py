"""HTTP endpoints for reports and admin moderation (N5)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthenticatedUser, require_admin, require_user
from app.core.tx import transaction
from app.modules.admin import service
from app.modules.admin.schemas import (
    AdminActionOut,
    AdminUserOut,
    CategoryAdmin,
    CategoryCreate,
    CategoryUpdate,
    ErrorResponse,
    Page,
    RemoveIn,
    ReportCreate,
    ReportDetail,
    ReportOut,
    ReportStatus,
    SuspendIn,
    UserStatus,
)

router = APIRouter(tags=["reports and admin"])


@router.post(
    "/reports",
    response_model=ReportOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_report",
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def create_report(
    body: ReportCreate,
    user: AuthenticatedUser = Depends(require_user),
    db: Session = Depends(get_db),
) -> ReportOut:
    with transaction(db):
        return service.create_report(db, user.id, body)


@router.get(
    "/admin/reports",
    response_model=Page[ReportOut],
    operation_id="admin_list_reports",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def admin_list_reports(
    status_filter: ReportStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[ReportOut]:
    _ = admin
    return service.list_reports(db, status_filter=status_filter, page=page, page_size=page_size)


@router.get(
    "/admin/reports/{report_id}",
    response_model=ReportDetail,
    operation_id="admin_get_report",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def admin_get_report(
    report_id: int,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ReportDetail:
    _ = admin
    return service.get_report_detail(db, report_id)


@router.post(
    "/admin/reports/{report_id}/remove",
    response_model=ReportOut,
    operation_id="admin_remove_content",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def admin_remove_content(
    report_id: int,
    body: RemoveIn,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ReportOut:
    with transaction(db):
        return service.remove_content(db, admin.id, report_id, body.reason)


@router.post(
    "/admin/reports/{report_id}/dismiss",
    response_model=ReportOut,
    operation_id="admin_dismiss_report",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def admin_dismiss_report(
    report_id: int,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ReportOut:
    with transaction(db):
        return service.dismiss_report(db, admin.id, report_id)


@router.get(
    "/admin/users",
    response_model=Page[AdminUserOut],
    operation_id="admin_list_users",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def admin_list_users(
    status_filter: UserStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[AdminUserOut]:
    _ = admin
    return service.list_users(db, status_filter=status_filter, q=q, page=page, page_size=page_size)


@router.post(
    "/admin/users/{user_id}/suspend",
    response_model=AdminUserOut,
    operation_id="admin_suspend_user",
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def admin_suspend_user(
    user_id: int,
    body: SuspendIn,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    with transaction(db):
        return service.suspend_user(
            db, admin.id, user_id, reason=body.reason, report_id=body.report_id
        )


@router.post(
    "/admin/users/{user_id}/reinstate",
    response_model=AdminUserOut,
    operation_id="admin_reinstate_user",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def admin_reinstate_user(
    user_id: int,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    with transaction(db):
        return service.reinstate_user(db, admin.id, user_id)


@router.get(
    "/admin/categories",
    response_model=list[CategoryAdmin],
    operation_id="admin_list_categories",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def admin_list_categories(
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[CategoryAdmin]:
    _ = admin
    return service.list_categories(db)


@router.post(
    "/admin/categories",
    response_model=CategoryAdmin,
    status_code=status.HTTP_201_CREATED,
    operation_id="admin_add_category",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def admin_add_category(
    body: CategoryCreate,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryAdmin:
    with transaction(db):
        return service.add_category(db, admin.id, body.name)


@router.put(
    "/admin/categories/{category_id}",
    response_model=CategoryAdmin,
    operation_id="admin_update_category",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def admin_update_category(
    category_id: int,
    body: CategoryUpdate,
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryAdmin:
    with transaction(db):
        return service.update_category(
            db, admin.id, category_id, name=body.name, is_active=body.is_active
        )


@router.get(
    "/admin/actions",
    response_model=Page[AdminActionOut],
    operation_id="admin_list_actions",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def admin_list_actions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    admin: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[AdminActionOut]:
    _ = admin
    return service.list_actions(db, page=page, page_size=page_size)
