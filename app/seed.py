"""
Canlı demo üçün SQLite bazasını real Azərbaycan avtoyumaları, bokslar,
xidmət tarifləri, aktiv/tamamlanmış növbə biletləri və təsdiqlənmiş rəylərlə doldurur.
İdempotentdir: baza artıq doludursa təkrar yazmır.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import now_baku
from app.database import Base, SessionLocal, engine
from app.modules.carwashes.models import Bay, CarWash, ServiceOption, WorkStatus
from app.modules.queue.models import QueueTicket
from app.modules.queue.state_machine import TicketStatus
from app.modules.reviews_audit.audit import record_audit_event
from app.modules.reviews_audit.models import Review


def _standard_services(
    sedan_price: int, suv_price: int, van_price: int
) -> list[tuple[str, str, int, int]]:
    return [
        ("Sedan", "Standart Yuma (Çöl + Salon)", 25, sedan_price),
        ("SUV", "SUV / Krossover Tam Yuma", 35, suv_price),
        ("Kompleks", "Sedan / SUV Kompleks + Mum", 40, sedan_price + 7),
        ("Mikroavtobus", "Mikroavtobus / Miniven Yuma", 45, van_price),
    ]


def seed_database(db: Session) -> bool:
    """Əgər baza boşdursa nümunə Azərbaycan avtoyumalarını əlavə edir."""
    existing_count = db.scalar(select(func.count(CarWash.id))) or 0
    if existing_count > 0:
        return False

    now = now_baku().replace(second=0, microsecond=0)

    carwash_specs = [
        {
            "name": "Yasamal Avtoyuma Mərkəzi",
            "district": "Yasamal",
            "address": "Abbas Mirzə Şərifzadə küç. 142 (İnşaatçılar m/st yanı)",
            "phone": "+994503421890",
            "whatsapp": "994503421890",
            "status": WorkStatus.OPEN,
            "manual_queue_count": 1,
            "open_hours": "08:00 - 23:30",
            "notes": "Gözləmə otağı, pulsuz Wi-Fi və çay mövcuddur.",
            "bays": [
                (1, "Boks 1 (Sedan)"),
                (2, "Boks 2 (Sedan / SUV)"),
                (3, "Boks 3 (SUV / Mikroavtobus)"),
                (4, "Boks 4 (Ekspres)"),
            ],
            "prices": (12, 18, 25),
        },
        {
            "name": "Nərimanov Express Yuma",
            "district": "Nərimanov",
            "address": "Təbriz küç. 78 (Metropark yaxınlığı)",
            "phone": "+994554182205",
            "whatsapp": "994554182205",
            "status": WorkStatus.BUSY,
            "manual_queue_count": 2,
            "open_hours": "08:30 - 23:00",
            "notes": "İkiqat köpük və toxunmasız qurutma avadanlığı.",
            "bays": [
                (1, "Boks 1"),
                (2, "Boks 2"),
                (3, "Boks 3 (Böyük maşınlar)"),
            ],
            "prices": (13, 19, 26),
        },
        {
            "name": "Gənclik Boks & Detailing",
            "district": "Gənclik",
            "address": "Fətəli xan Xoyski pr. 95 (Gənclik Mall arxası)",
            "phone": "+994702156640",
            "whatsapp": "994702156640",
            "status": WorkStatus.OPEN,
            "manual_queue_count": 0,
            "open_hours": "09:00 - 00:00",
            "notes": "Salon kimyəvi təmizləmə və fara cilalama xidməti də var.",
            "bays": [
                (1, "Boks 1"),
                (2, "Boks 2"),
                (3, "Boks 3"),
                (4, "Boks 4 (Detailing)"),
            ],
            "prices": (15, 22, 30),
        },
        {
            "name": "Xırdalan 24/7 Avtoyuma",
            "district": "Xırdalan",
            "address": "Heydər Əliyev pr. 210 (AAAF Park yolu)",
            "phone": "+994516903312",
            "whatsapp": "994516903312",
            "status": WorkStatus.OPEN,
            "manual_queue_count": 0,
            "open_hours": "24/7",
            "notes": "Gecə növbəsi işləyir, münasib tariflər və geniş həyət.",
            "bays": [
                (1, "Boks 1"),
                (2, "Boks 2"),
                (3, "Boks 3"),
            ],
            "prices": (10, 15, 22),
        },
        {
            "name": "Səbail Sahil Avtoyuma",
            "district": "Səbail",
            "address": "Neftçilər pr. 64 (Bayıl istiqaməti)",
            "phone": "+994507741108",
            "whatsapp": "994507741108",
            "status": WorkStatus.CLOSED,
            "manual_queue_count": 0,
            "open_hours": "09:00 - 22:00",
            "notes": "Su nasosu texniki baxışda olduğu üçün müvəqqəti bağlıdır.",
            "bays": [
                (1, "Boks 1"),
                (2, "Boks 2"),
            ],
            "prices": (14, 20, 28),
        },
    ]

    created_carwashes: list[CarWash] = []
    for spec in carwash_specs:
        cw = CarWash(
            name=spec["name"],
            district=spec["district"],
            address=spec["address"],
            phone=spec["phone"],
            whatsapp=spec["whatsapp"],
            status=spec["status"].value,
            manual_queue_count=spec["manual_queue_count"],
            open_hours=spec["open_hours"],
            notes=spec["notes"],
            created_at=now - timedelta(days=20),
            updated_at=now,
        )
        db.add(cw)
        db.flush()

        for num, label in spec["bays"]:
            db.add(
                Bay(
                    carwash_id=cw.id,
                    bay_number=num,
                    label=label,
                    is_active=True,
                    updated_at=now,
                )
            )

        s_price, suv_price, v_price = spec["prices"]
        for v_type, s_name, duration, price in _standard_services(s_price, suv_price, v_price):
            db.add(
                ServiceOption(
                    carwash_id=cw.id,
                    vehicle_type=v_type,
                    service_name=s_name,
                    duration_minutes=duration,
                    price_azn=price,
                )
            )

        db.flush()
        db.refresh(cw)
        created_carwashes.append(cw)

    yasamal, nerimanov, genclik, xirdalan, _sebail = created_carwashes

    # Nümunə biletlər (canlı boks sxemində Yaşıl / Qırmızı / Sarı vəziyyətlərin hamısı görünsün)
    tickets_data = [
        # Yasamal: Boks 1 = Qırmızı (WASHING), Boks 2 = Sarı (WAITING), Boks 3-4 = Yaşıl (FREE)
        QueueTicket(
            ticket_code="YX-101",
            carwash_id=yasamal.id,
            bay_id=yasamal.bays[0].id,
            service_option_id=yasamal.services[0].id,
            driver_name="Elvin Məmmədov",
            driver_phone="+994504451120",
            plate_number="90-EK-412",
            vehicle_type=yasamal.services[0].vehicle_type,
            service_name=yasamal.services[0].service_name,
            duration_minutes=yasamal.services[0].duration_minutes,
            price_azn=yasamal.services[0].price_azn,
            slot_time=now - timedelta(minutes=10),
            status=TicketStatus.WASHING,
            started_at=now - timedelta(minutes=8),
            created_at=now - timedelta(minutes=25),
            updated_at=now - timedelta(minutes=8),
        ),
        QueueTicket(
            ticket_code="YX-102",
            carwash_id=yasamal.id,
            bay_id=yasamal.bays[1].id,
            service_option_id=yasamal.services[2].id,
            driver_name="Kamran Əliyev",
            driver_phone="+994557893310",
            plate_number="77-KM-805",
            vehicle_type=yasamal.services[2].vehicle_type,
            service_name=yasamal.services[2].service_name,
            duration_minutes=yasamal.services[2].duration_minutes,
            price_azn=yasamal.services[2].price_azn,
            slot_time=now + timedelta(minutes=15),
            status=TicketStatus.WAITING,
            created_at=now - timedelta(minutes=12),
            updated_at=now - timedelta(minutes=12),
        ),
        # Yasamal tamamlanmış biletlər (rəylər üçün + 1 ədəd rəysiz tamamlanmış bilet YX-108)
        QueueTicket(
            ticket_code="YX-103",
            carwash_id=yasamal.id,
            bay_id=yasamal.bays[2].id,
            service_option_id=yasamal.services[0].id,
            driver_name="Orxan Həsənov",
            driver_phone="+994503219988",
            plate_number="10-OH-229",
            vehicle_type=yasamal.services[0].vehicle_type,
            service_name=yasamal.services[0].service_name,
            duration_minutes=yasamal.services[0].duration_minutes,
            price_azn=yasamal.services[0].price_azn,
            slot_time=now - timedelta(hours=3),
            status=TicketStatus.COMPLETED,
            started_at=now - timedelta(hours=3),
            completed_at=now - timedelta(hours=2, minutes=35),
            created_at=now - timedelta(hours=4),
            updated_at=now - timedelta(hours=2, minutes=35),
        ),
        # Nərimanov: Sıx (2 boks Qırmızı, 1 boks Sarı)
        QueueTicket(
            ticket_code="YX-104",
            carwash_id=nerimanov.id,
            bay_id=nerimanov.bays[0].id,
            service_option_id=nerimanov.services[2].id,
            driver_name="Tural Qasımov",
            driver_phone="+994552014455",
            plate_number="99-TQ-901",
            vehicle_type=nerimanov.services[2].vehicle_type,
            service_name=nerimanov.services[2].service_name,
            duration_minutes=nerimanov.services[2].duration_minutes,
            price_azn=nerimanov.services[2].price_azn,
            slot_time=now - timedelta(minutes=12),
            status=TicketStatus.WASHING,
            started_at=now - timedelta(minutes=12),
            created_at=now - timedelta(minutes=30),
            updated_at=now - timedelta(minutes=12),
        ),
        QueueTicket(
            ticket_code="YX-105",
            carwash_id=nerimanov.id,
            bay_id=nerimanov.bays[1].id,
            service_option_id=nerimanov.services[0].id,
            driver_name="Nicat İsmayılov",
            driver_phone="+994705556123",
            plate_number="90-NI-314",
            vehicle_type=nerimanov.services[0].vehicle_type,
            service_name=nerimanov.services[0].service_name,
            duration_minutes=nerimanov.services[0].duration_minutes,
            price_azn=nerimanov.services[0].price_azn,
            slot_time=now - timedelta(minutes=5),
            status=TicketStatus.WASHING,
            started_at=now - timedelta(minutes=5),
            created_at=now - timedelta(minutes=20),
            updated_at=now - timedelta(minutes=5),
        ),
        QueueTicket(
            ticket_code="YX-106",
            carwash_id=nerimanov.id,
            bay_id=nerimanov.bays[2].id,
            service_option_id=nerimanov.services[3].id,
            driver_name="Samir Rzayev",
            driver_phone="+994509914400",
            plate_number="10-SR-770",
            vehicle_type=nerimanov.services[3].vehicle_type,
            service_name=nerimanov.services[3].service_name,
            duration_minutes=nerimanov.services[3].duration_minutes,
            price_azn=nerimanov.services[3].price_azn,
            slot_time=now + timedelta(minutes=10),
            status=TicketStatus.WAITING,
            created_at=now - timedelta(minutes=8),
            updated_at=now - timedelta(minutes=8),
        ),
        # Gənclik tamamlanmış bilet + yüksək reytinq
        QueueTicket(
            ticket_code="YX-107",
            carwash_id=genclik.id,
            bay_id=genclik.bays[0].id,
            service_option_id=genclik.services[1].id,
            driver_name="Rəşad Nəbiyev",
            driver_phone="+994506127788",
            plate_number="77-RN-500",
            vehicle_type=genclik.services[1].vehicle_type,
            service_name=genclik.services[1].service_name,
            duration_minutes=genclik.services[1].duration_minutes,
            price_azn=genclik.services[1].price_azn,
            slot_time=now - timedelta(hours=5),
            status=TicketStatus.COMPLETED,
            started_at=now - timedelta(hours=5),
            completed_at=now - timedelta(hours=4, minutes=20),
            created_at=now - timedelta(hours=6),
            updated_at=now - timedelta(hours=4, minutes=20),
        ),
        # Gənclik-də 1 aktiv yuyulan maşın
        QueueTicket(
            ticket_code="YX-108",
            carwash_id=genclik.id,
            bay_id=genclik.bays[1].id,
            service_option_id=genclik.services[0].id,
            driver_name="Vüsal Babayev",
            driver_phone="+994513039900",
            plate_number="90-VB-118",
            vehicle_type=genclik.services[0].vehicle_type,
            service_name=genclik.services[0].service_name,
            duration_minutes=genclik.services[0].duration_minutes,
            price_azn=genclik.services[0].price_azn,
            slot_time=now - timedelta(minutes=6),
            status=TicketStatus.WASHING,
            started_at=now - timedelta(minutes=6),
            created_at=now - timedelta(minutes=18),
            updated_at=now - timedelta(minutes=6),
        ),
        # Xırdalan tamamlanmış bilet (rəyli)
        QueueTicket(
            ticket_code="YX-109",
            carwash_id=xirdalan.id,
            bay_id=xirdalan.bays[0].id,
            service_option_id=xirdalan.services[0].id,
            driver_name="Emin Cəfərov",
            driver_phone="+994558142299",
            plate_number="99-EC-606",
            vehicle_type=xirdalan.services[0].vehicle_type,
            service_name=xirdalan.services[0].service_name,
            duration_minutes=xirdalan.services[0].duration_minutes,
            price_azn=xirdalan.services[0].price_azn,
            slot_time=now - timedelta(hours=2),
            status=TicketStatus.COMPLETED,
            started_at=now - timedelta(hours=2),
            completed_at=now - timedelta(hours=1, minutes=35),
            created_at=now - timedelta(hours=3),
            updated_at=now - timedelta(hours=1, minutes=35),
        ),
        # Nərimanov tamamlanmış bilet (rəyli)
        QueueTicket(
            ticket_code="YX-110",
            carwash_id=nerimanov.id,
            bay_id=nerimanov.bays[0].id,
            service_option_id=nerimanov.services[0].id,
            driver_name="Aydın Kərimov",
            driver_phone="+994504118877",
            plate_number="10-AK-445",
            vehicle_type=nerimanov.services[0].vehicle_type,
            service_name=nerimanov.services[0].service_name,
            duration_minutes=nerimanov.services[0].duration_minutes,
            price_azn=nerimanov.services[0].price_azn,
            slot_time=now - timedelta(hours=4),
            status=TicketStatus.COMPLETED,
            started_at=now - timedelta(hours=4),
            completed_at=now - timedelta(hours=3, minutes=35),
            created_at=now - timedelta(hours=5),
            updated_at=now - timedelta(hours=3, minutes=35),
        ),
        # Yasamal tamamlanmış, hələ rəy yazılmamış bilet (canlı demoda rəy testi üçün!)
        QueueTicket(
            ticket_code="YX-111",
            carwash_id=yasamal.id,
            bay_id=yasamal.bays[3].id,
            service_option_id=yasamal.services[0].id,
            driver_name="Fərid Hümbətov",
            driver_phone="+994502201455",
            plate_number="90-FH-104",
            vehicle_type=yasamal.services[0].vehicle_type,
            service_name=yasamal.services[0].service_name,
            duration_minutes=yasamal.services[0].duration_minutes,
            price_azn=yasamal.services[0].price_azn,
            slot_time=now - timedelta(hours=1, minutes=20),
            status=TicketStatus.COMPLETED,
            started_at=now - timedelta(hours=1, minutes=20),
            completed_at=now - timedelta(minutes=55),
            created_at=now - timedelta(hours=2),
            updated_at=now - timedelta(minutes=55),
        ),
    ]

    db.add_all(tickets_data)
    db.flush()

    ticket_by_code = {t.ticket_code: t for t in tickets_data}

    reviews_data = [
        Review(
            carwash_id=yasamal.id,
            ticket_id=ticket_by_code["YX-103"].id,
            ticket_code="YX-103",
            author_name="Orxan Həsənov",
            rating=5,
            comment="Vaxtında qəbul etdilər, salon çox təmiz yuyuldu. Gözləmə otağı rahatdır.",
            created_at=now - timedelta(hours=2),
        ),
        Review(
            carwash_id=genclik.id,
            ticket_id=ticket_by_code["YX-107"].id,
            ticket_code="YX-107",
            author_name="Rəşad Nəbiyev",
            rating=5,
            comment="Detailing səviyyəsində iş görürlər, şüşələrdə ləkə qalmadı.",
            created_at=now - timedelta(hours=4),
        ),
        Review(
            carwash_id=xirdalan.id,
            ticket_id=ticket_by_code["YX-109"].id,
            ticket_code="YX-109",
            author_name="Emin Cəfərov",
            rating=4,
            comment="Qiymət çox münasibdir, növbə də az idi. 25 dəqiqəyə hazır oldu.",
            created_at=now - timedelta(hours=1),
        ),
        Review(
            carwash_id=nerimanov.id,
            ticket_id=ticket_by_code["YX-110"].id,
            ticket_code="YX-110",
            author_name="Aydın Kərimov",
            rating=4,
            comment="Sürətli işləyirlər, amma axşam saatlarında bir az sıxlıq olur.",
            created_at=now - timedelta(hours=3),
        ),
    ]
    db.add_all(reviews_data)

    record_audit_event(
        db,
        event_type="database_seeded",
        entity_type="system",
        entity_id="seed",
        details={"carwashes": len(created_carwashes), "tickets": len(tickets_data)},
        commit=False,
    )
    db.commit()
    return True


def main() -> None:
    """Skript kimi işə salındıqda cədvəlləri yaradır və seed məlumatlarını əlavə edir."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        inserted = seed_database(db)
        if inserted:
            print("YumaX bazası nümunə Azərbaycan avtoyumaları ilə dolduruldu.")
        else:
            print("YumaX bazasında artıq məlumat mövcuddur, seed keçildi.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
