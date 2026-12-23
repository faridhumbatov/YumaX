"""
queue modulunun açıq interfeysi.
reviews_audit və web_router yalnız bu interfeys üzərindən növbə məlumatlarına çatır.
"""

from app.modules.queue.models import QueueTicket
from app.modules.queue.service import (
    BookingValidationError,
    InvalidTransitionError,
    SlotConflictError,
    TicketNotFoundError,
    book_ticket,
    build_suggested_slots,
    calculate_wait_minutes,
    get_carwash_queue_snapshot,
    get_ticket_by_code,
    list_carwash_tickets,
    process_no_shows,
    transition_ticket,
)
from app.modules.queue.state_machine import TicketStatus

__all__ = [
    "BookingValidationError",
    "InvalidTransitionError",
    "QueueTicket",
    "SlotConflictError",
    "TicketNotFoundError",
    "TicketStatus",
    "book_ticket",
    "build_suggested_slots",
    "calculate_wait_minutes",
    "get_carwash_queue_snapshot",
    "get_ticket_by_code",
    "list_carwash_tickets",
    "process_no_shows",
    "transition_ticket",
]
