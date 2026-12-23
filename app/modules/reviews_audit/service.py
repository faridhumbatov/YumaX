"""
reviews_audit modulunun biznes məntiqi:
- Yalnız COMPLETED statuslu bilet əsasında 1–5 ulduzlu rəy icazəsi
- Hər tamamlanmış biletə yalnız 1 rəy (saxta/təkrar xalın qarşısı alınır)
- Avtoyuma üzrə orta reytinq hesablanması
- /health üçün DB SELECT 1 yoxlaması
"""

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import APP_NAME, APP_VERSION, now_baku
from app.modules.carwashes.models import CarWash
from app.modules.queue.interface import TicketNotFoundError, TicketStatus, get_ticket_by_code
from app.modules.queue.models import QueueTicket
from app.modules.reviews_audit.audit import record_audit_event
from app.modules.reviews_audit.models import AuditLog, Review
from app.modules.reviews_audit.schemas import HealthResponse, RatingStatsOut, ReviewCreate


class ReviewRuleError(ValueError):
    """Rəy yazma qaydası pozulduqda (tamamlanmamış bilet və ya təkrar rəy) atılan xəta."""


def create_review(
    db: Session, payload: ReviewCreate, *, expected_carwash_id: int | None = None
) -> Review:
    """
    Yalnız COMPLETED statuslu bilet üçün 1–5 ulduz arası rəy yaradır.
    Eyni biletə ikinci rəy yazılmasına icazə verilmir.
    """
    if payload.rating < 1 or payload.rating > 5:
        raise ReviewRuleError("Reytinq 1 ilə 5 ulduz arasında olmalıdır.")

    try:
        ticket = get_ticket_by_code(db, payload.ticket_code)
    except TicketNotFoundError as exc:
        raise ReviewRuleError(str(exc)) from exc

    if expected_carwash_id is not None and ticket.carwash_id != expected_carwash_id:
        raise ReviewRuleError("Bu bilet seçilmiş avtoyumaya aid deyil.")

    if ticket.status != TicketStatus.COMPLETED:
        raise ReviewRuleError(
            f"Rəy yalnız tamamlanmış (COMPLETED) növbədən sonra yazıla bilər. "
            f"Cari status: {ticket.status}."
        )

    existing = db.scalar(select(Review).where(Review.ticket_id == ticket.id))
    if existing is not None:
        raise ReviewRuleError(
            f"{ticket.ticket_code} bileti üçün artıq rəy yazılıb. "
            "Hər tamamlanmış biletə yalnız 1 rəy icazəlidir."
        )

    review = Review(
        carwash_id=ticket.carwash_id,
        ticket_id=ticket.id,
        ticket_code=ticket.ticket_code,
        author_name=ticket.driver_name,
        rating=payload.rating,
        comment=payload.comment,
        created_at=now_baku(),
    )
    db.add(review)
    try:
        db.flush()
        record_audit_event(
            db,
            event_type="review_created",
            entity_type="review",
            entity_id=ticket.ticket_code,
            details={
                "carwash_id": ticket.carwash_id,
                "rating": review.rating,
            },
            commit=False,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ReviewRuleError(f"{ticket.ticket_code} bileti üçün artıq rəy yazılıb.") from exc

    db.refresh(review)
    return review


def list_reviews_for_carwash(db: Session, carwash_id: int) -> list[Review]:
    """Avtoyumaya yazılmış təsdiqlənmiş rəyləri ən yenidən köhnəyə qaytarır."""
    stmt = (
        select(Review)
        .where(Review.carwash_id == carwash_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_review_by_ticket_id(db: Session, ticket_id: int) -> Review | None:
    """Verilmiş bilet üçün rəy yazılıb-yazılmadığını qaytarır."""
    return db.scalar(select(Review).where(Review.ticket_id == ticket_id))


def get_carwash_rating_stats(db: Session, carwash_id: int) -> RatingStatsOut:
    """Bir avtoyuma üçün orta ulduz xalını və rəy sayını hesablayır."""
    avg_val, count_val = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(
            Review.carwash_id == carwash_id
        )
    ).one()
    return RatingStatsOut(
        carwash_id=carwash_id,
        average_rating=round(float(avg_val), 1) if avg_val is not None else 0.0,
        review_count=int(count_val or 0),
    )


def get_all_rating_stats(db: Session) -> dict[int, RatingStatsOut]:
    """Bütün avtoyumaların orta reytinqlərini tək sorğu ilə qaytarır."""
    rows = db.execute(
        select(Review.carwash_id, func.avg(Review.rating), func.count(Review.id)).group_by(
            Review.carwash_id
        )
    ).all()
    return {
        int(cw_id): RatingStatsOut(
            carwash_id=int(cw_id),
            average_rating=round(float(avg_val), 1),
            review_count=int(cnt),
        )
        for cw_id, avg_val, cnt in rows
    }


def list_recent_audit_logs(db: Session, limit: int = 20) -> list[AuditLog]:
    """Son audit qeydlərini qaytarır."""
    return list(db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all())


def check_health(db: Session) -> HealthResponse:
    """Verilənlər bazasını SELECT 1 ilə yoxlayır və tətbiq sağlamlıq JSON-unu qaytarır."""
    db.execute(text("SELECT 1"))
    carwashes_count = int(db.scalar(select(func.count(CarWash.id))) or 0)
    active_tickets_count = int(
        db.scalar(
            select(func.count(QueueTicket.id)).where(
                QueueTicket.status.in_([TicketStatus.WAITING.value, TicketStatus.WASHING.value])
            )
        )
        or 0
    )
    return HealthResponse(
        status="ok",
        app=APP_NAME,
        version=APP_VERSION,
        database="ok",
        timestamp=now_baku().isoformat(),
        carwashes_count=carwashes_count,
        active_tickets_count=active_tickets_count,
    )
