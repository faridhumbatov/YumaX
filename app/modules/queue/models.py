"""queue modulunun verilənlər bazası modeli: QueueTicket."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.config import now_baku
from app.database import Base
from app.modules.queue.state_machine import TICKET_STATUS_LABELS, TicketStatus


class QueueTicket(Base):
    """Avtoyuma növbəsi və boks rezervasiya bileti (məs: YX-104)."""

    __tablename__ = "queue_tickets"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="ck_ticket_duration_pos"),
        CheckConstraint("price_azn > 0", name="ck_ticket_price_pos"),
        # Eyni boks və eyni vaxt slotu üçün paralel aktiv rezervasiyanı DB səviyyəsində bloklayır
        Index(
            "uq_active_bay_slot",
            "bay_id",
            "slot_time",
            unique=True,
            sqlite_where=text("status IN ('WAITING', 'WASHING')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    carwash_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("carwashes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bay_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("bays.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_option_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_options.id", ondelete="RESTRICT"), nullable=False
    )
    driver_name: Mapped[str] = mapped_column(String(80), nullable=False)
    driver_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    plate_number: Mapped[str] = mapped_column(String(24), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(40), nullable=False)
    service_name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price_azn: Mapped[int] = mapped_column(Integer, nullable=False)
    slot_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TicketStatus.WAITING, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now_baku)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_baku, onupdate=now_baku
    )

    @property
    def status_label(self) -> str:
        return TICKET_STATUS_LABELS.get(self.status, self.status)
