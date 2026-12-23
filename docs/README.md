# YumaX — Sənədlər İcmalı

Bu qovluqda **YumaX** (Azərbaycanda avtoyuma növbəsi və canlı boks rezervasiya veb tətbiqi) layihəsinin arxitektura, tələblər və dizayn qərarları sənədləşdirilib.

## Qovluq Mündəricatı

1. **[requirements.md](requirements.md)** — Qəbul meyarları ilə 8 istifadəçi hekayəsi (User Story) və `queue` vəziyyət maşını, paralellik, `NO_SHOW`, dinamik gözləmə vaxtı və reytinq qaydaları üçün Given–When–Then ssenariləri.
2. **[adr/001-architecture.md](adr/001-architecture.md)** — Mikroservis əvəzinə 3 modullu Modul Monolit (`carwashes`, `queue`, `reviews_audit`) seçiminin əsaslandırılması.
3. **[adr/002-tech-stack.md](adr/002-tech-stack.md)** — FastAPI + SQLAlchemy/Alembic + SQLite + Jinja2 texnologiya yığınının seçilmə səbəbləri.
4. **[c4-diagrams.md](c4-diagrams.md)** — Mermaid sintaksisi ilə C4 Kontekst (Level 1) və Konteyner (Level 2) diaqramları.

## Tək Komanda ilə İşə Salma və Testlər

```bash
# Docker ilə işə salma
docker compose up --build

# Testlər və örtük hesabatı
pytest --cov=app --cov-report=term-missing
```

## GitHub `main` Budaq Qorunması

`main` budağı qorunur: birbaşa `push` qadağandır, bütün dəyişikliklər Pull Request ilə göndərilir, minimum **1 komanda təsdiqi** və **yaşıl CI** (`ruff`, `pytest`, `Semgrep`, `Trivy`) tələb olunur.
