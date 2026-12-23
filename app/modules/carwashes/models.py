"""carwashes modulunun verilənlər bazası modelləri."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import now_baku
from app.database import Base


class WorkStatus(StrEnum):
    """Avtoyumanın cari iş statusu."""

    OPEN = "OPEN"  # Açıq
    BUSY = "BUSY"  # Sıx
    CLOSED = "CLOSED"  # Müvəqqəti bağlı


WORK_STATUS_LABELS: dict[str, str] = {
    WorkStatus.OPEN: "Açıq",
    WorkStatus.BUSY: "Sıx",
    WorkStatus.CLOSED: "Müvəqqəti bağlı",
}


class CarWash(Base):
    """Avtoyuma məkanı və sahibinin idarə etdiyi profil məlumatları."""

    __tablename__ = "carwashes"
    __table_args__ = (
        CheckConstraint("manual_queue_count >= 0", name="ck_carwash_manual_queue_non_neg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(220), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    whatsapp: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=WorkStatus.OPEN)
    manual_queue_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manual_free_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    open_hours: Mapped[str] = mapped_column(String(40), nullable=False, default="08:00 - 23:00")
    notes: Mapped[str] = mapped_column(String(250), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now_baku)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_baku, onupdate=now_baku
    )

    bays: Mapped[list["Bay"]] = relationship(
        "Bay",
        back_populates="carwash",
        cascade="all, delete-orphan",
        order_by="Bay.bay_number",
    )
    services: Mapped[list["ServiceOption"]] = relationship(
        "ServiceOption",
        back_populates="carwash",
        cascade="all, delete-orphan",
        order_by="ServiceOption.price_azn",
    )

    @property
    def status_label(self) -> str:
        return WORK_STATUS_LABELS.get(self.status, self.status)

    @property
    def whatsapp_url(self) -> str:
        digits = "".join(ch for ch in self.whatsapp if ch.isdigit())
        return f"https://wa.me/{digits}" if digits else ""

    @property
    def tel_url(self) -> str:
        cleaned = "".join(ch for ch in self.phone if ch.isdigit() or ch == "+")
        return f"tel:{cleaned}" if cleaned else ""


class Bay(Base):
    """Avtoyumadakı ayrıca boks / peron."""

    __tablename__ = "bays"
    __table_args__ = (UniqueConstraint("carwash_id", "bay_number", name="uq_carwash_bay_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    carwash_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("carwashes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bay_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(60), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_baku, onupdate=now_baku
    )

    carwash: Mapped[CarWash] = relationship("CarWash", back_populates="bays")


class ServiceOption(Base):
    """Maşın növünə və xidmət tipinə görə müddət və qiymət tarifi."""

    __tablename__ = "service_options"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="ck_service_duration_pos"),
        CheckConstraint("price_azn > 0", name="ck_service_price_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    carwash_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("carwashes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_type: Mapped[str] = mapped_column(String(40), nullable=False)
    service_name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price_azn: Mapped[int] = mapped_column(Integer, nullable=False)

    carwash: Mapped[CarWash] = relationship("CarWash", back_populates="services")
