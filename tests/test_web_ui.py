"""Jinja2 HTML səhifələri və istifadəçi axınları üçün inteqrasiya testləri."""

from datetime import timedelta

from fastapi.testclient import TestClient

from app.config import now_baku


def test_home_page_renders_and_filters(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert "YumaX" in resp.text
    assert "Yasamal Avtoyuma Mərkəzi" in resp.text
    assert "https://wa.me/" in resp.text
    assert "tel:+994" in resp.text

    filtered = client.get("/", params={"only_open": "true", "sort": "top_rating"})
    assert filtered.status_code == 200
    assert "Səbail Sahil Avtoyuma" not in filtered.text


def test_web_booking_ticket_page_and_owner_flow(client: TestClient) -> None:
    detail = client.get("/carwashes/1")
    assert detail.status_code == 200
    assert "Canlı Boks (Peron) Sxemi" in detail.text

    cw = client.get("/api/carwashes/1").json()
    bay_id = cw["bays"][2]["id"]  # Boks 3 (boş)
    svc_id = cw["services"][0]["id"]
    slot = (now_baku() + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)

    # Web form ilə rezervasiya
    book_resp = client.post(
        "/carwashes/1/book",
        data={
            "bay_id": bay_id,
            "service_option_id": svc_id,
            "driver_name": "Togrul Məmmədov",
            "driver_phone": "+994505554433",
            "plate_number": "77-TM-202",
            "slot_time": slot.strftime("%Y-%m-%dT%H:%M"),
        },
        follow_redirects=False,
    )
    assert book_resp.status_code == 303
    ticket_url = book_resp.headers["location"]
    assert "/tickets/YX-" in ticket_url
    ticket_code = ticket_url.split("/tickets/")[1].split("?")[0]

    # Bilet səhifəsi açılır
    ticket_page = client.get(f"/tickets/{ticket_code}")
    assert ticket_page.status_code == 200
    assert ticket_code in ticket_page.text
    assert "77-TM-202" in ticket_page.text

    # Sahibkar panelindən yumanı başlat -> tamamla
    owner_page = client.get("/owner", params={"carwash_id": 1})
    assert owner_page.status_code == 200
    assert ticket_code in owner_page.text

    start_resp = client.post(
        f"/owner/1/tickets/{ticket_code}/transition",
        data={"target_status": "WASHING"},
        follow_redirects=False,
    )
    assert start_resp.status_code == 303

    done_resp = client.post(
        f"/owner/1/tickets/{ticket_code}/transition",
        data={"target_status": "COMPLETED"},
        follow_redirects=False,
    )
    assert done_resp.status_code == 303

    # Tamamlanmış biletə rəy yaz
    rev_resp = client.post(
        f"/tickets/{ticket_code}/review",
        data={"rating": 5, "comment": "Əla xidmət, vaxtında qəbul!"},
        follow_redirects=False,
    )
    assert rev_resp.status_code == 303

    ticket_after = client.get(f"/tickets/{ticket_code}")
    assert "Əla xidmət, vaxtında qəbul!" in ticket_after.text
