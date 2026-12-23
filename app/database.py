"""Verilənlər bazası bağlantısı və SQLite paralellik (WAL + busy_timeout) tənzimləmələri."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    """Bütün SQLAlchemy modelləri üçün əsas sinif."""


def _configure_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
    """SQLite üçün xarici açarları, WAL rejimini və kilid gözləmə vaxtını aktivləşdirir."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
    except Exception:
        # Yaddaşdaxili (:memory:) bazada WAL rejimi dəstəklənməyə bilər
        pass
    cursor.close()


def create_db_engine(database_url: str = DATABASE_URL) -> Engine:
    """Verilmiş URL üçün SQLAlchemy engine yaradır."""
    connect_args: dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 10

    eng = create_engine(database_url, connect_args=connect_args, future=True)
    if database_url.startswith("sqlite"):
        event.listen(eng, "connect", _configure_sqlite_pragma)
    return eng


engine = create_db_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: hər sorğu üçün DB sessiyası açır və sonda bağlayır."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
