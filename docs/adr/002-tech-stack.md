# ADR 002: FastAPI + SQLAlchemy/Alembic + SQLite + Jinja2 Texnologiya Seçimi

- **Status:** Qəbul edilib
- **Tarix:** 2026-12-23
- **Müəlliflər:** Fərid, Rəsul, Hikmət

## Kontekst

YumaX həm brauzerdən istifadə olunan veb interfeysə (sürücülər və avtoyuma sahibləri üçün), həm də sənədləşdirilmiş REST API-yə (`/api/...`, `/health`) ehtiyac duyur. Tətbiq istənilən kompüterdə və ya Docker konteynerində əlavə quraşdırma olmadan tək komanda ilə işə düşməlidir.

## Qərar

Aşağıdakı texnologiya yığını seçildi:
- **Backend çərçivəsi:** FastAPI + Uvicorn (Python 3.12+)
- **ORM və Miqrasiya:** SQLAlchemy 2.x + Alembic
- **Verilənlər bazası:** SQLite (WAL rejimi + `PRAGMA foreign_keys=ON` + `busy_timeout=5000`)
- **Frontend:** Server-tərəfli Jinja2 şablonları + təmiz CSS + minimal vanilla JavaScript

## Əsaslandırma

1. **FastAPI + Pydantic:** Avtomatik giriş yoxlaması (məs: 1–5 ulduz aralığı, boş nömrə nişanı qoruması) və hazır `/docs` (OpenAPI/Swagger) səhifəsi verir.
2. **SQLite + WAL + Partial Unique Index:** Ayrı PostgreSQL konteyneri tələb etmədən ACID tranzaksiyalarını, xarici açarları və `uq_active_bay_slot` kimi partial unique indeksləri dəstəkləyir. SQLAlchemy 2.x + Alembic istifadə olunduğu üçün gələcəkdə `DATABASE_URL` dəyişməklə PostgreSQL-ə keçid çox asandır.
3. **Jinja2 + Minimal JS:** React/Next.js kimi ayrıca Node.js build boru kəməri və böyük `node_modules` əlavə etmədən sürətli, yüngül və hər bir sətri komanda tərəfindən asanlıqla izah edilə bilən interfeys qurmağa imkan verir.

## Nəticələr

- **Müsbət:** Docker imici kiçik qalır, CI boru kəməri saniyələr içində bitir, kod sadə və oxunaqlıdır.
- **Mənfi / Məhdudiyyət:** SQLite çox yüksək paralel yazma yükündə (məsələn, saniyədə yüzlərlə eyni anda rezervasiya) tək yazıcı (single-writer) məhdudiyyətinə malikdir. Real istehsalatda trafik artdıqda yalnız `DATABASE_URL` PostgreSQL-ə yönləndirilərək bu limit aradan qaldırıla bilər.
