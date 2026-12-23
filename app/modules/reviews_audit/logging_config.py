"""Strukturlu JSON formatında loglama konfiqurasiyası."""

import json
import logging
import sys
from typing import Any

from app.config import APP_NAME, now_baku


class JsonLogFormatter(logging.Formatter):
    """Hər log sətrini oxunaqlı və maşınla emal olunan JSON formatına çevirir."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": now_baku().isoformat(),
            "app": APP_NAME,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra_fields = getattr(record, "extra_data", None)
        if isinstance(extra_fields, dict):
            payload.update(extra_fields)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def configure_json_logging(level: int = logging.INFO) -> logging.Logger:
    """YumaX logger-ini strukturlu JSON handler ilə sazlayır."""
    logger = logging.getLogger("yumax")
    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)

    return logger


def log_json_event(event: str, *, level: int = logging.INFO, **details: Any) -> None:
    """Strukturlu JSON hadisə logu yazır."""
    logger = configure_json_logging()
    logger.log(level, event, extra={"extra_data": {"event": event, **details}})
