"""carwashes modulunun REST API endpoint-ləri."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.carwashes.schemas import CarWashOut, CarWashProfileUpdate, QuickQueueUpdate
from app.modules.carwashes.service import (
    CarWashNotFoundError,
    get_carwash,
    list_carwashes,
    update_carwash_profile,
    update_quick_queue,
)

router = APIRouter(prefix="/api/carwashes", tags=["carwashes"])


@router.get("", response_model=list[CarWashOut])
def api_list_carwashes(
    district: str | None = Query(default=None),
    q: str | None = Query(default=None),
    only_open: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[CarWashOut]:
    items = list_carwashes(db, district=district, query=q, only_open=only_open)
    return [CarWashOut.model_validate(item) for item in items]


@router.get("/{carwash_id}", response_model=CarWashOut)
def api_get_carwash(carwash_id: int, db: Session = Depends(get_db)) -> CarWashOut:
    try:
        cw = get_carwash(db, carwash_id)
    except CarWashNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return CarWashOut.model_validate(cw)


@router.put("/{carwash_id}/profile", response_model=CarWashOut)
def api_update_profile(
    carwash_id: int, payload: CarWashProfileUpdate, db: Session = Depends(get_db)
) -> CarWashOut:
    try:
        cw = update_carwash_profile(db, carwash_id, payload)
    except CarWashNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CarWashOut.model_validate(cw)


@router.patch("/{carwash_id}/queue-controls", response_model=CarWashOut)
def api_quick_queue(
    carwash_id: int, payload: QuickQueueUpdate, db: Session = Depends(get_db)
) -> CarWashOut:
    try:
        cw = update_quick_queue(db, carwash_id, payload)
    except CarWashNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return CarWashOut.model_validate(cw)
