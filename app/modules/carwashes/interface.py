"""
carwashes modulunun açıq interfeysi.
Digər modullar (queue, reviews_audit) yalnız bu fayl vasitəsilə carwashes məlumatlarına çatır.
"""

from sqlalchemy.orm import Session

from app.modules.carwashes.models import Bay, CarWash, ServiceOption, WorkStatus
from app.modules.carwashes.service import (
    CarWashNotFoundError,
    acquire_bay_write_lock,
    get_active_bays,
    get_average_service_minutes,
    get_bay_for_carwash,
    get_carwash,
    get_service_for_carwash,
    list_carwashes,
    list_districts,
)

__all__ = [
    "Bay",
    "CarWash",
    "CarWashNotFoundError",
    "ServiceOption",
    "WorkStatus",
    "acquire_bay_write_lock",
    "get_active_bays",
    "get_average_service_minutes",
    "get_bay_for_carwash",
    "get_carwash",
    "get_service_for_carwash",
    "list_carwashes",
    "list_districts",
    "ensure_carwash_accepts_bookings",
]


def ensure_carwash_accepts_bookings(db: Session, carwash_id: int) -> CarWash:
    """Avtoyumanın mövcud olduğunu və müvəqqəti bağlı olmadığını yoxlayır."""
    cw = get_carwash(db, carwash_id)
    if cw.status == WorkStatus.CLOSED:
        raise ValueError("Bu avtoyuma hazırda müvəqqəti bağlıdır, növbə tutmaq mümkün deyil.")
    return cw
