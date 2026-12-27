"""Request and response shapes, matching ``docs/openapi.json``."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# Shared shapes are reused so the published component names stay the same.
from app.modules.listings.schemas import ErrorResponse, OwnerCard, Page

__all__ = ["CommentIn", "CommentOut", "ErrorResponse", "OwnerCard", "Page"]


class CommentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=500)


class CommentOut(BaseModel):
    id: int
    author: OwnerCard
    body: str
    created_at: datetime
