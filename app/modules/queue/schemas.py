"""queue modulu üçün Pydantic sorğu və cavab sxemləri."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.queue.state_machine import TicketStatus


class TicketCreate(BaseModel):
    carwash_id: int = Field(..., ge=1)
    bay_id: int = Field(..., ge=1)
    service_option_id: int = Field(..., ge=1)
    driver_name: str = Field(..., min_length=2, max_length=80)
    driver_phone: str = Field(..., min_length=7, max_length=30)
    plate_number: str = Field(..., min_length=4, max_length=24)
    slot_time: datetime | None = None

    @field_validator("driver_name", "driver_phone", "plate_number")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Bu sahə boş ola bilməz.")
        return cleaned

    @field_validator("plate_number")
    @classmethod
    def normalize_plate(cls, value: str) -> str:
        return value.strip().upper()


class TicketTransitionRequest(BaseModel):
    target_status: TicketStatus


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_code: str
    carwash_id: int
    bay_id: int
    service_option_id: int
    driver_name: str
    driver_phone: str
    plate_number: str
    vehicle_type: str
    service_name: str
    duration_minutes: int
    price_azn: int
    slot_time: datetime
    status: str
    status_label: str
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class BayLiveStatusOut(BaseModel):
    bay_id: int
    bay_number: int
    label: str
    visual_state: str  # FREE (Yaşıl), WASHING (Qırmızı), RESERVED (Sarı)
    visual_label: str
    current_ticket_code: str | None = None
    current_plate: str | None = None
    current_vehicle: str | None = None
    waiting_count: int = 0
    remaining_minutes: int = 0


class QueueSnapshotOut(BaseModel):
    carwash_id: int
    washing_count: int
    waiting_count: int
    manual_queue_count: int
    total_queue_count: int
    dynamic_wait_minutes: int
    effective_wait_minutes: int
    bays: list[BayLiveStatusOut]


class NoShowSweepOut(BaseModel):
    released_count: int
    released_ticket_codes: list[str]
