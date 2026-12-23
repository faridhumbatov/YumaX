# YumaX — Avtoyuma Növbə və Canlı Boks Rezervasiya Sistemi

**YumaX** — Azərbaycandakı avtoyumalar üçün real vaxtda canlı boks (peron) vəziyyətini göstərən, onlayn növbə tutmağa və sahibkarlara növbəni idarə etməyə imkan verən veb tətbiqidir.

Komanda: **Fərid, Rəsul, Hikmət** (Semestr Proqram Mühəndisliyi Layihəsi)

---

## Əsas İmkanlar

### Sürücülər üçün
- Avtoyumaların **ən az növbə**, **ən yüksək reytinq**, **ən tez boşalma**, **hazırda açıq olanlar** və **rayon/ünvan** üzrə filtrasiyası.
- **Canlı boks sxemi**:
  - **Yaşıl** = Boş (`FREE`)
  - **Qırmızı** = Maşın yuyulur (`WASHING`)
  - **Sarı** = Rezerv edilib (`RESERVED`)
- Birbaşa zəng (`tel:`) və WhatsApp (`https://wa.me/`) keçidləri.
- Maşın növü və xidmətə görə **avtomatik vaxt və qiymət hesablanması** (məs: Sedan 25 dəq / 12 AZN, SUV 35 dəq / 18 AZN, Mikroavtobus 45 dəq / 25 AZN).
- Unikal bilet kodu (`YX-101`, `YX-104` və s.) və yalnız **tamamlanmış (`COMPLETED`)** biletdən sonra 1–5 ulduzlu təsdiqlənmiş rəy.

### Avtoyuma sahibləri üçün (`/owner`)
- Məkan profili, əlaqə nömrəsi, WhatsApp linki və aktiv boks (peron) sayının idarəsi.
- Canlı növbə sayının **`+ / -`** düymələri və ya birbaşa rəqəm yazmaqla yenilənməsi.
- Təxmini boşalma vaxtının (dəqiqə/saat) və iş statusunun (**Açıq / Sıx / Müvəqqəti bağlı**) dəyişdirilməsi.
- Vəziyyət maşını qaydalarına uyğun bilet idarəsi (`WAITING` → `WASHING` → `COMPLETED`, `CANCELLED`, `NO_SHOW`) və 15 dəqiqə gecikən biletlərin avtomatik boşaldılması.

---

## Arxitektura (Modul Monolit)

Tətbiq Python üzərində **FastAPI + SQLAlchemy + Alembic + SQLite + Jinja2** ilə qurulub və `app/modules/` altında aydın açıq interfeyslərə (`interface.py`) malik 3 müstəqil moduldan ibarətdir:

1. `app/modules/carwashes` — avtoyumalar, bokslar, maşın növünə görə xidmət qiymət/müddətləri, əlaqə linkləri və iş statusu.
2. `app/modules/queue` — atomar boks + vaxt slotu rezervasiyası (paralel double-booking qoruması), ciddi vəziyyət maşını (`State Machine`), 15 dəqiqəlik `NO_SHOW` avtomatik boşalma və dinamik gözləmə vaxtının hesablanması.
3. `app/modules/reviews_audit` — yalnız `COMPLETED` biletə 1 dəfə icazə verilən təsdiqlənmiş reytinq/rəylər, strukturlu JSON loglar, audit jurnalı və `/health` (`SELECT 1`) yoxlaması.

---

## Tək Komanda ilə İşə Salma (Docker)

Bütün tətbiqi, Alembic miqrasiyasını və nümunə Azərbaycan avtoyumalarını (Yasamal, Nərimanov, Gənclik, Xırdalan, Səbail) tək komanda ilə işə salmaq üçün:

```bash
docker compose up --build
```

Tətbiq hazır olduqdan sonra:
- Sürücü interfeysi: `http://127.0.0.1:8000/`
- Sahibkar paneli: `http://127.0.0.1:8000/owner`
- Sağlamlıq yoxlaması: `http://127.0.0.1:8000/health`
- API sənədləri (Swagger): `http://127.0.0.1:8000/docs`

### Docker olmadan lokal işə salma

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements-dev.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

---

## Testlərin və Kod Yoxlamalarının İşə Salınması

```bash
# Lint və formatlama yoxlaması
ruff check app tests
ruff format --check app tests

# Bütün unit və inteqrasiya testləri + örtük (coverage) hesabatı
pytest --cov=app --cov-report=term-missing
```

---

## GitHub Əsas Budaq (Branch) Qorunması Qaydası

Layihədə kod keyfiyyətini qorumaq üçün `main` budağında aşağıdakı qoruma qaydaları tətbiq olunur:
- **`main` budağına birbaşa `push` qadağandır** — bütün dəyişikliklər ayrı feature/fix budağı açılaraq Pull Request (PR) vasitəsilə edilir.
- Hər PR üçün **ən azı 1 komanda üzvünün təsdiqi (1 approval)** tələb olunur.
- Merge üçün GitHub Actions CI pipeline-ının bütün yoxlamalarının **yaşıl (keçmiş)** olması məcburidir (`ruff`, `pytest` + coverage, `Semgrep`, Docker build + `Trivy`).
- PR açarkən `.github/pull_request_template.md` şablonu tam doldurulur.

---

## Layihə Sənədləri

- [Tələblər, User Story-lər və Given–When–Then ssenariləri](docs/requirements.md)
- [ADR 001 — Niyə Modul Monolit seçildi?](docs/adr/001-architecture.md)
- [ADR 002 — Niyə FastAPI + SQLite + Jinja2 seçildi?](docs/adr/002-tech-stack.md)
- [C4 Kontekst və Konteyner Diaqramları (Mermaid)](docs/c4-diagrams.md)
- [Təqdimat və Danışıq Mətni](presentation/danisiq_metni.md)
