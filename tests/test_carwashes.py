"""carwashes modulu, sahibkar paneli yeniləmələri və səhv girişlərin idarəsi testləri."""

from datetime import datetime

from fastapi.testclient import TestClient


def test_carwash_filters_and_open_only(client: TestClient) -> None:
    all_resp = client.get("/api/carwashes")
    assert all_resp.status_code == 200
    all_items = all_resp.json()
    assert len(all_items) == 5

    open_resp = client.get("/api/carwashes", params={"only_open": True})
    assert open_resp.status_code == 200
    assert all(item["status"] == "OPEN" for item in open_resp.json())

    yasamal_resp = client.get("/api/carwashes", params={"district": "Yasamal"})
    assert yasamal_resp.status_code == 200
    assert len(yasamal_resp.json()) == 1
    assert "Yasamal" in yasamal_resp.json()[0]["name"]


def test_owner_can_update_profile_bay_count_and_quick_queue(client: TestClient) -> None:
    carwash_id = 1
    patch_resp = client.patch(
        f"/api/carwashes/{carwash_id}/queue-controls",
        json={"delta": 2, "status": "BUSY", "manual_free_minutes": 40},
    )
    assert patch_resp.status_code == 200
    data = patch_resp.json()
    assert data["manual_queue_count"] == 3  # seed-də 1 idi, +2 = 3
    assert data["status"] == "BUSY"
    assert data["manual_free_minutes"] == 40

    # Profil və boks sayını 5-ə qaldır
    put_resp = client.put(
        f"/api/carwashes/{carwash_id}/profile",
        json={
            "name": "Yasamal Avtoyuma Yenilənmiş",
            "district": "Yasamal",
            "address": "Şərifzadə 142A",
            "phone": "+994503421899",
            "whatsapp": "994503421899",
            "status": "OPEN",
            "open_hours": "08:00 - 00:00",
            "notes": "Yeni boks əlavə edildi",
            "bay_count": 5,
            "manual_queue_count": 0,
            "manual_free_minutes": 0,
        },
    )
    assert put_resp.status_code == 200
    updated = put_resp.json()
    active_bays = [b for b in updated["bays"] if b["is_active"]]
    assert len(active_bays) == 5
    assert updated["tel_url"] == "tel:+994503421899"
    assert updated["whatsapp_url"] == "https://wa.me/994503421899"


def test_booking_rejected_for_closed_carwash_and_invalid_inputs(client: TestClient) -> None:
    # 5-ci avtoyuma (Səbail) CLOSED statusundadır
    sebail = client.get("/api/carwashes/5").json()
    assert sebail["status"] == "CLOSED"

    closed_resp = client.post(
        "/api/queue/tickets",
        json={
            "carwash_id": 5,
            "bay_id": sebail["bays"][0]["id"],
            "service_option_id": sebail["services"][0]["id"],
            "driver_name": "Murad",
            "driver_phone": "+994501234567",
            "plate_number": "90-MR-100",
            "slot_time": datetime(2026, 12, 23, 19, 0).isoformat(),
        },
    )
    assert closed_resp.status_code == 400
    assert "bağlıdır" in closed_resp.json()["detail"].lower()

    # Boş sürücü adı və boş nömrə nişanı 422 qaytarır
    blank_resp = client.post(
        "/api/queue/tickets",
        json={
            "carwash_id": 1,
            "bay_id": 1,
            "service_option_id": 1,
            "driver_name": "   ",
            "driver_phone": "+994501234567",
            "plate_number": "   ",
        },
    )
    assert blank_resp.status_code == 422

    # Mövcud olmayan avtoyuma 404 qaytarır
    not_found = client.get("/api/carwashes/9999")
    assert not_found.status_code == 404
