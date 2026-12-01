"""Recepción: tablero «Hoy», check-in/check-out y leads (spec 3.6, 4.2, 4.6)."""
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..core.responses import ServiceError
from ..core.security import hash_secret, numeric_code, read_context
from ..core.config import settings
from ..core.timeutil import fmt_ars, hotel_today, now_utc
from ..models import Booking, FoundItem, Lead, LostItemCase, StaffUser
from .notify import notify_reception


def booking_view(b: Booking, full: bool = False) -> dict:
    v = {
        "id": b.id, "reference": b.reference, "guest_name": b.guest_name, "room": b.room.number,
        "room_type": b.room.room_type.name, "check_in": b.check_in.isoformat(), "check_out": b.check_out.isoformat(),
        "guests": b.adults + b.children, "status": b.status, "stay_status": b.stay_status,
        "payment": "simulado (demo)" if b.demo_paid_at else "sin pago", "total_text": fmt_ars(b.total_cents, b.currency),
        "hold_expires_at": b.hold_expires_at.isoformat() if b.hold_expires_at else None,
        "transfers_selected": len((b.extras_json or {}).get("transfers", [])),
    }
    if full:
        v.update({"email": b.email, "document_hint": f"***{b.document_last3}", "extras": b.extras_json,
                  "checked_in_at": b.checked_in_at.isoformat() if b.checked_in_at else None,
                  "checked_out_at": b.checked_out_at.isoformat() if b.checked_out_at else None})
    return v


def today_board(db: Session, on: date | None) -> dict:
    from .booking import expire_holds
    expire_holds(db)
    db.commit()
    on = on or hotel_today()
    confirmed = db.scalars(select(Booking).where(Booking.status == "confirmed_demo_paid")).all()
    arrivals = [b for b in confirmed if b.check_in == on and b.stay_status == "expected"]
    in_house = [b for b in confirmed if b.stay_status == "checked_in"]
    departures = [b for b in confirmed if b.check_out == on and b.stay_status == "checked_in"]
    holds = db.scalars(select(Booking).where(Booking.status == "pending_demo_payment")).all()
    pickups = db.scalars(select(LostItemCase).where(LostItemCase.status == "awaiting_pickup")).all()
    reviews = db.scalars(select(LostItemCase).where(LostItemCase.status == "manual_review")).all()
    upgrades = db.scalars(select(Lead).where(Lead.source == "room_service", Lead.status.in_(("new", "pending_followup")))).all()
    return {
        "date": on.isoformat(),
        "arrivals": [booking_view(b) for b in arrivals],
        "in_house": [booking_view(b) for b in in_house],
        "departures": [booking_view(b) for b in departures],
        "unpaid_holds": [booking_view(b) for b in holds],
        "pending_pickups": [{"id": c.id, "reference": c.reference, "custody": c.found_item.custody_location if c.found_item else None}
                            for c in pickups],
        "lost_item_reviews": [{"id": c.id, "reference": c.reference, "priority": c.priority} for c in reviews],
        "upgrade_interests": [{"id": l.id, "booking_id": l.booking_id, "need": l.need} for l in upgrades],
    }


def check_in(db: Session, user: StaffUser, booking_id: int) -> dict:
    pin = numeric_code(4)
    res = db.execute(update(Booking).where(Booking.id == booking_id, Booking.status == "confirmed_demo_paid",
                                           Booking.stay_status == "expected")
                     .values(stay_status="checked_in", checked_in_at=now_utc(), checked_in_by=user.id,
                             room_pin_hash=hash_secret(pin), room_pin_attempts=0))
    if res.rowcount != 1:
        db.rollback()
        raise ServiceError("invalid_state", "Solo se hace check-in de una reserva confirmada que todavía no llegó.", http_status=409)
    db.commit()
    # El PIN se muestra UNA vez a recepción para entregarlo al huésped (demo).
    return {"booking_id": booking_id, "stay_status": "checked_in", "room_pin_once": pin}


def check_out(db: Session, user: StaffUser, booking_id: int) -> dict:
    res = db.execute(update(Booking).where(Booking.id == booking_id, Booking.stay_status == "checked_in")
                     .values(stay_status="checked_out", checked_out_at=now_utc(), checked_out_by=user.id, room_pin_hash=None))
    if res.rowcount != 1:
        db.rollback()
        raise ServiceError("invalid_state", "Solo se hace check-out de un huésped alojado.", http_status=409)
    db.commit()
    return {"booking_id": booking_id, "stay_status": "checked_out"}


def create_lead(db: Session, *, need: str, reason: str | None, budget: str | None, consent: bool,
                contact: str | None, room_context_id: str | None) -> dict:
    booking_id, source = None, "public"
    if room_context_id:
        data = read_context("room", room_context_id, settings.room_context_minutes * 60)
        if not data:
            raise ServiceError("identity_required", "Para registrar una mejora de habitación hace falta la habitación validada.")
        if not consent:
            raise ServiceError("consent_required", "Pedí consentimiento antes de registrar el interés para recepción.")
        booking_id, source = data["b"], "room_service"
    lead = Lead(need=need, reason=reason, budget=budget, consent=consent,
                contact=contact if consent else None,  # sin permiso: resumen anónimo
                booking_id=booking_id, source=source, status="pending_followup" if consent else "new")
    db.add(lead)
    db.flush()
    if source == "room_service":
        notify_reception(db, "upgrade_interest", f"lead:{lead.id}")
    db.commit()
    msg = ("Registré el interés para que recepción consulte cupo y precio; no prometas el cambio." if source == "room_service"
           else "Guardé la consulta con tu permiso de contacto." if consent else "Guardé un resumen anónimo, sin datos de contacto.")
    return {"lead_id": lead.id, "_message": msg}


def found_items_view(db: Session) -> list[dict]:
    return [{"id": i.id, "category": i.category, "brand": i.brand, "color": i.color,
             "distinctive_feature": i.distinctive_feature, "room": i.room.number if i.room else None,
             "place": i.place, "found_at": i.found_at.isoformat(), "custody": i.custody_location, "status": i.status}
            for i in db.scalars(select(FoundItem).order_by(FoundItem.found_at.desc())).all()]


def lost_cases_view(db: Session) -> list[dict]:
    return [{"id": c.id, "reference": c.reference, "claimant": c.claimant_name, "category": c.category,
             "description": {"brand": c.brand, "color": c.color, "distinctive": c.distinctive_feature, "place": c.lost_place},
             "priority": c.priority, "status": c.status, "stay": c.booking.reference if c.booking else None,
             "identity_verified": bool(c.identity_verified_at), "email_verified": bool(c.contact_email_verified_at),
             "found_item_id": c.found_item_id, "created_at": c.created_at.isoformat()}
            for c in db.scalars(select(LostItemCase).order_by(LostItemCase.created_at.desc())).all()]
