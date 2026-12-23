"""Audit hadisələrini həm DB-yə, həm də JSON log axınına yazan köməkçi."""

import json
from typing import Any

from sqlalchemy.orm import Session

from app.config import now_baku
from app.modules.reviews_audit.logging_config import log_json_event
from app.modules.reviews_audit.models import AuditLog


def record_audit_event(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Audit qeydini bazaya əlavə edir və strukturlu JSON log çıxarır."""
    payload = details or {}
    entry = AuditLog(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details_json=json.dumps(payload, ensure_ascii=False, default=str),
        created_at=now_baku(),
    )
    db.add(entry)
    if commit:
        db.commit()

    log_json_event(
        event_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        **payload,
    )
    return entry
