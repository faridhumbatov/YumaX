"""Jinja2 HTML səhifələri və form aksiyaları üçün veb marşrutlayıcı."""

from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import now_baku
from app.database import get_db
from app.modules.carwashes.interface import (
    CarWashNotFoundError,
    WorkStatus,
    get_carwash,
    list_carwashes,
    list_districts,
)
from app.modules.carwashes.schemas import CarWashProfileUpdate, QuickQueueUpdate
from app.modules.carwashes.service import update_carwash_profile, update_quick_queue
from app.modules.queue.interface import (
    BookingValidationError,
    InvalidTransitionError,
    SlotConflictError,
    TicketNotFoundError,
    TicketStatus,
    book_ticket,
    build_suggested_slots,
    get_carwash_queue_snapshot,
    get_ticket_by_code,
    list_carwash_tickets,
    process_no_shows,
    transition_ticket,
)
from app.modules.queue.schemas import TicketCreate
from app.modules.reviews_audit.interface import (
    ReviewRuleError,
    create_review,
    get_all_rating_stats,
    get_carwash_rating_stats,
    get_review_by_ticket_id,
    list_reviews_for_carwash,
)
from app.modules.reviews_audit.schemas import ReviewCreate

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(include_in_schema=False)


def format_wait_time(minutes: int) -> str:
    """Dəqiqə dəyərini oxunaqlı Azərbaycan formatına çevirir (məs: 1 saat 15 dəq)."""
    if minutes <= 0:
        return "Dərhal (0 dəq)"
    if minutes < 60:
        return f"{minutes} dəq"
    hours, rem = divmod(minutes, 60)
    if rem == 0:
        return f"{hours} saat"
    return f"{hours} saat {rem} dəq"


templates.env.filters["wait_fmt"] = format_wait_time


@router.get("/", response_class=HTMLResponse)
def home_page(
    request: Request,
    q: str = Query(default=""),
    district: str = Query(default=""),
    only_open: bool = Query(default=False),
    sort: str = Query(default="least_queue"),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    carwashes = list_carwashes(db, district=district or None, query=q or None, only_open=only_open)
    districts = list_districts(db)
    all_ratings = get_all_rating_stats(db)

    cards = []
    for cw in carwashes:
        snapshot = get_carwash_queue_snapshot(db, cw.id)
        rating = all_ratings.get(cw.id)
        avg_rating = rating.average_rating if rating else 0.0
        review_count = rating.review_count if rating else 0
        free_bays = sum(1 for b in snapshot.bays if b.visual_state == "FREE")
        cards.append(
            {
                "carwash": cw,
                "snapshot": snapshot,
                "avg_rating": avg_rating,
                "review_count": review_count,
                "free_bays": free_bays,
                "total_bays": len(snapshot.bays),
            }
        )

    if sort == "top_rating":
        cards.sort(
            key=lambda item: (
                -item["avg_rating"],
                -item["review_count"],
                item["snapshot"].effective_wait_minutes,
            )
        )
    elif sort == "fastest":
        cards.sort(
            key=lambda item: (
                item["carwash"].status == WorkStatus.CLOSED,
                item["snapshot"].effective_wait_minutes,
                item["snapshot"].total_queue_count,
            )
        )
    else:
        # default: ən az növbə
        cards.sort(
            key=lambda item: (
                item["carwash"].status == WorkStatus.CLOSED,
                item["snapshot"].total_queue_count,
                item["snapshot"].effective_wait_minutes,
            )
        )

    # Landing page üçün bütün bazadan real canlı göstəricilər
    all_carwashes_live = list_carwashes(db)
    total_bays_all = 0
    free_bays_all = 0
    open_count_all = 0
    featured_card = None

    for cw in all_carwashes_live:
        snap_all = get_carwash_queue_snapshot(db, cw.id, run_no_show_check=False)
        b_total = len(snap_all.bays)
        b_free = sum(1 for b in snap_all.bays if b.visual_state == "FREE")
        total_bays_all += b_total
        free_bays_all += b_free
        if cw.status == WorkStatus.OPEN:
            open_count_all += 1
        if featured_card is None and cw.status == WorkStatus.OPEN and b_total >= 4:
            r_stat = all_ratings.get(cw.id)
            featured_card = {
                "carwash": cw,
                "snapshot": snap_all,
                "avg_rating": r_stat.average_rating if r_stat else 5.0,
                "review_count": r_stat.review_count if r_stat else 0,
                "free_bays": b_free,
                "total_bays": b_total,
            }

    if featured_card is None and cards:
        featured_card = cards[0]

    has_active_filters = bool(q or district or only_open or "sort" in request.query_params)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "cards": cards,
            "districts": districts,
            "q": q,
            "selected_district": district,
            "only_open": only_open,
            "sort": sort,
            "total_found": len(cards),
            "has_active_filters": has_active_filters,
            "featured_card": featured_card,
            "live_stats": {
                "total_carwashes": len(all_carwashes_live),
                "open_carwashes": open_count_all,
                "total_bays": total_bays_all,
                "free_bays": free_bays_all,
            },
        },
    )


@router.get("/tickets/lookup")
def lookup_ticket(code: str = Query(default="")) -> RedirectResponse:
    cleaned = code.strip().upper()
    if not cleaned:
        return RedirectResponse(url="/", status_code=303)
    return RedirectResponse(url=f"/tickets/{quote_plus(cleaned)}", status_code=303)


@router.get("/carwashes/{carwash_id}", response_class=HTMLResponse)
def carwash_detail_page(
    request: Request,
    carwash_id: int,
    msg: str | None = Query(default=None),
    err: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    try:
        cw = get_carwash(db, carwash_id)
    except CarWashNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context={"ticket": None, "error_message": "Axtardığınız avtoyuma tapılmadı."},
            status_code=404,
        )

    snapshot = get_carwash_queue_snapshot(db, cw.id)
    rating_stats = get_carwash_rating_stats(db, cw.id)
    reviews = list_reviews_for_carwash(db, cw.id)
    suggested_slots = build_suggested_slots()

    return templates.TemplateResponse(
        request=request,
        name="carwash_detail.html",
        context={
            "carwash": cw,
            "snapshot": snapshot,
            "rating_stats": rating_stats,
            "reviews": reviews,
            "suggested_slots": suggested_slots,
            "msg": msg,
            "err": err,
        },
    )


@router.post("/carwashes/{carwash_id}/book")
def web_book_ticket(
    carwash_id: int,
    bay_id: int = Form(...),
    service_option_id: int = Form(...),
    driver_name: str = Form(...),
    driver_phone: str = Form(...),
    plate_number: str = Form(...),
    slot_time: str = Form(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        parsed_slot = datetime.fromisoformat(slot_time)
    except ValueError:
        return RedirectResponse(
            url=f"/carwashes/{carwash_id}?err={quote_plus('Vaxt slotu düzgün formatda deyil.')}",
            status_code=303,
        )

    try:
        payload = TicketCreate(
            carwash_id=carwash_id,
            bay_id=bay_id,
            service_option_id=service_option_id,
            driver_name=driver_name,
            driver_phone=driver_phone,
            plate_number=plate_number,
            slot_time=parsed_slot,
        )
        ticket = book_ticket(db, payload)
    except (BookingValidationError, SlotConflictError, ValueError) as exc:
        return RedirectResponse(
            url=f"/carwashes/{carwash_id}?err={quote_plus(str(exc))}",
            status_code=303,
        )

    return RedirectResponse(
        url=f"/tickets/{ticket.ticket_code}?msg={quote_plus('Növbəniz uğurla qeydə alındı!')}",
        status_code=303,
    )


@router.post("/carwashes/{carwash_id}/reviews")
def web_submit_review_from_carwash(
    carwash_id: int,
    ticket_code: str = Form(...),
    rating: int = Form(...),
    comment: str = Form(default=""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        payload = ReviewCreate(ticket_code=ticket_code, rating=rating, comment=comment)
        create_review(db, payload, expected_carwash_id=carwash_id)
    except (ReviewRuleError, ValueError) as exc:
        return RedirectResponse(
            url=f"/carwashes/{carwash_id}?err={quote_plus(str(exc))}#reviews",
            status_code=303,
        )

    ok_msg = quote_plus("Təsdiqlənmiş rəyiniz əlavə edildi.")
    return RedirectResponse(
        url=f"/carwashes/{carwash_id}?msg={ok_msg}#reviews",
        status_code=303,
    )


@router.get("/tickets/{ticket_code}", response_class=HTMLResponse)
def ticket_detail_page(
    request: Request,
    ticket_code: str,
    msg: str | None = Query(default=None),
    err: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    try:
        ticket = get_ticket_by_code(db, ticket_code)
    except TicketNotFoundError as exc:
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context={"ticket": None, "error_message": str(exc)},
            status_code=404,
        )

    carwash = get_carwash(db, ticket.carwash_id)
    snapshot = get_carwash_queue_snapshot(db, ticket.carwash_id)
    bay_map = {b.id: b for b in carwash.bays}
    bay = bay_map.get(ticket.bay_id)
    existing_review = get_review_by_ticket_id(db, ticket.id)

    return templates.TemplateResponse(
        request=request,
        name="ticket_detail.html",
        context={
            "ticket": ticket,
            "carwash": carwash,
            "bay": bay,
            "snapshot": snapshot,
            "existing_review": existing_review,
            "msg": msg,
            "err": err,
        },
    )


@router.post("/tickets/{ticket_code}/cancel")
def web_cancel_ticket(ticket_code: str, db: Session = Depends(get_db)) -> RedirectResponse:
    try:
        transition_ticket(db, ticket_code, TicketStatus.CANCELLED)
    except (TicketNotFoundError, InvalidTransitionError, SlotConflictError) as exc:
        return RedirectResponse(
            url=f"/tickets/{quote_plus(ticket_code)}?err={quote_plus(str(exc))}",
            status_code=303,
        )
    cancel_msg = quote_plus("Biletiniz ləğv edildi və boks boşaldıldı.")
    return RedirectResponse(
        url=f"/tickets/{quote_plus(ticket_code)}?msg={cancel_msg}",
        status_code=303,
    )


@router.post("/tickets/{ticket_code}/review")
def web_submit_review_from_ticket(
    ticket_code: str,
    rating: int = Form(...),
    comment: str = Form(default=""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        payload = ReviewCreate(ticket_code=ticket_code, rating=rating, comment=comment)
        create_review(db, payload)
    except (ReviewRuleError, ValueError) as exc:
        return RedirectResponse(
            url=f"/tickets/{quote_plus(ticket_code)}?err={quote_plus(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        url=f"/tickets/{quote_plus(ticket_code)}?msg={quote_plus('Rəyiniz üçün təşəkkür edirik!')}",
        status_code=303,
    )


@router.get("/owner", response_class=HTMLResponse)
def owner_dashboard(
    request: Request,
    carwash_id: int | None = Query(default=None),
    msg: str | None = Query(default=None),
    err: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    all_carwashes = list_carwashes(db)
    if not all_carwashes:
        return templates.TemplateResponse(
            request=request,
            name="owner_dashboard.html",
            context={"all_carwashes": [], "selected": None, "err": "Bazada avtoyuma tapılmadı."},
        )

    selected_id = carwash_id or all_carwashes[0].id
    try:
        selected = get_carwash(db, selected_id)
    except CarWashNotFoundError:
        selected = all_carwashes[0]

    snapshot = get_carwash_queue_snapshot(db, selected.id)
    tickets = list_carwash_tickets(db, selected.id, include_history=True)
    bay_map = {b.id: b for b in selected.bays}
    rating_stats = get_carwash_rating_stats(db, selected.id)

    # Aktiv biletlər yuxarıda, tarixçə aşağıda görünsün
    status_order = {
        TicketStatus.WASHING.value: 0,
        TicketStatus.WAITING.value: 1,
        TicketStatus.COMPLETED.value: 2,
        TicketStatus.NO_SHOW.value: 3,
        TicketStatus.CANCELLED.value: 4,
    }
    tickets.sort(key=lambda t: (status_order.get(t.status, 9), t.slot_time))

    return templates.TemplateResponse(
        request=request,
        name="owner_dashboard.html",
        context={
            "all_carwashes": all_carwashes,
            "selected": selected,
            "active_bay_count": sum(1 for b in selected.bays if b.is_active),
            "snapshot": snapshot,
            "tickets": tickets,
            "bay_map": bay_map,
            "rating_stats": rating_stats,
            "now_str": now_baku().strftime("%H:%M"),
            "msg": msg,
            "err": err,
        },
    )


@router.post("/owner/{carwash_id}/quick-queue")
def web_owner_quick_queue(
    carwash_id: int,
    delta: int | None = Form(default=None),
    manual_queue_count: int | None = Form(default=None),
    manual_free_minutes: int | None = Form(default=None),
    status: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        parsed_status = WorkStatus(status) if status else None
        payload = QuickQueueUpdate(
            delta=delta,
            manual_queue_count=manual_queue_count,
            manual_free_minutes=manual_free_minutes,
            status=parsed_status,
        )
        update_quick_queue(db, carwash_id, payload)
    except (CarWashNotFoundError, ValueError) as exc:
        return RedirectResponse(
            url=f"/owner?carwash_id={carwash_id}&err={quote_plus(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        url=f"/owner?carwash_id={carwash_id}&msg={quote_plus('Canlı növbə və status yeniləndi.')}",
        status_code=303,
    )


@router.post("/owner/{carwash_id}/profile")
def web_owner_update_profile(
    carwash_id: int,
    name: str = Form(...),
    district: str = Form(...),
    address: str = Form(...),
    phone: str = Form(...),
    whatsapp: str = Form(...),
    status: str = Form(...),
    open_hours: str = Form(...),
    bay_count: int = Form(...),
    notes: str = Form(default=""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        payload = CarWashProfileUpdate(
            name=name,
            district=district,
            address=address,
            phone=phone,
            whatsapp=whatsapp,
            status=WorkStatus(status),
            open_hours=open_hours,
            bay_count=bay_count,
            notes=notes,
        )
        update_carwash_profile(db, carwash_id, payload)
    except (CarWashNotFoundError, ValueError) as exc:
        return RedirectResponse(
            url=f"/owner?carwash_id={carwash_id}&err={quote_plus(str(exc))}",
            status_code=303,
        )
    saved_msg = quote_plus("Məkan profili və boks sayı yadda saxlanıldı.")
    return RedirectResponse(
        url=f"/owner?carwash_id={carwash_id}&msg={saved_msg}",
        status_code=303,
    )


@router.post("/owner/{carwash_id}/tickets/{ticket_code}/transition")
def web_owner_transition_ticket(
    carwash_id: int,
    ticket_code: str,
    target_status: str = Form(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        updated = transition_ticket(db, ticket_code, target_status)
    except (TicketNotFoundError, InvalidTransitionError, SlotConflictError) as exc:
        return RedirectResponse(
            url=f"/owner?carwash_id={carwash_id}&err={quote_plus(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        url=(
            f"/owner?carwash_id={carwash_id}&msg="
            f"{quote_plus(f'{updated.ticket_code} statusu {updated.status_label} edildi.')}"
        ),
        status_code=303,
    )


@router.post("/owner/{carwash_id}/no-show-sweep")
def web_owner_no_show_sweep(carwash_id: int, db: Session = Depends(get_db)) -> RedirectResponse:
    released = process_no_shows(db, carwash_id=carwash_id)
    if released:
        codes = ", ".join(t.ticket_code for t in released)
        msg = f"15 dəqiqədən çox gecikən biletlər NO_SHOW edildi və boks boşaldıldı: {codes}"
    else:
        msg = "15 dəqiqədən çox gecikən gözləyən bilet tapılmadı."
    return RedirectResponse(
        url=f"/owner?carwash_id={carwash_id}&msg={quote_plus(msg)}",
        status_code=303,
    )
