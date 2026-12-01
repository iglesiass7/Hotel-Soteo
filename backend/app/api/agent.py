"""Herramientas webhook para los agentes de ElevenLabs (spec sección 5).

Todas exigen el header X-Agent-Secret. Responden {status, data, message_for_agent, error_code}.
"""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.timeutil import fmt_ars, hotel_now
from ..integrations import flights
from ..models import MenuItem
from .. import schemas as S
from ..services import booking, hotel_info, lost_items, reception, room_requests as rr, transfers
from .deps import agent_call, require_agent_secret

router = APIRouter(prefix="/v1/agent", tags=["agente (ElevenLabs)"], dependencies=[Depends(require_agent_secret)])


# ---------------------------------------------------------------- información (ambos agentes)
@router.get("/hotel-info", summary="get_hotel_info")
def get_hotel_info(topic: str = Query("todo", description="categorias | servicios | extras | politicas | todo"), db: Session = Depends(get_db)):
    def run():
        data = hotel_info.get_hotel_info(db, topic)
        return {**data, "_message": "Datos vigentes del hotel. Respondé solo con esto."}
    return agent_call(run)


@router.get("/services/availability", summary="get_service_availability")
def get_service_availability(
    service: str = Query(description="desayuno | restaurante | spa | sauna | room_service | traslado"),
    date_: date | None = Query(None, alias="date", description="Fecha local YYYY-MM-DD; por defecto hoy"),
    direction: str | None = Query(None, description="Solo traslado: airport_to_hotel | hotel_to_airport"),
    db: Session = Depends(get_db),
):
    def run():
        d = hotel_info.service_availability(db, service, date_, direction)
        if d.get("open"):
            msg = f"{d.get('title', service)} abierto el {d['date']}."
        else:
            msg = f"{d.get('title', service)} cerrado el {d['date']}" + (f": {d['exception_reason']}." if d.get("exception_reason") else ".")
        return {**d, "_message": msg + " Distinguí horario habitual de la excepción del día."}
    return agent_call(run)


@router.get("/nearby-places", summary="get_nearby_places")
def get_nearby_places(category: str | None = Query(None, description="restaurant | park | museum | viewpoint"),
                      preference: str | None = Query(None, description="p. ej. pasta, naturaleza"),
                      db: Session = Depends(get_db)):
    def run():
        places = hotel_info.nearby_places(db, category, preference)
        msg = "Lugares externos aprobados (sin convenio). No inventes horarios, precios ni distancias." if places else \
            "No tengo lugares aprobados para eso."
        return {"places": places, "_message": msg}
    return agent_call(run)


@router.get("/menu", summary="get_menu")
def get_menu(category: str | None = Query(None, description="carnes | pescados | sushi | postres | bebidas"),
             db: Session = Depends(get_db)):
    def run():
        q = select(MenuItem).where(MenuItem.available.is_(True), MenuItem.stock_qty > 0)
        if category:
            q = q.where(MenuItem.category == category)
        now = hotel_now().strftime("%H:%M")
        items = [{"name": m.name, "category": m.category, "description": m.description, "ingredients": m.ingredients,
                  "allergens": m.allergens_json, "allergens_verified": m.allergens_verified,
                  "price_text": fmt_ars(m.price_cents, m.currency), "price_cents": m.price_cents,
                  "available_now": m.sale_from <= now <= m.sale_until, "sale_hours": f"{m.sale_from}-{m.sale_until}"}
                 for m in db.scalars(q.order_by(MenuItem.category, MenuItem.name)).all()]
        return {"items": items, "has_pasta": False,
                "_message": "Menú vigente. No hay pastas: si las piden, podés sugerir La Marchigiana Centro como opción externa."}
    return agent_call(run)


# ---------------------------------------------------------------- ventas y reservas
@router.post("/availability", summary="search_availability")
def search_availability(body: S.AvailabilityIn, db: Session = Depends(get_db)):
    def run():
        return booking.search_availability(db, body.check_in, body.check_out, body.adults, body.children)
    return agent_call(run)


@router.post("/booking-price", summary="price_booking")
def price_booking(body: S.BookingPriceIn, db: Session = Depends(get_db)):
    return agent_call(booking.price_booking, db, quote_id=body.quote_id, extras=[e.model_dump() for e in body.extras],
                      transfers=[t.model_dump() for t in body.transfers])


@router.post("/booking-holds", summary="create_booking_hold")
def create_booking_hold(body: S.BookingHoldIn, db: Session = Depends(get_db)):
    return agent_call(booking.create_hold, db, quote_id=body.quote_id, guest_name=body.guest_name, document=body.document,
                      email=str(body.email), confirmed=body.confirmed, idempotency_key=body.idempotency_key,
                      conversation_id=body.conversation_id, transfers=[t.model_dump() for t in body.transfers],
                      extras=[e.model_dump() for e in body.extras], bed_preference=body.bed_preference)


@router.post("/booking-holds/payment-email", summary="send_payment_email")
def send_payment_email(body: S.PaymentEmailIn, db: Session = Depends(get_db)):
    return agent_call(booking.send_payment_email, db, body.booking_context_id, str(body.email) if body.email else None)


@router.get("/bookings/{reference}/status", summary="get_booking_status")
def get_booking_status(reference: str, booking_context_id: str = Query(...), db: Session = Depends(get_db)):
    return agent_call(booking.get_status, db, reference, booking_context_id)


@router.post("/leads", summary="create_sales_lead")
def create_sales_lead(body: S.LeadIn, db: Session = Depends(get_db)):
    return agent_call(reception.create_lead, db, need=body.need, reason=body.reason, budget=body.budget,
                      consent=body.consent, contact=body.contact, room_context_id=body.room_context_id)


# ---------------------------------------------------------------- traslados y vuelos
@router.post("/transfers/check-offer", summary="check_transfer_offer")
def check_transfer_offer(body: S.TransferOfferIn, db: Session = Depends(get_db)):
    return agent_call(transfers.check_offer, db, body.direction, body.airport, body.flight_number, body.flight_date, body.passengers)


@router.post("/transfers", summary="create_transfer_request")
def create_transfer_request(body: S.AddTransferIn, db: Session = Depends(get_db)):
    return agent_call(transfers.add_transfer_to_confirmed_booking, db, booking_context_id=body.booking_context_id,
                      leg=body.leg.model_dump(), confirmed=body.confirmed)


@router.get("/flights", summary="get_flight_status")
def get_flight_status(number: str, date_: date = Query(alias="date"), airport: str = "MDZ"):
    def run():
        from ..core.responses import ServiceError
        from ..core.timeutil import fmt_local
        try:
            f = flights.get_flight(number, date_, airport)
        except flights.FlightNotFound:
            raise ServiceError("flight_not_found", "No encontré ese vuelo para esa fecha.")
        except flights.FlightProviderUnavailable:
            raise ServiceError("flight_provider_unavailable", "No puedo consultar vuelos ahora. No inventes horarios.")
        return {"number": f.number, "origin": f.origin, "destination": f.destination, "status": f.status,
                "scheduled_departure": fmt_local(f.scheduled_departure_utc), "scheduled_arrival": fmt_local(f.scheduled_arrival_utc),
                "estimated_arrival": fmt_local(f.estimated_arrival_utc), "terminal": f.terminal, "source": f.source,
                "checked_at": fmt_local(f.checked_at), "_message": "Datos del proveedor de vuelos con su fuente y hora de consulta."}
    return agent_call(run)


# ---------------------------------------------------------------- objetos perdidos
@router.post("/guest-stays/search", summary="find_guest_stay")
def find_guest_stay(body: S.GuestStayIn, db: Session = Depends(get_db)):
    return agent_call(lost_items.find_guest_stay, db, body.name, body.document, body.reference, body.room_number)


@router.post("/lost-items", summary="create_lost_item_case")
def create_lost_item_case(body: S.LostCaseIn, db: Session = Depends(get_db)):
    return agent_call(lost_items.create_case, db, name=body.name, document=body.document, reference=body.reference,
                      room_number=body.room_number, category=body.category, brand=body.brand, color=body.color,
                      distinctive_feature=body.distinctive_feature, lost_place=body.lost_place, description=body.description,
                      contact_email=body.contact_email, travel_within_hours=body.travel_within_hours,
                      idempotency_key=body.idempotency_key)


@router.post("/lost-items/{ref}/claimant-code", summary="request_claimant_code")
def request_claimant_code(ref: str, db: Session = Depends(get_db)):
    return agent_call(lost_items.request_claimant_code, db, ref)


@router.post("/claimant-verifications", summary="verify_claimant")
def verify_claimant(body: S.ClaimantVerifyIn, db: Session = Depends(get_db)):
    return agent_call(lost_items.verify_claimant, db, body.case_reference, body.code)


@router.post("/lost-items/{ref}/match", summary="match_found_item")
def match_found_item(ref: str, db: Session = Depends(get_db)):
    return agent_call(lost_items.match_found_item, db, ref)


@router.post("/lost-items/{ref}/status", summary="get_lost_item_status")
def get_lost_item_status(ref: str, db: Session = Depends(get_db)):
    return agent_call(lost_items.case_status_for_agent, db, ref)


# ---------------------------------------------------------------- room service
@router.post("/rooms/validate-context", summary="validate_room_context")
def validate_room_context(body: S.RoomContextIn, db: Session = Depends(get_db)):
    return agent_call(rr.validate_room_context, db, body.room_number, body.pin, body.conversation_id)


@router.post("/room-requests", summary="create_room_request")
def create_room_request(body: S.RoomRequestIn, db: Session = Depends(get_db)):
    return agent_call(rr.create_room_request, db, room_context_id=body.room_context_id, type_=body.type, items=body.items,
                      detail=body.detail, priority=body.priority, priority_reason=body.priority_reason,
                      confirmed=body.confirmed, idempotency_key=body.idempotency_key, conversation_id=body.conversation_id)


@router.post("/room-requests/search", summary="list_room_requests_for_room")
def list_room_requests(body: S.RoomRequestSearchIn, db: Session = Depends(get_db)):
    return agent_call(rr.list_for_room, db, body.room_context_id, body.type, body.reference)


@router.get("/room-requests/{ref}", summary="get_room_request_status")
def get_room_request_status(ref: str, room_context_id: str = Query(...), db: Session = Depends(get_db)):
    return agent_call(rr.status_for_room, db, room_context_id, ref)


@router.post("/room-requests/{ref}/follow-ups", summary="add_room_request_follow_up")
def add_follow_up(ref: str, body: S.FollowUpIn, db: Session = Depends(get_db)):
    return agent_call(rr.add_follow_up, db, room_context_id=body.room_context_id, reference=ref, reason=body.reason,
                      idempotency_key=body.idempotency_key, conversation_id=body.conversation_id,
                      new_priority=body.new_priority, new_priority_reason=body.new_priority_reason)


@router.post("/room-requests/{ref}/amend", summary="amend_room_request")
def amend(ref: str, body: S.AmendIn, db: Session = Depends(get_db)):
    return agent_call(rr.amend_request, db, room_context_id=body.room_context_id, reference=ref, new_items=body.new_items,
                      expected_version=body.expected_version, confirmed=body.confirmed, idempotency_key=body.idempotency_key)


@router.post("/room-requests/{ref}/cancel", summary="cancel_room_request")
def cancel(ref: str, body: S.CancelIn, db: Session = Depends(get_db)):
    return agent_call(rr.cancel_request, db, room_context_id=body.room_context_id, reference=ref, reason=body.reason,
                      expected_version=body.expected_version, confirmed=body.confirmed, idempotency_key=body.idempotency_key)
