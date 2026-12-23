"""reviews_audit modulunun verilənlər bazası modelləri: Review və AuditLog."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.config import now_baku
from app.database import Base


class Review(Base):
    """Yalnız tamamlanmış (COMPLETED) bilet əsasında yazılan təsdiqlənmiş rəy."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    carwash_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("carwashes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticket_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("queue_tickets.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    ticket_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    author_name: Mapped[str] = mapped_column(String(80), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now_baku)


class AuditLog(Base):
    """Əsas biznes əməliyyatlarının (rezervasiya, status keçidi, no-show, rəy) audit jurnalı."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(60), nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now_baku)
