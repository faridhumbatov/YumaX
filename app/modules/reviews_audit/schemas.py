"""reviews_audit modulu üçün Pydantic sorğu və cavab sxemləri."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReviewCreate(BaseModel):
    ticket_code: str = Field(..., min_length=3, max_length=20)
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=500)

    @field_validator("ticket_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Bilet kodu boş ola bilməz.")
        return cleaned

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str) -> str:
        return value.strip()


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    carwash_id: int
    ticket_id: int
    ticket_code: str
    author_name: str
    rating: int
    comment: str
    created_at: datetime


class RatingStatsOut(BaseModel):
    carwash_id: int
    average_rating: float
    review_count: int


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    database: str
    timestamp: str
    carwashes_count: int
    active_tickets_count: int
