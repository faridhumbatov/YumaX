# YumaX — C4 Arxitektura Diaqramları

## 1. C4 Level 1 — Sistem Kontekst Diaqramı

Sistemin əsas istifadəçiləri (Sürücülər və Avtoyuma Sahibləri) və xarici əlaqə kanalları (Telefon / WhatsApp) ilə qarşılıqlı əlaqəsi:

```mermaid
flowchart LR
    driver["Sürücü (İstifadəçi)<br/>Avtoyuma axtarır, canlı boks görür,<br/>növbə tutur və rəy yazır"]
    owner["Avtoyuma Sahibi<br/>Profili, boks sayını, canlı növbəni<br/>və bilet statuslarını idarə edir"]

    yumax["YumaX Veb Tətbiqi<br/>(Modul Monolit)<br/>Canlı boks sxemi, atomar növbə,<br/>dinamik gözləmə vaxtı və reytinqlər"]

    comms["Telefon / WhatsApp<br/>(tel: və wa.me/ keçidləri)<br/>Birbaşa sürücü-sahib əlaqəsi"]

    driver -->|"HTTPS: Filtr, canlı boks,<br/>növbə tutma, rəy"| yumax
    owner -->|"HTTPS: Sahibkar paneli (/owner)<br/>status və bilet keçidləri"| yumax
    driver -.->|"Birbaşa zəng / mesaj"| comms
    comms -.->|"Əlaqə"| owner
```

---

## 2. C4 Level 2 — Konteyner və Modul Monolit Daxili Diaqramı

Tək Docker konteynerində işləyən FastAPI tətbiqinin daxili 3 modulu, şablon qatı və SQLite verilənlər bazası:

```mermaid
flowchart TB
    browser["İstifadəçi Brauzeri<br/>(Mobil / Desktop)<br/>HTML + Dark Mode CSS + Minimal JS"]

    subgraph container["Docker Konteyneri: YumaX App (Uvicorn + FastAPI)"]
        web["Web UI Router + Jinja2<br/>/, /carwashes/{id}, /tickets/{code}, /owner"]
        api["REST API Router<br/>/api/carwashes, /api/queue, /api/reviews, /health"]

        subgraph modules["Modul Monolit (app/modules/)"]
            m_cw["Modul 1: carwashes<br/>Avtoyumalar, bokslar, tariflər,<br/>sahibkar profili, canlı +/- növbə"]
            m_q["Modul 2: queue (Əsas Çətin Hissə)<br/>Atomar slot kilidi, State Machine,<br/>15 dəq NO_SHOW, dinamik gözləmə"]
            m_ra["Modul 3: reviews_audit<br/>Yalnız COMPLETED biletə 1 rəy,<br/>JSON loglama, AuditLog, /health"]
        end
    end

    db[("SQLite Verilənlər Bazası<br/>(WAL + Foreign Keys +<br/>uq_active_bay_slot partial index)")]
    logs["Strukturlu JSON Loglar<br/>(stdout / Docker logs)"]

    browser -->|"HTTP/HTML formalar"| web
    browser -->|"HTTP/JSON"| api

    web --> m_cw
    web --> m_q
    web --> m_ra

    api --> m_cw
    api --> m_q
    api --> m_ra

    m_q -->|"carwashes.interface"| m_cw
    m_q -->|"reviews_audit.audit"| m_ra
    m_ra -->|"queue.interface"| m_q

    m_cw -->|"SQLAlchemy + Alembic"| db
    m_q -->|"SQLAlchemy + Write Lock"| db
    m_ra -->|"SQLAlchemy + SELECT 1"| db
    m_ra --> logs
```

---

## 3. `queue` Modulu Vəziyyət Maşını (State Machine)

```mermaid
stateDiagram-v2
    [*] --> WAITING: Növbə tutuldu (YX-104)
    WAITING --> WASHING: Maşın boksa daxil oldu
    WAITING --> CANCELLED: Sürücü və ya sahib ləğv etdi
    WAITING --> NO_SHOW: 15 dəq gecikmə (boks avtomatik boşalır)
    WASHING --> COMPLETED: Yuma bitdi (rəy yazmaq açılır)
    WASHING --> CANCELLED: Fövqəladə ləğv
    COMPLETED --> [*]
    CANCELLED --> [*]
    NO_SHOW --> [*]
```
