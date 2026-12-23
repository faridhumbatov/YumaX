"""queue vəziyyət maşınının (State Machine) icazəli və qadağan olunmuş keçid testləri."""

from datetime import datetime

import pytest
from sqlalchemy.orm import Session

from app.modules.carwashes.models import CarWash
from app.modules.queue.schemas import TicketCreate
from app.modules.queue.service import (
    InvalidTransitionError,
    SlotConflictError,
    book_ticket,
    transition_ticket,
)
from app.modules.queue.state_machine import TicketStatus, validate_transition


def _make_ticket(
    db: Session, cw: CarWash, slot: datetime, bay_idx: int = 0, now: datetime | None = None
):
    payload = TicketCreate(
        carwash_id=cw.id,
        bay_id=cw.bays[bay_idx].id,
        service_option_id=cw.services[0].id,
        driver_name="Rəsul Əliyev",
        driver_phone="+994501234567",
        plate_number="90-RA-101",
        slot_time=slot,
    )
    return book_ticket(db, payload, now=now or slot)


@pytest.mark.parametrize(
    ("start", "target"),
    [
        (TicketStatus.WAITING, TicketStatus.WASHING),
        (TicketStatus.WAITING, TicketStatus.CANCELLED),
        (TicketStatus.WAITING, TicketStatus.NO_SHOW),
        (TicketStatus.WASHING, TicketStatus.COMPLETED),
        (TicketStatus.WASHING, TicketStatus.CANCELLED),
    ],
)
def test_allowed_state_transitions_unit(start: TicketStatus, target: TicketStatus) -> None:
    assert validate_transition(start, target) == target


@pytest.mark.parametrize(
    ("start", "target"),
    [
        (TicketStatus.COMPLETED, TicketStatus.WASHING),
        (TicketStatus.COMPLETED, TicketStatus.WAITING),
        (TicketStatus.COMPLETED, TicketStatus.CANCELLED),
        (TicketStatus.COMPLETED, TicketStatus.NO_SHOW),
        (TicketStatus.CANCELLED, TicketStatus.WASHING),
        (TicketStatus.CANCELLED, TicketStatus.WAITING),
        (TicketStatus.CANCELLED, TicketStatus.COMPLETED),
        (TicketStatus.NO_SHOW, TicketStatus.WASHING),
        (TicketStatus.NO_SHOW, TicketStatus.COMPLETED),
        (TicketStatus.WAITING, TicketStatus.COMPLETED),
        (TicketStatus.WASHING, TicketStatus.WAITING),
        (TicketStatus.WASHING, TicketStatus.NO_SHOW),
    ],
)
def test_forbidden_state_transitions_unit(start: TicketStatus, target: TicketStatus) -> None:
    with pytest.raises(InvalidTransitionError):
        validate_transition(start, target)


def test_full_happy_path_waiting_to_washing_to_completed(
    db: Session, sample_carwash: CarWash
) -> None:
    base_time = datetime(2026, 12, 23, 14, 0)
    ticket = _make_ticket(db, sample_carwash, base_time)
    assert ticket.status == TicketStatus.WAITING
    assert ticket.ticket_code.startswith("YX-")

    washing = transition_ticket(db, ticket.ticket_code, TicketStatus.WASHING, now=base_time)
    assert washing.status == TicketStatus.WASHING
    assert washing.started_at == base_time

    done = transition_ticket(db, ticket.ticket_code, TicketStatus.COMPLETED, now=base_time)
    assert done.status == TicketStatus.COMPLETED
    assert done.completed_at == base_time

    # COMPLETED statuslu bilet yenidən WASHING ola bilməz
    with pytest.raises(InvalidTransitionError):
        transition_ticket(db, ticket.ticket_code, TicketStatus.WASHING, now=base_time)


def test_cancelled_ticket_cannot_reenter_washing(db: Session, sample_carwash: CarWash) -> None:
    base_time = datetime(2026, 12, 23, 15, 0)
    ticket = _make_ticket(db, sample_carwash, base_time)

    cancelled = transition_ticket(db, ticket.ticket_code, TicketStatus.CANCELLED, now=base_time)
    assert cancelled.status == TicketStatus.CANCELLED

    with pytest.raises(InvalidTransitionError):
        transition_ticket(db, ticket.ticket_code, TicketStatus.WASHING, now=base_time)


def test_same_bay_cannot_wash_two_cars_simultaneously(db: Session, sample_carwash: CarWash) -> None:
    t1_time = datetime(2026, 12, 23, 16, 0)
    t2_time = datetime(2026, 12, 23, 16, 30)

    t1 = _make_ticket(db, sample_carwash, t1_time, bay_idx=0, now=t1_time)
    t2 = _make_ticket(db, sample_carwash, t2_time, bay_idx=0, now=t1_time)

    transition_ticket(db, t1.ticket_code, TicketStatus.WASHING, now=t1_time)

    with pytest.raises(SlotConflictError):
        transition_ticket(db, t2.ticket_code, TicketStatus.WASHING, now=t1_time)
