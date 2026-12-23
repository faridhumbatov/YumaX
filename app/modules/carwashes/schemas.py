"""carwashes modulu üçün Pydantic sorğu və cavab sxemləri."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.carwashes.models import WorkStatus


class BayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    carwash_id: int
    bay_number: int
    label: str
    is_active: bool


class ServiceOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    carwash_id: int
    vehicle_type: str
    service_name: str
    duration_minutes: int
    price_azn: int


class CarWashOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    district: str
    address: str
    phone: str
    whatsapp: str
    tel_url: str
    whatsapp_url: str
    status: str
    status_label: str
    manual_queue_count: int
    manual_free_minutes: int | None
    open_hours: str
    notes: str
    bays: list[BayOut] = []
    services: list[ServiceOptionOut] = []


class CarWashProfileUpdate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    district: str = Field(..., min_length=2, max_length=60)
    address: str = Field(..., min_length=4, max_length=220)
    phone: str = Field(..., min_length=7, max_length=30)
    whatsapp: str = Field(..., min_length=7, max_length=30)
    status: WorkStatus = WorkStatus.OPEN
    open_hours: str = Field(default="08:00 - 23:00", min_length=3, max_length=40)
    notes: str = Field(default="", max_length=250)
    bay_count: int | None = Field(default=None, ge=1, le=20)
    manual_queue_count: int | None = Field(default=None, ge=0, le=100)
    manual_free_minutes: int | None = Field(default=None, ge=0, le=480)

    @field_validator("name", "district", "address", "phone", "whatsapp", "open_hours", "notes")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class QuickQueueUpdate(BaseModel):
    delta: int | None = Field(default=None, ge=-10, le=10)
    manual_queue_count: int | None = Field(default=None, ge=0, le=100)
    manual_free_minutes: int | None = Field(default=None, ge=0, le=480)
    status: WorkStatus | None = None
