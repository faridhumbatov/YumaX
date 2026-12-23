"""
reviews_audit modulunun açıq interfeysi.
"""

from app.modules.reviews_audit.audit import record_audit_event
from app.modules.reviews_audit.logging_config import configure_json_logging, log_json_event
from app.modules.reviews_audit.models import AuditLog, Review
from app.modules.reviews_audit.service import (
    ReviewRuleError,
    check_health,
    create_review,
    get_all_rating_stats,
    get_carwash_rating_stats,
    get_review_by_ticket_id,
    list_recent_audit_logs,
    list_reviews_for_carwash,
)

__all__ = [
    "AuditLog",
    "Review",
    "ReviewRuleError",
    "check_health",
    "configure_json_logging",
    "create_review",
    "get_all_rating_stats",
    "get_carwash_rating_stats",
    "get_review_by_ticket_id",
    "list_recent_audit_logs",
    "list_reviews_for_carwash",
    "log_json_event",
    "record_audit_event",
]
