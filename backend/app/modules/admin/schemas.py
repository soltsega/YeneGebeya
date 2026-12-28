"""Request and response schemas for reports and admin endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.messaging.schemas import ErrorResponse, OwnerCard, Page

TargetType = Literal["listing", "user", "post", "comment"]
ReportReason = Literal["spam", "prohibited_item", "scam_fraud", "offensive", "other"]
ReportStatus = Literal["open", "resolved", "dismissed"]
UserStatus = Literal["active", "suspended"]
AdminActionType = Literal[
    "remove_content",
    "dismiss_report",
    "suspend_user",
    "reinstate_user",
    "category_added",
    "category_renamed",
    "category_deactivated",
]


class ReportCreate(BaseModel):
    target_type: TargetType
    target_id: int = Field(ge=1)
    reason: ReportReason
    details: str | None = Field(default=None, max_length=500)


class ReportOut(BaseModel):
    id: int
    target_type: TargetType
    target_id: int
    reason: ReportReason
    details: str | None
    status: ReportStatus
    reporter: OwnerCard
    created_at: datetime
    handled_at: datetime | None


class TargetPreview(BaseModel):
    title: str
    summary: str
    thumb_url: str | None
    owner: OwnerCard | None


class ReportDetail(ReportOut):
    target_preview: TargetPreview
    earlier_reports_on_target: int


class RemoveIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class SuspendIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    report_id: int | None = Field(default=None, ge=1)


class AdminUserOut(BaseModel):
    id: int
    display_name: str
    email: str
    status: UserStatus
    suspension_reason: str | None
    created_at: datetime


class CategoryAdmin(BaseModel):
    id: int
    name: str
    is_active: bool


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=40)


class CategoryUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    is_active: bool


class AdminActionOut(BaseModel):
    id: int
    admin: OwnerCard
    action: AdminActionType
    target_type: str
    target_id: int
    report_id: int | None
    reason: str | None
    created_at: datetime


__all__ = [
    "AdminActionOut",
    "AdminUserOut",
    "CategoryAdmin",
    "CategoryCreate",
    "CategoryUpdate",
    "ErrorResponse",
    "OwnerCard",
    "Page",
    "RemoveIn",
    "ReportCreate",
    "ReportDetail",
    "ReportOut",
    "SuspendIn",
    "TargetPreview",
]
