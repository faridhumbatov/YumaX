"""Pytest konfiqurasiyası: hər test üçün təcrid olunmuş real SQLite bazası və FastAPI client."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, create_db_engine, get_db
from app.main import create_app
from app.modules.carwashes.models import Bay, CarWash, ServiceOption, WorkStatus
from app.seed import seed_database


@pytest.fixture()
def db_factory(tmp_path: Path):
    """Hər test üçün ayrı SQLite faylı və SessionLocal yaradır (paralel testlər üçün)."""
    db_file = tmp_path / "test_yumax.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    test_engine = create_db_engine(db_url)
    Base.metadata.create_all(bind=test_engine)
    session_maker = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine, expire_on_commit=False
    )
    yield session_maker
    test_engine.dispose()


@pytest.fixture()
def db(db_factory) -> Generator[Session, None, None]:
    session = db_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def seeded_db(db: Session) -> Session:
    seed_database(db)
    return db


@pytest.fixture()
def sample_carwash(db: Session) -> CarWash:
    """Testlər üçün 2 bokslu və 3 tarifli təmiz avtoyuma yaradır."""
    cw = CarWash(
        name="Test Yasamal Yuma",
        district="Yasamal",
        address="Şərifzadə 10",
        phone="+994501112233",
        whatsapp="994501112233",
        status=WorkStatus.OPEN,
        manual_queue_count=0,
        open_hours="09:00 - 22:00",
        notes="Test avtoyuma",
    )
    db.add(cw)
    db.flush()

    db.add_all(
        [
            Bay(carwash_id=cw.id, bay_number=1, label="Boks 1", is_active=True),
            Bay(carwash_id=cw.id, bay_number=2, label="Boks 2", is_active=True),
        ]
    )
    db.add_all(
        [
            ServiceOption(
                carwash_id=cw.id,
                vehicle_type="Sedan",
                service_name="Standart Yuma",
                duration_minutes=25,
                price_azn=12,
            ),
            ServiceOption(
                carwash_id=cw.id,
                vehicle_type="SUV",
                service_name="SUV Yuma",
                duration_minutes=35,
                price_azn=18,
            ),
            ServiceOption(
                carwash_id=cw.id,
                vehicle_type="Mikroavtobus",
                service_name="Mikroavtobus Yuma",
                duration_minutes=45,
                price_azn=25,
            ),
        ]
    )
    db.commit()
    db.refresh(cw)
    return cw


@pytest.fixture()
def client(db_factory) -> Generator[TestClient, None, None]:
    """Seed olunmuş test bazası ilə işləyən FastAPI TestClient."""
    seed_session = db_factory()
    seed_database(seed_session)
    seed_session.close()

    test_app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = db_factory()
        try:
            yield session
        finally:
            session.close()

    test_app.dependency_overrides[get_db] = override_get_db
    with TestClient(test_app) as test_client:
        yield test_client
    test_app.dependency_overrides.clear()
