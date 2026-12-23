"""Tətbiq konfiqurasiyası və ümumi vaxt köməkçiləri."""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

APP_NAME = "YumaX"
APP_VERSION = "1.0.0"

# Bakı vaxtı (UTC+4) - SQLite-da bütün vaxtlar ardıcıl naive Bakı vaxtı ilə saxlanır
BAKU_TZ = timezone(timedelta(hours=4))

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'yumax.db').as_posix()}")

# 15 dəqiqədən çox gecikən müştəri üçün NO_SHOW qaydası
NO_SHOW_GRACE_MINUTES = 15


def now_baku() -> datetime:
    """Bakı yerli vaxtını (timezone-naive) qaytarır."""
    return datetime.now(BAKU_TZ).replace(tzinfo=None, microsecond=0)
