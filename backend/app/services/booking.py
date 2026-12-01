"""Disponibilidad, cotización, pre-reserva (hold), checkout simulado y estado (spec 3.2 y 4.1).

Invariante: nunca hay dos reservas activas sobre la misma habitación y noches.
"""
import secrets
from datetime import date, timedelta

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.responses import ServiceError
from ..core.security import (
    document_lookup_hash, hash_secret, normalize_document, public_reference, random_token,
    read_context, sign_context,
)
from ..core.timeutil import fmt_ars, hotel_today, now_utc
from ..models import Booking, Quote, Room, RoomType
from . import mailer
from .notify import notify_reception
from .hotel_info import beds_view

ACTIVE_STATUSES = ("pending_demo_payment", "confirmed_demo_paid")


def expire_holds(db: Session) -> int:
    """Vence holds sin pago. Se llama al consultar/crear; no depende de que el agente vuelva."""
    res = db.execute(
        update(Booking)
        .where(Booking.status == "pending_demo_payment", Booking.hold_expires_at < now_utc())
        .values(status="expired", checkout_token_hash=None)
    )
    return res.rowcount or 0


def _overlap_filter(check_in: date, check_out: date):
    # Intervalos [check_in, check_out): se solapan si a.in < b.out y b.in < a.out
    return and_(Booking.check_in < check_out, check_in < Booking.check_out, Booking.status.in_(ACTIVE_STATUSES))


def free_rooms(db: Session, room_type_id: int, check_in: date, check_out: date) -> list[Room]:
    busy = select(Booking.room_id).where(_overlap_filter(check_in, check_out))
    return list(db.scalars(
        select(Room).where(Room.room_type_id == room_type_id, Room.active.is_(True), Room.id.not_in(busy))
        .order_by(Room.number)
    ).all())


def _validate_dates(check_in: date, check_out: date):
    today = hotel_today()
    if check_in < today:
        raise ServiceError("invalid_dates", "La fecha de entrada ya pasó. Pedí una fecha desde hoy en adelante.")
    if check_out <= check_in:
        raise ServiceError("invalid_dates", "La salida tiene que ser posterior a la entrada.")
    if (check_out - check_in).days > 30:
        raise ServiceError("invalid_dates", "Para estadías de más de 30 noches derivá a recepción.")


def search_availability(db: Session, check_in: date, check_out: date, adults: int, children: int) -> dict:
    _validate_dates(check_in, check_out)
    guests = adults + children
    if adults < 1 or guests > 6:
        raise ServiceError("invalid_guests", "Necesito al menos un adulto y como máximo 6 huéspedes por reserva.")
    expire_holds(db)
    nights = (check_out - check_in).days
    options = []
    for rt in db.scalars(select(RoomType).order_by(RoomType.nightly_rate_cents)).all():
        if rt.capacity < guests:
            continue
        left = len(free_rooms(db, rt.id, check_in, check_out))
        if left == 0:
            continue
        total = rt.nightly_rate_cents * nights
        q = Quote(id=f"q_{secrets.token_hex(6)}", room_type_id=rt.id, check_in=check_in, check_out=check_out,
                  guest_count=guests, total_cents=total, expires_at=now_utc() + timedelta(minutes=settings.quote_minutes))
        db.add(q)
        options.append({
            "quote_id": q.id, "room_type": rt.name, "amenities": rt.amenities_json, "beds": beds_view(rt), "nights": nights,
            "total_cents": total, "total_text": fmt_ars(total, rt.currency), "currency": rt.currency,
            "taxes": "incluidos (tarifa de demostración)", "rooms_left": left, "breakfast_included": False,
        })
    db.commit()
    if not options:
        raise ServiceError("no_availability", "No hay habitaciones disponibles para esas fechas y cantidad de huéspedes.")
    expires = now_utc() + timedelta(minutes=settings.quote_minutes)
    resumen = "; ".join(f"{o['room_type']} {o['total_text']} total ({o['rooms_left']} disponibles)" for o in options)
    from .extras import catalog_view
    return {
        "check_in": check_in.isoformat(), "check_out": check_out.isoformat(), "nights": nights,
        "guests": guests, "options": options, "quote_expires_at_utc": expires.isoformat(),
        "policy": "Pre-reserva válida 30 minutos hasta completar el pago de demostración.",
        "extras_catalog": catalog_view(db),
        "_message": (f"Opciones para {nights} noche(s), solo alojamiento: {resumen}. La cotización vale {settings.quote_minutes} minutos. "
                     "Desayuno, almuerzo, cena y spa NO están incluidos: se pueden agregar con cargo (extras_catalog). "
                     "Para decir el total con extras usá price_booking."),
    }


def _valid_quote(db: Session, quote_id: str) -> Quote:
    quote = db.get(Quote, quote_id)
    if not quote:
        raise ServiceError("quote_expired", "No encuentro esa cotización. Hay que volver a cotizar.")
    if quote.expires_at < now_utc():
        raise ServiceError("quote_expired", "La cotización venció. Volvé a consultar disponibilidad para confirmar el precio actual.")
    nights = (quote.check_out - quote.check_in).days
    if quote.room_type.nightly_rate_cents * nights != quote.total_cents:
        raise ServiceError("price_changed", "La tarifa cambió desde la cotización. Recotizá antes de seguir.")
    return quote


def price_booking(db: Session, *, quote_id: str, extras: list[dict] | None, transfers: list[dict] | None) -> dict:
    """Desglose y total final ANTES de crear la pre-reserva. No escribe nada."""
    from .extras import price_extras
    from .transfers import revalidate_leg
    quote = _valid_quote(db, quote_id)
    nights = (quote.check_out - quote.check_in).days
    extra_lines, extras_total = price_extras(db, extras, nights, quote.guest_count)
    legs = [revalidate_leg(db, t) for t in transfers or []]
    transfer_total = sum(l["price_cents"] for l in legs)
    total = quote.total_cents + extras_total + transfer_total
    partes = [f"{quote.room_type.name} {fmt_ars(quote.total_cents)}"] + \
             [f"{l['name']} ({l['persons']} pers. x {nights} noche/s) {l['subtotal_text']}" for l in extra_lines] + \
             [f"traslado {l['flight_number']} {fmt_ars(l['price_cents'])}" for l in legs]
    result = {
        "room_type": quote.room_type.name, "nights": nights, "room_total_text": fmt_ars(quote.total_cents),
        "extras": extra_lines, "transfers": [{"flight": l["flight_number"], "price_text": fmt_ars(l["price_cents"])} for l in legs],
        "total_cents": total, "total_text": fmt_ars(total),
        "_message": "Desglose: " + "; ".join(partes) + f". Total final {fmt_ars(total)}. Leé este total y pedí confirmación.",
    }
    db.rollback()  # solo lectura: descarta cualquier cambio de la transacción
    return result


def create_hold(
    db: Session, *, quote_id: str, guest_name: str, document: str, email: str, confirmed: bool,
    idempotency_key: str, conversation_id: str | None, transfers: list[dict] | None = None,
    extras: list[dict] | None = None, bed_preference: str | None = None,
) -> dict:
    if not confirmed:
        raise ServiceError("confirmation_required", "Antes de crear la pre-reserva resumí los datos y pedí confirmación explícita.")
    existing = db.scalar(select(Booking).where(Booking.idempotency_key == idempotency_key))
    if existing:
        return _hold_result(existing, conversation_id or existing.conversation_id or "")
    expire_holds(db)
    quote = _valid_quote(db, quote_id)
    rt = quote.room_type
    nights = (quote.check_out - quote.check_in).days
    from .extras import price_extras
    extra_lines, extras_total = price_extras(db, extras, nights, quote.guest_count)
    bed = resolve_bed_preference(rt, bed_preference)
    rooms = free_rooms(db, rt.id, quote.check_in, quote.check_out)
    if not rooms:
        raise ServiceError("no_availability", "Se ocupó la última habitación de esa categoría. Ofrecé otra categoría o fechas.")

    # Traslados elegidos: se revalidan dentro de la misma transacción.
    from .transfers import revalidate_leg  # import local para evitar ciclo
    legs = []
    transfer_total = 0
    for t in transfers or []:
        leg = revalidate_leg(db, t)
        legs.append(leg)
        transfer_total += leg["price_cents"]

    doc = normalize_document(document)
    booking = Booking(
        reference=public_reference("SOT"), quote_id=quote.id, room_id=rooms[0].id,
        guest_name=guest_name.strip(), document_lookup_hash=document_lookup_hash(doc), document_last3=doc[-3:],
        email=email.strip().lower(), check_in=quote.check_in, check_out=quote.check_out,
        adults=quote.guest_count, children=0,
        extras_json={**({"transfers": legs} if legs else {}), **({"extras": extra_lines} if extra_lines else {}),
                     **({"bed": bed} if bed else {})},
        total_cents=quote.total_cents + transfer_total + extras_total, currency=rt.currency, status="pending_demo_payment",
        hold_expires_at=now_utc() + timedelta(minutes=settings.hold_minutes),
        conversation_id=conversation_id, idempotency_key=idempotency_key,
    )
    db.add(booking)
    db.commit()
    return _hold_result(booking, conversation_id or "")


BED_ALIASES = {"matrimonial": "matrimonial", "doble": "matrimonial", "juntas": "matrimonial",
               "separadas": "separadas", "individuales": "separadas", "twin": "separadas", "king": "king"}


def resolve_bed_preference(rt, pref: str | None) -> dict | None:
    choices = (rt.beds_json or {}).get("choices") or {}
    if not choices:
        return None
    if not pref:
        if len(choices) == 1:
            code = next(iter(choices))
            return {"code": code, "label": choices[code]}
        return None  # sin preferencia: la asigna recepción
    code = BED_ALIASES.get(pref.strip().lower(), pref.strip().lower())
    if code not in choices:
        raise ServiceError("invalid_bed_preference",
                           f"La {rt.name} se ofrece con: {', '.join(choices.values())}. Preguntá cuál prefiere.")
    return {"code": code, "label": choices[code]}


def _hold_result(b: Booking, conversation_id: str) -> dict:
    ctx = sign_context("booking", {"b": b.id, "c": conversation_id})
    return {
        "reference": b.reference, "booking_context_id": ctx, "status": b.status,
        "total_cents": b.total_cents, "total_text": fmt_ars(b.total_cents, b.currency),
        "hold_expires_at_utc": b.hold_expires_at.isoformat() if b.hold_expires_at else None,
        "check_in": b.check_in.isoformat(), "check_out": b.check_out.isoformat(),
        "transfers": [{"direction": t["direction"], "flight": t["flight_number"], "price_text": fmt_ars(t["price_cents"])}
                      for t in (b.extras_json or {}).get("transfers", [])],
        "extras": [{"name": e["name"], "persons": e["persons"], "subtotal_text": e["subtotal_text"]}
                   for e in (b.extras_json or {}).get("extras", [])],
        "beds": ((b.extras_json or {}).get("bed") or {}).get("label"),
        "_message": (f"Pre-reserva {b.reference} creada por {fmt_ars(b.total_cents, b.currency)}. "
                     f"Vence en {settings.hold_minutes} minutos si no se completa el pago de demostración. "
                     "No leas en voz alta el booking_context_id."),
    }


def booking_from_context(db: Session, booking_context_id: str, reference: str | None = None) -> Booking:
    data = read_context("booking", booking_context_id or "", settings.booking_context_minutes * 60)
    if not data:
        raise ServiceError("identity_required", "No tengo un contexto válido de esta reserva en la conversación. Derivá a recepción para verificar identidad.")
    b = db.get(Booking, data["b"])
    if not b or (reference and b.reference != reference.upper()):
        raise ServiceError("identity_required", "La referencia no coincide con la reserva de esta conversación.")
    return b


def send_payment_email(db: Session, booking_context_id: str, email: str | None) -> dict:
    expire_holds(db)
    b = booking_from_context(db, booking_context_id)
    if b.status != "pending_demo_payment":
        raise ServiceError("invalid_state", f"La reserva está en estado {b.status}; no corresponde enviar enlace de pago.")
    if email and email.strip().lower() != b.email:
        b.email = email.strip().lower()  # corrección de dictado dentro de la misma conversación
    token = random_token()
    b.checkout_token_hash = hash_secret(token)
    link = f"{settings.public_base_url}/checkout/{token}"
    html = mailer.wrap_html(
        f"Tu pre-reserva {b.reference}",
        f"<p>Hola {b.guest_name}, guardamos tu habitación {b.room.room_type.name} del "
        f"{b.check_in:%d/%m/%Y} al {b.check_out:%d/%m/%Y}.</p>"
        + "".join(f"<p>+ {e['name']} ({e['persons']} pers.): {e['subtotal_text']}</p>" for e in (b.extras_json or {}).get("extras", []))
        + (f"<p>Camas: {((b.extras_json or {}).get('bed') or {}).get('label')}</p>" if (b.extras_json or {}).get("bed") else "")
        + f"<p>Total: <b>{fmt_ars(b.total_cents, b.currency)}</b></p>"
        f"<p><a href='{link}' style='background:#7a5c2e;color:#fff;padding:10px 18px;border-radius:6px;"
        f"text-decoration:none'>Ir al pago de demostración</a></p>"
        f"<p><b>Es un pago simulado: no se cobrará dinero.</b> El enlace vence con la pre-reserva.</p>",
    )
    delivery = mailer.send_tracked(db, kind="payment_link", to=b.email, subject=f"Hotel Soteo · Pre-reserva {b.reference}",
                                   html=html, booking_id=b.id)
    db.commit()
    if not mailer.delivered(delivery):
        raise ServiceError("email_delivery_failed", "No se pudo enviar el correo. No digas que se envió; ofrecé revisar la dirección o reintentar.",
                           {"delivery_status": delivery.status})
    if delivery.status == "console":
        msg = ("MODO DEMO SIN CORREO REAL: el correo NO salió (no hay proveedor configurado). No digas «te envié "
               "el correo». Decí que en esta demo el enlace de pago lo abre quien presenta, desde el sistema.")
    else:
        msg = "El proveedor aceptó el correo con el enlace de pago de demostración. Pedile que lo abra y pulse «Pagar»."
    return {"delivery_status": delivery.status, "email_mode": settings.email_mode, "_message": msg}


def checkout_view(db: Session, token: str) -> Booking:
    expire_holds(db)
    db.commit()
    b = db.scalar(select(Booking).where(Booking.checkout_token_hash == hash_secret(token)))
    if not b:
        # Token ya consumido: buscar una reserva pagada con ese token no es posible (se borra el hash),
        # así que devolvemos error genérico sin datos personales.
        raise ServiceError("invalid_token", "Enlace inválido o vencido.", http_status=404)
    return b


def simulate_payment(db: Session, token: str) -> Booking:
    """Atómico e idempotente: el segundo clic devuelve el mismo resultado."""
    expire_holds(db)
    th = hash_secret(token)
    b = db.scalar(select(Booking).where(Booking.checkout_token_hash == th))
    if not b:
        raise ServiceError("invalid_token", "Enlace inválido o vencido.", http_status=404)
    if b.status == "confirmed_demo_paid":
        db.commit()
        return b
    if b.status != "pending_demo_payment":
        db.commit()
        raise ServiceError("hold_expired", "La pre-reserva venció y el cupo quedó libre.", http_status=409)
    res = db.execute(
        update(Booking).where(Booking.id == b.id, Booking.status == "pending_demo_payment")
        .values(status="confirmed_demo_paid", demo_paid_at=now_utc(), stay_status="expected", hold_expires_at=None)
    )
    if res.rowcount == 1:
        db.refresh(b)
        from .transfers import create_requests_from_booking
        create_requests_from_booking(db, b)
        notify_reception(db, "booking_confirmed", f"booking:{b.reference}")
    db.commit()
    return b


def get_status(db: Session, reference: str, booking_context_id: str) -> dict:
    expire_holds(db)
    db.commit()
    b = booking_from_context(db, booking_context_id, reference)
    msg = {
        "confirmed_demo_paid": f"La reserva {b.reference} está confirmada (pago de demostración registrado).",
        "pending_demo_payment": f"La reserva {b.reference} sigue pendiente: todavía no se registró el clic en «Pagar».",
        "expired": f"La pre-reserva {b.reference} venció sin pago; el cupo se liberó.",
        "cancelled": f"La reserva {b.reference} está cancelada.",
    }[b.status]
    return {"reference": b.reference, "status": b.status, "_message": msg}


def find_bookings_for_claim(db: Session, name: str, document: str, reference: str | None, room_number: str | None) -> list[Booking]:
    from ..core.security import normalize_name
    q = select(Booking).where(Booking.document_lookup_hash == document_lookup_hash(document),
                              Booking.status.in_(("confirmed_demo_paid",)))
    candidates = [b for b in db.scalars(q).all() if normalize_name(b.guest_name) == normalize_name(name)]
    if reference:
        narrowed = [b for b in candidates if b.reference == reference.upper()]
        candidates = narrowed or candidates
    if room_number and len(candidates) > 1:
        narrowed = [b for b in candidates if b.room.number == str(room_number)]
        candidates = narrowed or candidates
    return candidates


def search_bookings(db: Session, text: str | None) -> list[Booking]:
    q = select(Booking).order_by(Booking.created_at.desc()).limit(100)
    if text:
        t = text.strip()
        like = f"%{t}%"
        q = select(Booking).where(or_(Booking.reference.ilike(like), Booking.guest_name.ilike(like),
                                      Booking.document_lookup_hash == document_lookup_hash(t))).limit(100)
    return list(db.scalars(q).all())
