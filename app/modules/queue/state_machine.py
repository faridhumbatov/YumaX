"""
Növbə biletləri üçün ciddi vəziyyət maşını (State Machine).

İcazəli keçidlər:
  WAITING   -> WASHING, CANCELLED, NO_SHOW
  WASHING   -> COMPLETED, CANCELLED
  COMPLETED -> (son vəziyyət, keçid yoxdur)
  CANCELLED -> (son vəziyyət, keçid yoxdur)
  NO_SHOW   -> (son vəziyyət, keçid yoxdur)
"""

from enum import StrEnum


class TicketStatus(StrEnum):
    WAITING = "WAITING"
    WASHING = "WASHING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"


ACTIVE_STATUSES: frozenset[TicketStatus] = frozenset({TicketStatus.WAITING, TicketStatus.WASHING})

TERMINAL_STATUSES: frozenset[TicketStatus] = frozenset(
    {TicketStatus.COMPLETED, TicketStatus.CANCELLED, TicketStatus.NO_SHOW}
)

ALLOWED_TRANSITIONS: dict[TicketStatus, frozenset[TicketStatus]] = {
    TicketStatus.WAITING: frozenset(
        {TicketStatus.WASHING, TicketStatus.CANCELLED, TicketStatus.NO_SHOW}
    ),
    TicketStatus.WASHING: frozenset({TicketStatus.COMPLETED, TicketStatus.CANCELLED}),
    TicketStatus.COMPLETED: frozenset(),
    TicketStatus.CANCELLED: frozenset(),
    TicketStatus.NO_SHOW: frozenset(),
}

TICKET_STATUS_LABELS: dict[str, str] = {
    TicketStatus.WAITING: "Gözləyir",
    TicketStatus.WASHING: "Yuyulur",
    TicketStatus.COMPLETED: "Tamamlandı",
    TicketStatus.CANCELLED: "Ləğv edilib",
    TicketStatus.NO_SHOW: "Gəlmədi (No-Show)",
}


class InvalidTransitionError(ValueError):
    """Qadağan olunmuş status keçidi cəhdində atılan xəta."""

    def __init__(self, current_status: str, target_status: str) -> None:
        self.current_status = current_status
        self.target_status = target_status
        super().__init__(
            f"Qadağan olunmuş status keçidi: {current_status} -> {target_status} icazəli deyil."
        )


def validate_transition(
    current_status: str | TicketStatus, target_status: str | TicketStatus
) -> TicketStatus:
    """Cari statusdan hədəf statusa keçidin icazəli olub-olmadığını yoxlayır."""
    try:
        current = TicketStatus(current_status)
        target = TicketStatus(target_status)
    except ValueError as exc:
        raise InvalidTransitionError(str(current_status), str(target_status)) from exc

    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(current.value, target.value)

    return target
