"""queue modulunun REST API endpoint-ləri."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.carwashes.interface import CarWashNotFoundError
from app.modules.queue.schemas import (
    NoShowSweepOut,
    QueueSnapshotOut,
    TicketCreate,
    TicketOut,
    TicketTransitionRequest,
)
from app.modules.queue.service import (
    BookingValidationError,
    InvalidTransitionError,
    SlotConflictError,
    TicketNotFoundError,
    book_ticket,
    get_carwash_queue_snapshot,
    get_ticket_by_code,
    list_carwash_tickets,
    process_no_shows,
    transition_ticket,
)

router = APIRouter(prefix="/api/queue", tags=["queue"])


@router.post("/tickets", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def api_book_ticket(payload: TicketCreate, db: Session = Depends(get_db)) -> TicketOut:
    try:
        ticket = book_ticket(db, payload)
    except BookingValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SlotConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return TicketOut.model_validate(ticket)


@router.get("/tickets/{ticket_code}", response_model=TicketOut)
def api_get_ticket(ticket_code: str, db: Session = Depends(get_db)) -> TicketOut:
    try:
        ticket = get_ticket_by_code(db, ticket_code)
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return TicketOut.model_validate(ticket)


@router.post("/tickets/{ticket_code}/transition", response_model=TicketOut)
def api_transition_ticket(
    ticket_code: str,
    payload: TicketTransitionRequest,
    db: Session = Depends(get_db),
) -> TicketOut:
    try:
        ticket = transition_ticket(db, ticket_code, payload.target_status)
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SlotConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return TicketOut.model_validate(ticket)


@router.get("/carwashes/{carwash_id}/snapshot", response_model=QueueSnapshotOut)
def api_carwash_snapshot(carwash_id: int, db: Session = Depends(get_db)) -> QueueSnapshotOut:
    try:
        return get_carwash_queue_snapshot(db, carwash_id)
    except CarWashNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/carwashes/{carwash_id}/tickets", response_model=list[TicketOut])
def api_carwash_tickets(
    carwash_id: int,
    include_history: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> list[TicketOut]:
    tickets = list_carwash_tickets(db, carwash_id, include_history=include_history)
    return [TicketOut.model_validate(t) for t in tickets]


@router.post("/process-no-shows", response_model=NoShowSweepOut)
def api_process_no_shows(
    carwash_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> NoShowSweepOut:
    released = process_no_shows(db, carwash_id=carwash_id)
    return NoShowSweepOut(
        released_count=len(released),
        released_ticket_codes=[t.ticket_code for t in released],
    )
