"""YumaX FastAPI əsas giriş nöqtəsi."""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles

from app.config import APP_NAME, APP_VERSION
from app.database import Base, SessionLocal, engine
from app.modules.carwashes.router import router as carwashes_router
from app.modules.queue.router import router as queue_router
from app.modules.reviews_audit.interface import configure_json_logging, log_json_event
from app.modules.reviews_audit.router import router as reviews_audit_router
from app.seed import seed_database
from app.web_router import router as web_router

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Tətbiq açıldıqda JSON loglamanı qoşur, cədvəlləri yoxlayır və bazanı seed edir."""
    configure_json_logging()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seeded = seed_database(db)
        log_json_event("app_started", version=APP_VERSION, seeded=seeded)
    finally:
        db.close()
    yield
    log_json_event("app_stopped", version=APP_VERSION)


def create_app() -> FastAPI:
    """FastAPI tətbiq obyektini qurur və bütün modul marşrutlarını birləşdirir."""
    application = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description="Azərbaycanda avtoyuma növbəsi və canlı boks rezervasiya sistemi.",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def structured_request_logger(request: Request, call_next) -> Response:
        start = time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        if not request.url.path.startswith("/static"):
            log_json_event(
                "http_request",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
            )
        return response

    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    application.include_router(reviews_audit_router)
    application.include_router(carwashes_router)
    application.include_router(queue_router)
    application.include_router(web_router)

    return application


app = create_app()
