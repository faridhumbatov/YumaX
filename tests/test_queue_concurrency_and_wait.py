"""Paralel ikiqat rezervasiya bloklanması, 15 dəq NO_SHOW və dinamik gözləmə vaxtı testləri."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.config import now_baku
from app.modules.carwashes.models import CarWash
from app.modules.queue.schemas import TicketCreate
from app.modules.queue.service import (
    SlotConflictError,
    book_ticket,
    calculate_wait_minutes,
    get_carwash_queue_snapshot,
    process_no_shows,
    transition_ticket,
)
from app.modules.queue.state_machine import TicketStatus


def test_concurrent_double_booking_same_bay_and_slot_blocked(
    db_factory, db: Session, sample_carwash: CarWash
) -> None:
    """
    Eyni boks və eyni vaxt slotuna 8 paralel sorğu göndərilir.
    Yalnız 1 sorğu uğurlu olmalı, qalan 7-si SlotConflictError almalıdır.
    """
    carwash_id = sample_carwash.id
    bay_id = sample_carwash.bays[0].id
    service_id = sample_carwash.services[0].id
    slot_time = datetime(2026, 12, 23, 18, 0)

    def attempt_booking(idx: int) -> str:
        local_session = db_factory()
        try:
            payload = TicketCreate(
                carwash_id=carwash_id,
                bay_id=bay_id,
                service_option_id=service_id,
                driver_name=f"Sürücü {idx}",
                driver_phone=f"+99450111000{idx}",
                plate_number=f"90-AA-10{idx}",
                slot_time=slot_time,
            )
            ticket = book_ticket(local_session, payload, now=slot_time)
            return f"OK:{ticket.ticket_code}"
        except SlotConflictError:
            return "CONFLICT"
        finally:
            local_session.close()

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(attempt_booking, range(8)))

    successes = [r for r in results if r.startswith("OK:")]
    conflicts = [r for r in results if r == "CONFLICT"]

    assert len(successes) == 1
    assert len(conflicts) == 7


def test_overlapping_slot_on_same_bay_rejected(db: Session, sample_carwash: CarWash) -> None:
    """Sedan 25 dəq (14:00-14:25) rezerv edilibsə, eyni boksa 14:15 bloklanmalıdır."""
    slot_1 = datetime(2026, 12, 23, 14, 0)
    slot_overlap = datetime(2026, 12, 23, 14, 15)
    slot_after = datetime(2026, 12, 23, 14, 25)

    p1 = TicketCreate(
        carwash_id=sample_carwash.id,
        bay_id=sample_carwash.bays[0].id,
        service_option_id=sample_carwash.services[0].id,  # 25 dəq
        driver_name="Hikmət",
        driver_phone="+994501234500",
        plate_number="10-HK-100",
        slot_time=slot_1,
    )
    book_ticket(db, p1, now=slot_1)

    p_overlap = TicketCreate(
        carwash_id=sample_carwash.id,
        bay_id=sample_carwash.bays[0].id,
        service_option_id=sample_carwash.services[0].id,
        driver_name="Digər Sürücü",
        driver_phone="+994509998877",
        plate_number="90-DG-200",
        slot_time=slot_overlap,
    )
    with pytest.raises(SlotConflictError):
        book_ticket(db, p_overlap, now=slot_1)

    # 14:25 tam bitişdən sonra olduğu üçün icazəli olmalıdır
    p_after = TicketCreate(
        carwash_id=sample_carwash.id,
        bay_id=sample_carwash.bays[0].id,
        service_option_id=sample_carwash.services[0].id,
        driver_name="Növbəti Sürücü",
        driver_phone="+994509998811",
        plate_number="90-NV-300",
        slot_time=slot_after,
    )
    t2 = book_ticket(db, p_after, now=slot_1)
    assert t2.status == TicketStatus.WAITING


def test_no_show_15_minute_auto_release_frees_bay(db: Session, sample_carwash: CarWash) -> None:
    """
    14 dəqiqə gecikmədə bilet hələ WAITING qalır.
    15 dəqiqə tamam olduqda avtomatik NO_SHOW olur və boks yeni maşın üçün boşalır.
    """
    slot = datetime(2026, 12, 23, 12, 0)
    payload = TicketCreate(
        carwash_id=sample_carwash.id,
        bay_id=sample_carwash.bays[0].id,
        service_option_id=sample_carwash.services[0].id,
        driver_name="Gecikən Sürücü",
        driver_phone="+994501112233",
        plate_number="77-GC-404",
        slot_time=slot,
    )
    ticket = book_ticket(db, payload, now=slot)

    # 14 dəqiqə sonra hələ NO_SHOW olmamalıdır
    released_early = process_no_shows(
        db, carwash_id=sample_carwash.id, now=slot + timedelta(minutes=14)
    )
    assert released_early == []

    # 15 dəqiqə sonra avtomatik NO_SHOW olur
    released = process_no_shows(db, carwash_id=sample_carwash.id, now=slot + timedelta(minutes=15))
    assert len(released) == 1
    assert released[0].ticket_code == ticket.ticket_code
    assert released[0].status == TicketStatus.NO_SHOW

    # Boks 1 artıq Yaşıl (FREE) görünməlidir
    snap = get_carwash_queue_snapshot(
        db, sample_carwash.id, now=slot + timedelta(minutes=15), run_no_show_check=False
    )
    bay1 = next(b for b in snap.bays if b.bay_id == sample_carwash.bays[0].id)
    assert bay1.visual_state == "FREE"

    # Yeni sürücü dərhal həmin boksu eyni vaxt/yeni vaxt üçün tuta bilir
    new_payload = TicketCreate(
        carwash_id=sample_carwash.id,
        bay_id=sample_carwash.bays[0].id,
        service_option_id=sample_carwash.services[0].id,
        driver_name="Yeni Sürücü",
        driver_phone="+994554443322",
        plate_number="90-YN-555",
        slot_time=slot + timedelta(minutes=15),
    )
    new_ticket = book_ticket(db, new_payload, now=slot + timedelta(minutes=15))
    assert new_ticket.status == TicketStatus.WAITING


def test_dynamic_wait_time_calculation(db: Session, sample_carwash: CarWash) -> None:
    """
    2 bokslu avtoyumada:
    - Boks 1: Sedan (25 dəq) 10 dəq əvvəl başlayıb (15 dəq qalıb) + WAITING SUV (35 dəq) = 50 dəq
    - Boks 2: SUV (35 dəq) 5 dəq əvvəl WASHING başlayıb -> 30 dəq qalıb
    Yeni gələn maşın ən tez boşalan boksu (Boks 2) gözləyir: 30 dəqiqə!
    """
    now = datetime(2026, 12, 23, 13, 30)

    # Boks 1: WASHING (25 dəq, 10 dəq əvvəl başlayıb -> 15 dəq qalır)
    t1 = book_ticket(
        db,
        TicketCreate(
            carwash_id=sample_carwash.id,
            bay_id=sample_carwash.bays[0].id,
            service_option_id=sample_carwash.services[0].id,  # Sedan 25 dəq
            driver_name="Sürücü A",
            driver_phone="+994501110001",
            plate_number="90-AA-001",
            slot_time=now - timedelta(minutes=10),
        ),
        now=now - timedelta(minutes=10),
    )
    transition_ticket(db, t1.ticket_code, TicketStatus.WASHING, now=now - timedelta(minutes=10))

    # Boks 1: WAITING SUV (35 dəq)
    book_ticket(
        db,
        TicketCreate(
            carwash_id=sample_carwash.id,
            bay_id=sample_carwash.bays[0].id,
            service_option_id=sample_carwash.services[1].id,  # SUV 35 dəq
            driver_name="Sürücü B",
            driver_phone="+994501110002",
            plate_number="90-AA-002",
            slot_time=now + timedelta(minutes=20),
        ),
        now=now,
    )

    # Boks 2: WASHING SUV (35 dəq, 5 dəq əvvəl başlayıb -> 30 dəq qalır)
    t3 = book_ticket(
        db,
        TicketCreate(
            carwash_id=sample_carwash.id,
            bay_id=sample_carwash.bays[1].id,
            service_option_id=sample_carwash.services[1].id,  # SUV 35 dəq
            driver_name="Sürücü C",
            driver_phone="+994501110003",
            plate_number="90-AA-003",
            slot_time=now - timedelta(minutes=5),
        ),
        now=now - timedelta(minutes=5),
    )
    transition_ticket(db, t3.ticket_code, TicketStatus.WASHING, now=now - timedelta(minutes=5))

    wait = calculate_wait_minutes(db, sample_carwash.id, now=now)
    assert wait == 30

    # Sahibkar 1 yerində canlı növbə əlavə etsə (orta müddət = (25+35+45)/3 = 35 dəq):
    # Boks 2 (30 + 35 = 65), Boks 1 (50) -> yeni minimum gözləmə = 50 dəq
    sample_carwash.manual_queue_count = 1
    db.commit()
    wait_with_walkin = calculate_wait_minutes(db, sample_carwash.id, now=now)
    assert wait_with_walkin == 50


def test_queue_api_endpoints_booking_conflict_and_transitions(client) -> None:
    cw = client.get("/api/carwashes/1").json()
    bay_id = cw["bays"][3]["id"]  # Boks 4 (boş)
    svc_id = cw["services"][0]["id"]
    slot = (now_baku() + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)

    payload = {
        "carwash_id": 1,
        "bay_id": bay_id,
        "service_option_id": svc_id,
        "driver_name": "Elnur Məmmədov",
        "driver_phone": "+994503332211",
        "plate_number": "90-EM-321",
        "slot_time": slot.isoformat(),
    }
    created = client.post("/api/queue/tickets", json=payload)
    assert created.status_code == 201
    code = created.json()["ticket_code"]

    # Eyni boks və slot ikinci dəfə 409 Conflict qaytarmalıdır
    dup = client.post("/api/queue/tickets", json=payload)
    assert dup.status_code == 409

    # GET bilet + snapshot
    fetched = client.get(f"/api/queue/tickets/{code}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "WAITING"

    snap = client.get("/api/queue/carwashes/1/snapshot")
    assert snap.status_code == 200
    assert snap.json()["carwash_id"] == 1

    # İcazəli keçidlər: WAITING -> WASHING -> COMPLETED
    t_wash = client.post(f"/api/queue/tickets/{code}/transition", json={"target_status": "WASHING"})
    assert t_wash.status_code == 200
    assert t_wash.json()["status"] == "WASHING"

    t_done = client.post(
        f"/api/queue/tickets/{code}/transition", json={"target_status": "COMPLETED"}
    )
    assert t_done.status_code == 200
    assert t_done.json()["status"] == "COMPLETED"

    # Qadağan olunmuş keçid: COMPLETED -> WASHING = 400
    t_bad = client.post(f"/api/queue/tickets/{code}/transition", json={"target_status": "WASHING"})
    assert t_bad.status_code == 400

    # NO_SHOW yoxlama endpoint-i
    sweep = client.post("/api/queue/process-no-shows", params={"carwash_id": 1})
    assert sweep.status_code == 200
    assert "released_count" in sweep.json()
