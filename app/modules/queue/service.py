"""
queue modulunun əsas biznes məntiqi:
- Atomar boks + vaxt slotu rezervasiyası (double-booking qoruması)
- Vəziyyət maşını keçidləri
- 15 dəqiqəlik NO_SHOW avtomatik boks boşaldılması
- Aktiv və gözləyən maşınlara görə dinamik gözləmə vaxtının hesablanması
"""

import threading
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.config import NO_SHOW_GRACE_MINUTES, now_baku
from app.modules.carwashes.interface import (
    CarWashNotFoundError,
    acquire_bay_write_lock,
    ensure_carwash_accepts_bookings,
    get_active_bays,
    get_average_service_minutes,
    get_bay_for_carwash,
    get_carwash,
    get_service_for_carwash,
)
from app.modules.queue.models import QueueTicket
from app.modules.queue.schemas import BayLiveStatusOut, QueueSnapshotOut, TicketCreate
from app.modules.queue.state_machine import (
    ACTIVE_STATUSES,
    InvalidTransitionError,
    TicketStatus,
    validate_transition,
)
from app.modules.reviews_audit.audit import record_audit_event

# Prosesdaxili əlavə kilid: SQLite-da eyni anda gələn paralel sorğuların
# üst-üstə düşən vaxt intervallarını (overlap) atomar yoxlaması üçün
_BOOKING_LOCK = threading.RLock()


class TicketNotFoundError(ValueError):
    """Növbə bileti tapılmadıqda atılan xəta."""


class SlotConflictError(ValueError):
    """Boks və ya vaxt slotu artıq tutulubsa atılan xəta (HTTP 409)."""


class BookingValidationError(ValueError):
    """Səhv və ya natamam rezervasiya məlumatı üçün xəta (HTTP 400)."""


def _round_slot_time(dt: datetime) -> datetime:
    """Vaxtı dəqiqə dəqiqliyinə gətirir (saniyələri sıfırlayır)."""
    return dt.replace(second=0, microsecond=0)


def _generate_next_ticket_code(db: Session) -> str:
    """Unikal ardıcıl bilet kodu yaradır: YX-101, YX-102, YX-103..."""
    existing_codes = db.scalars(select(QueueTicket.ticket_code)).all()
    max_num = 100
    for code in existing_codes:
        if code.startswith("YX-"):
            suffix = code[3:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"YX-{max_num + 1}"


def _active_tickets_for_bay(db: Session, bay_id: int) -> list[QueueTicket]:
    """Bir boksa aid hazırda aktiv (WAITING və WASHING) biletləri qaytarır."""
    stmt = (
        select(QueueTicket)
        .where(
            QueueTicket.bay_id == bay_id,
            QueueTicket.status.in_([s.value for s in ACTIVE_STATUSES]),
        )
        .order_by(QueueTicket.slot_time.asc(), QueueTicket.id.asc())
    )
    return list(db.scalars(stmt).all())


def _has_time_overlap(
    existing: QueueTicket, new_start: datetime, new_duration_minutes: int
) -> bool:
    """İki rezervasiya intervalının eyni boksa üst-üstə düşüb-düşmədiyini yoxlayır."""
    existing_start = existing.slot_time
    existing_end = existing_start + timedelta(minutes=existing.duration_minutes)
    new_end = new_start + timedelta(minutes=new_duration_minutes)
    return existing_start < new_end and new_start < existing_end


def process_no_shows(
    db: Session,
    *,
    carwash_id: int | None = None,
    bay_id: int | None = None,
    now: datetime | None = None,
    commit: bool = True,
) -> list[QueueTicket]:
    """
    15 dəqiqəlik NO_SHOW qaydası:
    Slot vaxtından 15 dəqiqə və ya daha çox gecikmiş, hələ WASHING statusuna
    keçməmiş WAITING biletləri avtomatik NO_SHOW edilir və boks növbəti maşın
    üçün boşaldılır.
    """
    current_time = now or now_baku()
    cutoff = current_time - timedelta(minutes=NO_SHOW_GRACE_MINUTES)

    stmt = select(QueueTicket).where(
        QueueTicket.status == TicketStatus.WAITING,
        QueueTicket.slot_time <= cutoff,
    )
    if carwash_id is not None:
        stmt = stmt.where(QueueTicket.carwash_id == carwash_id)
    if bay_id is not None:
        stmt = stmt.where(QueueTicket.bay_id == bay_id)

    overdue_tickets = list(db.scalars(stmt.order_by(QueueTicket.slot_time.asc())).all())
    if not overdue_tickets:
        return []

    released: list[QueueTicket] = []
    for ticket in overdue_tickets:
        validate_transition(ticket.status, TicketStatus.NO_SHOW)
        ticket.status = TicketStatus.NO_SHOW
        ticket.updated_at = current_time
        released.append(ticket)

        record_audit_event(
            db,
            event_type="no_show_auto_released",
            entity_type="queue_ticket",
            entity_id=ticket.ticket_code,
            details={
                "carwash_id": ticket.carwash_id,
                "bay_id": ticket.bay_id,
                "slot_time": ticket.slot_time.isoformat(),
                "grace_minutes": NO_SHOW_GRACE_MINUTES,
            },
            commit=False,
        )

    if commit:
        db.commit()
    else:
        db.flush()

    return released


def book_ticket(db: Session, payload: TicketCreate, *, now: datetime | None = None) -> QueueTicket:
    """
    Atomar boks və vaxt slotu rezervasiyası.
    Paralel sorğular gəlsə belə:
      1) Proses kilidi + SQLite boks sətrində write-lock (UPDATE bays)
      2) 15 dəq gecikən NO_SHOW slotların təmizlənməsi
      3) Aktiv biletlərlə interval toqquşması yoxlaması
      4) DB səviyyəsində uq_active_bay_slot partial unique index qoruması
    sayəsində ikiqat rezervasiya (double-booking) qətiyyən baş vermir.
    """
    current_time = now or now_baku()
    slot_time = _round_slot_time(payload.slot_time or current_time)

    try:
        ensure_carwash_accepts_bookings(db, payload.carwash_id)
    except CarWashNotFoundError as exc:
        raise BookingValidationError(str(exc)) from exc
    except ValueError as exc:
        raise BookingValidationError(str(exc)) from exc

    bay = get_bay_for_carwash(db, payload.carwash_id, payload.bay_id)
    if bay is None:
        raise BookingValidationError("Seçilmiş boks mövcud deyil və ya deaktivdir.")

    service = get_service_for_carwash(db, payload.carwash_id, payload.service_option_id)
    if service is None:
        raise BookingValidationError("Seçilmiş maşın növü və xidmət tarifi tapılmadı.")

    with _BOOKING_LOCK:
        try:
            # SQLite-da tranzaksiyanı dərhal yazma kilidinə qaldırır
            acquire_bay_write_lock(db, bay.id)

            # Gecikmiş NO_SHOW biletlər varsa əvvəlcə boksu boşalt
            process_no_shows(db, bay_id=bay.id, now=current_time, commit=False)

            active_tickets = _active_tickets_for_bay(db, bay.id)
            for existing in active_tickets:
                if existing.slot_time == slot_time or _has_time_overlap(
                    existing, slot_time, service.duration_minutes
                ):
                    raise SlotConflictError(
                        f"Boks {bay.bay_number} seçilən saat ({slot_time.strftime('%H:%M')}) "
                        f"üçün artıq tutulub ({existing.ticket_code}). Başqa boks və ya saat seçin."
                    )

            ticket_code = _generate_next_ticket_code(db)
            ticket = QueueTicket(
                ticket_code=ticket_code,
                carwash_id=payload.carwash_id,
                bay_id=bay.id,
                service_option_id=service.id,
                driver_name=payload.driver_name,
                driver_phone=payload.driver_phone,
                plate_number=payload.plate_number,
                vehicle_type=service.vehicle_type,
                service_name=service.service_name,
                duration_minutes=service.duration_minutes,
                price_azn=service.price_azn,
                slot_time=slot_time,
                status=TicketStatus.WAITING,
                created_at=current_time,
                updated_at=current_time,
            )
            db.add(ticket)
            db.flush()

            record_audit_event(
                db,
                event_type="ticket_created",
                entity_type="queue_ticket",
                entity_id=ticket.ticket_code,
                details={
                    "carwash_id": ticket.carwash_id,
                    "bay_id": ticket.bay_id,
                    "vehicle_type": ticket.vehicle_type,
                    "duration_minutes": ticket.duration_minutes,
                    "price_azn": ticket.price_azn,
                    "slot_time": ticket.slot_time.isoformat(),
                },
                commit=False,
            )
            db.commit()
            db.refresh(ticket)
            return ticket
        except (IntegrityError, OperationalError) as exc:
            db.rollback()
            raise SlotConflictError(
                "Paralel sorğu səbəbindən bu boks və vaxt slotu artıq rezerv edilib."
            ) from exc
        except SlotConflictError:
            db.rollback()
            raise


def get_ticket_by_code(db: Session, ticket_code: str) -> QueueTicket:
    """Bilet koduna görə (məs: YX-104) növbə biletini tapır."""
    normalized = ticket_code.strip().upper()
    ticket = db.scalar(select(QueueTicket).where(QueueTicket.ticket_code == normalized))
    if ticket is None:
        raise TicketNotFoundError(f"Bilet tapılmadı: {normalized}")
    return ticket


def list_carwash_tickets(
    db: Session, carwash_id: int, *, include_history: bool = True
) -> list[QueueTicket]:
    """Avtoyumanın növbə biletlərini qaytarır (əvvəlcə aktivlər, sonra tarixçə)."""
    stmt = select(QueueTicket).where(QueueTicket.carwash_id == carwash_id)
    if not include_history:
        stmt = stmt.where(QueueTicket.status.in_([s.value for s in ACTIVE_STATUSES]))
    stmt = stmt.order_by(QueueTicket.slot_time.asc(), QueueTicket.id.asc())
    return list(db.scalars(stmt).all())


def transition_ticket(
    db: Session,
    ticket_code: str,
    target_status: str | TicketStatus,
    *,
    now: datetime | None = None,
) -> QueueTicket:
    """
    Növbə biletinin statusunu vəziyyət maşını qaydalarına uyğun dəyişir.
    Qadağan olunmuş keçidlər (məs: COMPLETED -> WASHING) InvalidTransitionError atır.
    """
    current_time = now or now_baku()
    with _BOOKING_LOCK:
        ticket = get_ticket_by_code(db, ticket_code)
        old_status = ticket.status
        new_status = validate_transition(old_status, target_status)

        if new_status == TicketStatus.WASHING:
            acquire_bay_write_lock(db, ticket.bay_id)
            already_washing = db.scalar(
                select(QueueTicket).where(
                    QueueTicket.bay_id == ticket.bay_id,
                    QueueTicket.status == TicketStatus.WASHING,
                    QueueTicket.id != ticket.id,
                )
            )
            if already_washing is not None:
                raise SlotConflictError(
                    f"Bu boksa artıq başqa maşın yuyulur ({already_washing.ticket_code}). "
                    "Əvvəlcə cari yumanı tamamlayın."
                )
            ticket.started_at = current_time

        if new_status == TicketStatus.COMPLETED:
            ticket.completed_at = current_time

        ticket.status = new_status.value
        ticket.updated_at = current_time

        record_audit_event(
            db,
            event_type="ticket_transitioned",
            entity_type="queue_ticket",
            entity_id=ticket.ticket_code,
            details={
                "from_status": old_status,
                "to_status": new_status.value,
                "bay_id": ticket.bay_id,
            },
            commit=False,
        )
        db.commit()
        db.refresh(ticket)
        return ticket


def _remaining_wash_minutes(ticket: QueueTicket, now: datetime) -> int:
    """Hazırda yuyulan maşının qalan dəqiqəsini hesablayır."""
    start_ref = ticket.started_at or ticket.slot_time
    elapsed = int((now - start_ref).total_seconds() // 60)
    if elapsed < 0:
        elapsed = 0
    remaining = ticket.duration_minutes - elapsed
    # Maşın hələ WASHING statusundadırsa minimum 1 dəqiqə qalmış sayılır
    return max(1, min(ticket.duration_minutes, remaining))


def calculate_wait_minutes(db: Session, carwash_id: int, *, now: datetime | None = None) -> int:
    """
    Aktiv yuyulan (WASHING) və gözləyən (WAITING) maşınların xidmət müddətlərinə,
    həmçinin sahibkarın əlavə etdiyi canlı növbə sayına görə yeni gələn maşın üçün
    təxmini gözləmə müddətini (dəqiqə ilə) hesablayır.
    """
    snapshot = get_carwash_queue_snapshot(db, carwash_id, now=now, run_no_show_check=False)
    return snapshot.dynamic_wait_minutes


def get_carwash_queue_snapshot(
    db: Session,
    carwash_id: int,
    *,
    now: datetime | None = None,
    run_no_show_check: bool = True,
) -> QueueSnapshotOut:
    """Avtoyumanın canlı boks sxemini, növbə sayını və dinamik gözləmə vaxtını hesablayır."""
    current_time = now or now_baku()
    cw = get_carwash(db, carwash_id)

    if run_no_show_check:
        process_no_shows(db, carwash_id=carwash_id, now=current_time, commit=True)

    active_bays = get_active_bays(db, carwash_id)
    active_tickets = list_carwash_tickets(db, carwash_id, include_history=False)

    washing_tickets = [t for t in active_tickets if t.status == TicketStatus.WASHING]
    waiting_tickets = [t for t in active_tickets if t.status == TicketStatus.WAITING]

    bay_loads: dict[int, int] = {bay.id: 0 for bay in active_bays}
    washing_by_bay: dict[int, QueueTicket] = {}
    waiting_by_bay: dict[int, list[QueueTicket]] = {bay.id: [] for bay in active_bays}

    for ticket in washing_tickets:
        washing_by_bay[ticket.bay_id] = ticket
        if ticket.bay_id in bay_loads:
            bay_loads[ticket.bay_id] += _remaining_wash_minutes(ticket, current_time)

    for ticket in waiting_tickets:
        if ticket.bay_id in waiting_by_bay:
            waiting_by_bay[ticket.bay_id].append(ticket)
            bay_loads[ticket.bay_id] += ticket.duration_minutes
        elif bay_loads:
            # Deaktiv edilmiş köhnə boksa bağlı bilet varsa ən az yüklü boksa böl
            min_bay_id = min(bay_loads, key=lambda bid: bay_loads[bid])
            bay_loads[min_bay_id] += ticket.duration_minutes

    # Sahibkarın +/- ilə əlavə etdiyi canlı yerində növbəni ən az yüklü bokslara payla
    if cw.manual_queue_count > 0 and bay_loads:
        avg_minutes = get_average_service_minutes(db, carwash_id)
        for _ in range(cw.manual_queue_count):
            min_bay_id = min(bay_loads, key=lambda bid: bay_loads[bid])
            bay_loads[min_bay_id] += avg_minutes

    bay_views: list[BayLiveStatusOut] = []
    for bay in active_bays:
        w_ticket = washing_by_bay.get(bay.id)
        q_list = waiting_by_bay.get(bay.id, [])

        if w_ticket is not None:
            visual_state = "WASHING"
            visual_label = "Maşın yuyulur"
            current_code = w_ticket.ticket_code
            current_plate = w_ticket.plate_number
            current_vehicle = w_ticket.vehicle_type
        elif q_list:
            visual_state = "RESERVED"
            visual_label = "Rezerv edilib"
            current_code = q_list[0].ticket_code
            current_plate = q_list[0].plate_number
            current_vehicle = q_list[0].vehicle_type
        else:
            visual_state = "FREE"
            visual_label = "Boş"
            current_code = None
            current_plate = None
            current_vehicle = None

        bay_views.append(
            BayLiveStatusOut(
                bay_id=bay.id,
                bay_number=bay.bay_number,
                label=bay.label,
                visual_state=visual_state,
                visual_label=visual_label,
                current_ticket_code=current_code,
                current_plate=current_plate,
                current_vehicle=current_vehicle,
                waiting_count=len(q_list),
                remaining_minutes=bay_loads.get(bay.id, 0),
            )
        )

    dynamic_wait = min(bay_loads.values()) if bay_loads else 0
    effective_wait = (
        cw.manual_free_minutes
        if (cw.manual_free_minutes is not None and cw.manual_free_minutes > 0)
        else dynamic_wait
    )
    total_queue = len(waiting_tickets) + cw.manual_queue_count

    return QueueSnapshotOut(
        carwash_id=carwash_id,
        washing_count=len(washing_tickets),
        waiting_count=len(waiting_tickets),
        manual_queue_count=cw.manual_queue_count,
        total_queue_count=total_queue,
        dynamic_wait_minutes=dynamic_wait,
        effective_wait_minutes=effective_wait,
        bays=bay_views,
    )


def build_suggested_slots(now: datetime | None = None, count: int = 8) -> list[datetime]:
    """İstifadəçiyə növbə seçimi üçün növbəti təmiz 15 dəqiqəlik slotları hazırlayır."""
    current = (now or now_baku()).replace(second=0, microsecond=0)
    remainder = current.minute % 15
    first = current if remainder == 0 else current + timedelta(minutes=(15 - remainder))
    return [first + timedelta(minutes=15 * i) for i in range(count)]


__all__ = [
    "BookingValidationError",
    "InvalidTransitionError",
    "SlotConflictError",
    "TicketNotFoundError",
    "book_ticket",
    "build_suggested_slots",
    "calculate_wait_minutes",
    "get_carwash_queue_snapshot",
    "get_ticket_by_code",
    "list_carwash_tickets",
    "process_no_shows",
    "transition_ticket",
]
