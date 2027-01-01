"""HTTP endpoints for reports and admin moderation (N5)."""

from typing import Annotated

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
DbDep = Annotated[Session, Depends(get_db)]
UserDep = Annotated[AuthenticatedUser, Depends(require_user)]
AdminDep = Annotated[AuthenticatedUser, Depends(require_admin)]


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
    user: UserDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
    status_filter: Annotated[ReportStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[ReportOut]:
    _ = admin
    return service.list_reports(
        db, status_filter=status_filter, page=page, page_size=page_size
    )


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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
    status_filter: Annotated[UserStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[AdminUserOut]:
    _ = admin
    return service.list_users(
        db, status_filter=status_filter, q=q, page=page, page_size=page_size
    )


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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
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
    admin: AdminDep,
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[AdminActionOut]:
    _ = admin
    return service.list_actions(db, page=page, page_size=page_size)
