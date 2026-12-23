"""carwashes modulunun biznes məntiqi (CRUD, boks sayı və canlı növbə yenilənməsi)."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.config import now_baku
from app.modules.carwashes.models import Bay, CarWash, ServiceOption, WorkStatus
from app.modules.carwashes.schemas import CarWashProfileUpdate, QuickQueueUpdate


class CarWashNotFoundError(ValueError):
    """Avtoyuma tapılmadıqda atılan xəta."""


def list_carwashes(
    db: Session,
    *,
    district: str | None = None,
    query: str | None = None,
    only_open: bool = False,
) -> list[CarWash]:
    """Avtoyumaları filtr əsasında qaytarır."""
    stmt = (
        select(CarWash)
        .options(selectinload(CarWash.bays), selectinload(CarWash.services))
        .order_by(CarWash.id.asc())
    )

    if only_open:
        stmt = stmt.where(CarWash.status == WorkStatus.OPEN)

    if district and district.strip():
        stmt = stmt.where(CarWash.district.ilike(f"%{district.strip()}%"))

    carwashes = list(db.scalars(stmt).all())

    if query and query.strip():
        q = query.strip().lower()
        carwashes = [
            cw
            for cw in carwashes
            if q in cw.name.lower() or q in cw.district.lower() or q in cw.address.lower()
        ]

    return carwashes


def list_districts(db: Session) -> list[str]:
    """Bazada mövcud bütün unikal rayon adlarını qaytarır."""
    rows = db.scalars(select(CarWash.district).distinct().order_by(CarWash.district.asc())).all()
    return list(rows)


def get_carwash(db: Session, carwash_id: int) -> CarWash:
    """ID-yə görə avtoyumanı boksları və tarifləri ilə birlikdə tapır."""
    stmt = (
        select(CarWash)
        .options(selectinload(CarWash.bays), selectinload(CarWash.services))
        .where(CarWash.id == carwash_id)
    )
    cw = db.scalar(stmt)
    if cw is None:
        raise CarWashNotFoundError(f"Avtoyuma tapılmadı (id={carwash_id})")
    return cw


def sync_bay_count(db: Session, carwash: CarWash, target_count: int) -> None:
    """
    Sahibkar boks sayını dəyişdikdə yeni bokslar əlavə edir və ya artıq boksları
    deaktiv edir (keçmiş növbə biletlərinin tarixçəsini silmədən).
    """
    if target_count < 1 or target_count > 20:
        raise ValueError("Boks sayı 1 ilə 20 arasında olmalıdır.")

    existing = sorted(carwash.bays, key=lambda b: b.bay_number)
    by_number = {bay.bay_number: bay for bay in existing}

    for num in range(1, target_count + 1):
        if num in by_number:
            by_number[num].is_active = True
        else:
            new_bay = Bay(
                carwash_id=carwash.id,
                bay_number=num,
                label=f"Boks {num}",
                is_active=True,
                updated_at=now_baku(),
            )
            db.add(new_bay)

    for bay in existing:
        if bay.bay_number > target_count:
            bay.is_active = False

    db.flush()


def update_carwash_profile(db: Session, carwash_id: int, payload: CarWashProfileUpdate) -> CarWash:
    """Avtoyuma sahibinin profil, əlaqə, boks sayı və status yeniləməsi."""
    cw = get_carwash(db, carwash_id)
    cw.name = payload.name
    cw.district = payload.district
    cw.address = payload.address
    cw.phone = payload.phone
    cw.whatsapp = payload.whatsapp
    cw.status = payload.status.value
    cw.open_hours = payload.open_hours
    cw.notes = payload.notes

    if payload.manual_queue_count is not None:
        cw.manual_queue_count = max(0, payload.manual_queue_count)

    if payload.manual_free_minutes is not None:
        cw.manual_free_minutes = (
            payload.manual_free_minutes if payload.manual_free_minutes > 0 else None
        )

    if payload.bay_count is not None:
        sync_bay_count(db, cw, payload.bay_count)

    cw.updated_at = now_baku()
    db.commit()
    db.expire_all()
    return get_carwash(db, carwash_id)


def update_quick_queue(db: Session, carwash_id: int, payload: QuickQueueUpdate) -> CarWash:
    """Canlı növbə sayını (+/- və ya birbaşa rəqəm), boşalma vaxtını və statusu tez yeniləyir."""
    cw = get_carwash(db, carwash_id)

    if payload.delta is not None:
        cw.manual_queue_count = max(0, cw.manual_queue_count + payload.delta)
    elif payload.manual_queue_count is not None:
        cw.manual_queue_count = max(0, payload.manual_queue_count)

    if payload.manual_free_minutes is not None:
        cw.manual_free_minutes = (
            payload.manual_free_minutes if payload.manual_free_minutes > 0 else None
        )

    if payload.status is not None:
        cw.status = payload.status.value

    cw.updated_at = now_baku()
    db.commit()
    db.expire_all()
    return get_carwash(db, carwash_id)


def get_active_bays(db: Session, carwash_id: int) -> list[Bay]:
    """Avtoyumanın aktiv bokslarını nömrə sırası ilə qaytarır."""
    stmt = (
        select(Bay)
        .where(Bay.carwash_id == carwash_id, Bay.is_active.is_(True))
        .order_by(Bay.bay_number.asc())
    )
    return list(db.scalars(stmt).all())


def get_bay_for_carwash(db: Session, carwash_id: int, bay_id: int) -> Bay | None:
    """Verilmiş avtoyumaya aid aktiv boksu qaytarır."""
    return db.scalar(
        select(Bay).where(
            Bay.id == bay_id,
            Bay.carwash_id == carwash_id,
            Bay.is_active.is_(True),
        )
    )


def get_service_for_carwash(
    db: Session, carwash_id: int, service_option_id: int
) -> ServiceOption | None:
    """Verilmiş avtoyumaya aid xidmət tarifini qaytarır."""
    return db.scalar(
        select(ServiceOption).where(
            ServiceOption.id == service_option_id,
            ServiceOption.carwash_id == carwash_id,
        )
    )


def acquire_bay_write_lock(db: Session, bay_id: int) -> None:
    """
    SQLite-da paralel rezervasiya sorğularını ardıcıllaşdırmaq üçün
    boks sətrində dərhal yazı kilidi (write lock) götürür.
    """
    db.execute(update(Bay).where(Bay.id == bay_id).values(updated_at=now_baku()))


def get_average_service_minutes(db: Session, carwash_id: int) -> int:
    """Avtoyuma xidmətlərinin orta müddətini hesablayır (default 25 dəq)."""
    durations = list(
        db.scalars(
            select(ServiceOption.duration_minutes).where(ServiceOption.carwash_id == carwash_id)
        ).all()
    )
    if not durations:
        return 25
    return max(15, round(sum(durations) / len(durations)))
