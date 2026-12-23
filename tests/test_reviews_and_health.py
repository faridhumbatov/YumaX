"""Təsdiqlənmiş rəylər (yalnız COMPLETED bilet), /health və JSON loglama testləri."""

import json
import logging
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.carwashes.models import CarWash
from app.modules.queue.schemas import TicketCreate
from app.modules.queue.service import book_ticket, transition_ticket
from app.modules.queue.state_machine import TicketStatus
from app.modules.reviews_audit.logging_config import JsonLogFormatter
from app.modules.reviews_audit.schemas import ReviewCreate
from app.modules.reviews_audit.service import (
    ReviewRuleError,
    create_review,
    get_carwash_rating_stats,
)


def _book_sample(db: Session, cw: CarWash, slot: datetime):
    return book_ticket(
        db,
        TicketCreate(
            carwash_id=cw.id,
            bay_id=cw.bays[0].id,
            service_option_id=cw.services[0].id,
            driver_name="Fərid",
            driver_phone="+994501112233",
            plate_number="90-FH-001",
            slot_time=slot,
        ),
        now=slot,
    )


def test_review_blocked_for_non_completed_tickets(db: Session, sample_carwash: CarWash) -> None:
    t_wait = _book_sample(db, sample_carwash, datetime(2026, 12, 23, 10, 0))
    with pytest.raises(ReviewRuleError):
        create_review(db, ReviewCreate(ticket_code=t_wait.ticket_code, rating=5, comment="Tez"))

    transition_ticket(db, t_wait.ticket_code, TicketStatus.WASHING)
    with pytest.raises(ReviewRuleError):
        create_review(
            db, ReviewCreate(ticket_code=t_wait.ticket_code, rating=5, comment="Hələ yuyulur")
        )

    transition_ticket(db, t_wait.ticket_code, TicketStatus.CANCELLED)
    with pytest.raises(ReviewRuleError):
        create_review(
            db, ReviewCreate(ticket_code=t_wait.ticket_code, rating=1, comment="Ləğv edildi")
        )


def test_review_allowed_only_once_after_completed(db: Session, sample_carwash: CarWash) -> None:
    slot = datetime(2026, 12, 23, 11, 0)
    ticket = _book_sample(db, sample_carwash, slot)
    transition_ticket(db, ticket.ticket_code, TicketStatus.WASHING, now=slot)
    transition_ticket(db, ticket.ticket_code, TicketStatus.COMPLETED, now=slot)

    rev = create_review(
        db,
        ReviewCreate(ticket_code=ticket.ticket_code, rating=5, comment="Çox səliqəli yudular."),
    )
    assert rev.rating == 5
    assert rev.ticket_code == ticket.ticket_code

    stats = get_carwash_rating_stats(db, sample_carwash.id)
    assert stats.average_rating == 5.0
    assert stats.review_count == 1

    # Eyni tamamlanmış biletə ikinci rəy bloklanmalıdır
    with pytest.raises(ReviewRuleError):
        create_review(
            db,
            ReviewCreate(ticket_code=ticket.ticket_code, rating=1, comment="Saxta ikinci rəy"),
        )


def test_review_api_rejects_invalid_rating_and_unknown_ticket(client: TestClient) -> None:
    resp_invalid_stars = client.post(
        "/api/reviews",
        json={"ticket_code": "YX-111", "rating": 6, "comment": "Səhv ulduz"},
    )
    assert resp_invalid_stars.status_code == 422

    resp_zero_stars = client.post(
        "/api/reviews",
        json={"ticket_code": "YX-111", "rating": 0, "comment": "Sıfır ulduz"},
    )
    assert resp_zero_stars.status_code == 422

    resp_unknown = client.post(
        "/api/reviews",
        json={"ticket_code": "YX-9999", "rating": 5, "comment": "Mövcud olmayan bilet"},
    )
    assert resp_unknown.status_code == 400


def test_health_endpoint_checks_database(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["app"] == "YumaX"
    assert body["carwashes_count"] >= 5


def test_json_log_formatter_produces_valid_json() -> None:
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="yumax",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="ticket_created",
        args=(),
        exc_info=None,
    )
    record.extra_data = {"event": "ticket_created", "ticket_code": "YX-104"}
    formatted = formatter.format(record)
    parsed = json.loads(formatted)
    assert parsed["app"] == "YumaX"
    assert parsed["event"] == "ticket_created"
    assert parsed["ticket_code"] == "YX-104"
