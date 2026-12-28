from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.messaging.schemas import OwnerCard


class InterestIn(BaseModel):
    note: str | None = Field(default=None, max_length=300)


class InterestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    note: str | None
    selected: bool
    created_at: datetime
    user: OwnerCard


class SelectIn(BaseModel):
    user_id: int


class ListingStatusOut(BaseModel):
    id: int
    status: Literal["available", "reserved", "unavailable"]
    closed_reason: (
        Literal[
            "sold",
            "given_away",
            "exchanged",
            "withdrawn",
        ]
        | None
    )
