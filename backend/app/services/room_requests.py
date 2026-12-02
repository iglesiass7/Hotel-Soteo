"""Room service: contexto de habitación, tickets, asignación atómica, seguimientos y cambios.

Spec 3.4 y 4.4. El agente manda número de habitación; el piso y el equipo los decide el backend.
"""
import logging
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.responses import ServiceError
from ..core.security import public_reference, read_context, sign_context, verify_secret
from ..core.timeutil import fmt_ars, hotel_now, now_utc
from ..models import Booking, Floor, MenuItem, Room, RoomRequest, RoomRequestFollowUp, StaffUser
from . import notify as N

log = logging.getLogger("hotel_soteo.room_requests")

REQUEST_TYPES = {"food", "towels", "housekeeping", "maintenance", "amenities"}
PRIORITIES = {"urgent", "medium", "normal"}
TEAM_LABEL = {"kitchen": "cocina", "room_service": "room service", "housekeeping": "limpieza",
              "maintenance": "mantenimiento", "reception": "recepción", "all": "todo el personal"}


# ---------------------------------------------------------------- contexto de habitación
def _active_stay(db: Session, room: Room) -> Booking | None:
    return db.scalar(select(Booking).where(
        Booking.room_id == room.id, Booking.status == "confirmed_demo_paid", Booking.stay_status == "checked_in",
    ).order_by(Booking.checked_in_at.desc()))


def _floor_or_error(db: Session, room: Room) -> Floor:
    floor = db.get(Floor, room.floor_id) if room.floor_id else None
    if not floor:
        log.error("room_configuration_error: habitación %s sin piso válido (floor_id=%s)", room.number, room.floor_id)
        raise ServiceError("room_configuration_error",
                           "Hay un problema de configuración con esa habitación. No puedo registrar el pedido; ofrecé contactar a recepción.")
    return floor


def validate_room_context(db: Session, room_number: str, conversation_id: str | None) -> dict:
    """Valida que la habitación exista y tenga una estadía activa. Decisión del equipo: sin PIN."""
    room, _booking = _room_with_stay(db, room_number)
    ctx = sign_context("room", {"r": room.id, "b": _booking.id, "c": conversation_id or ""})
    return {"room_context_id": ctx, "room_number": room.number, "valid_minutes": settings.room_context_minutes,
            "_message": f"Habitación {room.number} validada. No leas en voz alta el room_context_id."}


def _room_with_stay(db: Session, room_number: str) -> tuple[Room, Booking]:
    room = db.scalar(select(Room).where(Room.number == str(room_number).strip()))
    if not room or not room.active:
        raise ServiceError("unknown_room", f"La habitación {room_number} no existe. Repetí el número y pedí que lo corrija.")
    booking = _active_stay(db, room)
    if not booking:
        raise ServiceError("room_not_checked_in", "Esa habitación no tiene una estadía activa. Ofrecé contactar a recepción.")
    _floor_or_error(db, room)
    return room, booking


MEAL_CODES = {"breakfast": "desayuno", "lunch": "almuerzo", "dinner": "cena"}

# Franjas de pedidos de comida a la habitación (hora del hotel). Decisión del equipo:
# lo que se pide de 12:00 a 16:59 cuenta como almuerzo y de 17:00 a 22:30 como cena.
# Con eso el backend decide si el pedido está incluido en la reserva (extra almuerzo o cena).
MEAL_WINDOWS = (("lunch", "12:00", "16:59"), ("dinner", "17:00", "22:30"))
INCLUDED = "included_in_plan"  # payment_method de un pedido de comida incluido en la reserva


def meal_windows_text() -> dict:
    return {MEAL_CODES[code]: f"{start}–{end}" for code, start, end in MEAL_WINDOWS}


def current_meal(now: datetime | None = None) -> tuple[str, str, str] | None:
    """(código, desde, hasta) de la franja actual, o None fuera de las franjas."""
    hhmm = (now or hotel_now()).strftime("%H:%M")
    for code, start, end in MEAL_WINDOWS:
        if start <= hhmm <= end:
            return code, start, end
    return None


def _booking_extra_codes(b: Booking) -> set[str]:
    return {e.get("code") for e in (b.extras_json or {}).get("extras") or []}


def _meal_coverage(b: Booking) -> tuple[str | None, bool, str]:
    """Qué comida es un pedido hecho ahora, si está incluida y una frase para el agente."""
    cur = current_meal()
    if not cur:
        return None, False, "Ahora no es horario de almuerzo ni de cena (12:00–22:30)."
    code, start, end = cur
    label = MEAL_CODES[code]
    included = code in _booking_extra_codes(b)
    text = f"Los pedidos de {start} a {end} cuentan como {label}. "
    text += (f"La reserva tiene {label} incluido: el pedido no tiene costo." if included
             else f"La reserva no tiene {label} incluido: el pedido se cobra.")
    return label, included, text


def get_room_stay(db: Session, room_context_id: str | None = None, room_number: str | None = None) -> dict:
    """Datos de la estadía en curso: fechas, categoría, camas, comidas y spa contratados."""
    if room_context_id:
        room, b = room_from_context(db, room_context_id)
    elif room_number:
        room, b = _room_with_stay(db, room_number)
    else:
        raise ServiceError("room_required", "Necesito el número de habitación o el room_context_id.")
    data = b.extras_json or {}
    extras = data.get("extras") or []
    codes = _booking_extra_codes(b)
    meals = {name: code in codes for code, name in MEAL_CODES.items()}
    floor = db.get(Floor, room.floor_id) if room.floor_id else None
    nights = (b.check_out - b.check_in).days
    included = [n for n, v in meals.items() if v]
    cur_meal, cur_included, cur_text = _meal_coverage(b)
    msg = (f"Reserva {b.reference}, habitación {room.number}. "
           + (f"Comidas contratadas: {', '.join(included)}." if included else "No tiene comidas contratadas.")
           + (" Tiene acceso al spa pago." if "spa" in codes else " No tiene spa pago.")
           + f" {cur_text}")
    return {
        "reference": b.reference, "guest_name": b.guest_name, "room_number": room.number,
        "floor": floor.label if floor else None, "room_type": room.room_type.name if room.room_type else None,
        "check_in": b.check_in.isoformat(), "check_out": b.check_out.isoformat(), "nights": nights,
        "adults": b.adults, "children": b.children, "bed": (data.get("bed") or {}).get("label"),
        "meals_included": meals, "spa_included": "spa" in codes,
        "meal_windows": meal_windows_text(), "current_meal": cur_meal, "current_meal_included": cur_included,
        "extras": [{"name": e["name"], "persons": e["persons"], "nights": e["nights"]} for e in extras],
        "transfers": [{"direction": t.get("direction"), "flight_number": t.get("flight_number"),
                       "flight_date": t.get("flight_date")} for t in data.get("transfers") or []],
        "booking_status": b.status, "stay_status": b.stay_status,
        "_message": msg,
    }


def room_from_context(db: Session, room_context_id: str) -> tuple[Room, Booking]:
    data = read_context("room", room_context_id or "", settings.room_context_minutes * 60)
    if not data:
        raise ServiceError("identity_required", "El contexto de habitación no es válido o venció. Pedí de nuevo el número de habitación.")
    room, booking = db.get(Room, data["r"]), db.get(Booking, data["b"])
    if not room or not booking or booking.stay_status != "checked_in" or booking.room_id != room.id:
        raise ServiceError("room_not_checked_in", "La estadía ya no está activa. Derivá a recepción.")
    return room, booking


# ---------------------------------------------------------------- helpers
def _hist(req: RoomRequest, event: str, actor: str, **extra):
    req.history_json = [*(req.history_json or []), {"at": now_utc().isoformat(), "event": event, "actor": actor, **extra}]
    req.updated_at = now_utc()


def _in_window(item: MenuItem) -> bool:
    now = hotel_now().strftime("%H:%M")
    return item.sale_from <= now <= item.sale_until


def _resolve_food_items(db: Session, items: list[dict], check_time: bool = True) -> tuple[list[dict], int, list[str]]:
    if not items:
        raise ServiceError("items_required", "Decime qué platos y cantidades quiere.")
    resolved, total, warnings = [], 0, []
    for it in items:
        qty = int(it.get("quantity") or 1)
        name = (it.get("name") or "").strip()
        mi = db.scalar(select(MenuItem).where(func.lower(MenuItem.name) == name.lower())) if name else None
        if not mi and it.get("menu_item_id"):
            mi = db.get(MenuItem, int(it["menu_item_id"]))
        if not mi:
            raise ServiceError("menu_item_unavailable", f"'{name}' no figura en el menú actual. Consultá get_menu.")
        if not mi.available or mi.stock_qty < qty:
            raise ServiceError("menu_item_unavailable", f"{mi.name} no está disponible en esa cantidad ahora.")
        if check_time and not _in_window(mi):
            raise ServiceError("outside_service_hours", f"{mi.name} se puede pedir de {mi.sale_from} a {mi.sale_until}.")
        if not mi.allergens_verified:
            warnings.append(f"Los alérgenos de {mi.name} no están verificados: si hay alergia, derivá a cocina.")
        resolved.append({"menu_item_id": mi.id, "name": mi.name, "quantity": qty, "unit_cents": mi.price_cents})
        total += mi.price_cents * qty
    return resolved, total, warnings


def _apply_stock(db: Session, items: list[dict], sign: int):
    for it in items:
        if it.get("menu_item_id"):
            mi = db.get(MenuItem, it["menu_item_id"])
            mi.stock_qty += sign * int(it["quantity"])


def _child_delivery(db: Session, req: RoomRequest) -> RoomRequest | None:
    return db.scalar(select(RoomRequest).where(RoomRequest.parent_request_id == req.id, RoomRequest.type == "food_delivery"))


def _effective(db: Session, req: RoomRequest) -> RoomRequest:
    """Para comida: si cocina terminó, el seguimiento va a la entrega."""
    if req.type == "food" and req.status == "ready":
        return _child_delivery(db, req) or req
    return req


def _public_view(db: Session, req: RoomRequest) -> dict:
    eff = _effective(db, req)
    stage = {
        ("food", "pending"): "en cola de cocina", ("food", "in_progress"): "en preparación",
        ("food_delivery", "pending"): "listo, esperando entrega", ("food_delivery", "in_progress"): "en camino",
        ("food_delivery", "completed"): "entregado",
    }.get((eff.type, eff.status), eff.status)
    return {
        "reference": req.reference, "type": req.type, "status": req.status, "stage": stage,
        "items": req.items_json, "total_text": fmt_ars(req.total_cents) if req.total_cents else None,
        "meal": req.meal, "included_in_plan": req.payment_method == INCLUDED,
        "version": req.version, "eta_minutes_from_staff": eff.eta_minutes,
        "change_pending_staff": req.change_status == "pending",
        "created_at_utc": req.created_at.isoformat(),
    }


def _get_room_request(db: Session, room: Room, reference: str) -> RoomRequest:
    req = db.scalar(select(RoomRequest).where(RoomRequest.reference == reference.upper()))
    if not req or req.room_id != room.id:
        raise ServiceError("request_not_found", "No encuentro esa solicitud para esta habitación.")
    return req


def _charge(req: RoomRequest, total: int) -> int:
    """Lo que se registra como cobro: 0 si la comida está incluida en la reserva."""
    return 0 if req.payment_method == INCLUDED else total


# ---------------------------------------------------------------- crear (agente)
def create_room_request(
    db: Session, *, room_context_id: str, type_: str, items: list[dict], detail: str, priority: str,
    priority_reason: str, confirmed: bool, idempotency_key: str, conversation_id: str | None,
) -> dict:
    room, booking = room_from_context(db, room_context_id)
    existing = db.scalar(select(RoomRequest).where(RoomRequest.idempotency_key == idempotency_key))
    if existing:
        return {**_public_view(db, existing), "_message": f"La solicitud {existing.reference} ya estaba registrada."}
    if not confirmed:
        raise ServiceError("confirmation_required", "Resumí el pedido y pedí confirmación antes de registrarlo.")
    type_ = (type_ or "").lower()
    if type_ not in REQUEST_TYPES:
        raise ServiceError("invalid_request_type", "Tipo inválido. Usá food, towels, housekeeping, amenities o maintenance.")
    if type_ == "amenities":
        type_ = "housekeeping"
    if priority not in PRIORITIES:
        raise ServiceError("invalid_priority", "La prioridad debe ser urgent, medium o normal.")
    floor = _floor_or_error(db, room)  # se vuelve a leer rooms.floor_id
    team = N.TEAM_FOR_TYPE[type_]
    total, resolved, warnings = 0, items or [], []
    meal, included, meal_text = None, False, ""
    if type_ == "food":
        resolved, total, warnings = _resolve_food_items(db, items)
        _apply_stock(db, resolved, -1)
        meal, included, meal_text = _meal_coverage(booking)
    req = RoomRequest(
        reference=public_reference("RQ"), room_id=room.id, floor_id=floor.id, booking_id=booking.id, type=type_,
        team=team, description=detail or "", items_json=resolved, total_cents=0 if included else total,
        payment_method=(INCLUDED if included else "to_be_defined") if type_ == "food" else None, meal=meal,
        priority=priority, priority_reason=priority_reason, idempotency_key=idempotency_key,
    )
    db.add(req)
    db.flush()
    _hist(req, "created", "agent", conversation_id=conversation_id, priority=priority)
    N.notify_team(db, team, floor.id, "new_request", f"room_request:{req.id}", priority)
    db.commit()
    msg = f"Solicitud {req.reference} registrada para {TEAM_LABEL[team]}."
    if type_ == "food":
        msg += f" {meal_text}"
    if req.total_cents:
        msg += f" Total {fmt_ars(req.total_cents)} (el método de pago queda a definir)."
    msg += " No digas que alguien ya va en camino."
    return {**_public_view(db, req), "team": TEAM_LABEL[team], "warnings": warnings, "_message": msg}


# ---------------------------------------------------------------- consultar (agente)
def list_for_room(db: Session, room_context_id: str, type_: str | None, reference: str | None) -> dict:
    room, _ = room_from_context(db, room_context_id)
    q = select(RoomRequest).where(RoomRequest.room_id == room.id, RoomRequest.type.not_in(("food_delivery", "review")),
                                  RoomRequest.created_at > now_utc() - timedelta(hours=48))
    if type_:
        q = q.where(RoomRequest.type == ("housekeeping" if type_ == "amenities" else type_))
    if reference:
        q = q.where(RoomRequest.reference == reference.upper())
    reqs = db.scalars(q.order_by(RoomRequest.created_at.desc())).all()
    views = [_public_view(db, r) for r in reqs]
    msg = "No hay solicitudes recientes que coincidan." if not views else (
        f"Hay {len(views)} solicitud(es). Si hay más de una, preguntá cuál es antes de seguir.")
    return {"requests": views, "_message": msg}


def status_for_room(db: Session, room_context_id: str, reference: str) -> dict:
    room, _ = room_from_context(db, room_context_id)
    req = _get_room_request(db, room, reference)
    v = _public_view(db, req)
    msg = f"Estado de {req.reference}: {v['stage']}."
    if v["eta_minutes_from_staff"]:
        msg += f" El personal estimó unos {v['eta_minutes_from_staff']} minutos (es una estimación, no una promesa)."
    return {**v, "_message": msg}


# ---------------------------------------------------------------- seguimiento (agente)
def add_follow_up(db: Session, *, room_context_id: str, reference: str, reason: str, idempotency_key: str,
                  conversation_id: str | None, new_priority: str | None = None, new_priority_reason: str | None = None) -> dict:
    room, _ = room_from_context(db, room_context_id)
    req = _get_room_request(db, room, reference)
    dup = db.scalar(select(RoomRequestFollowUp).where(RoomRequestFollowUp.idempotency_key == idempotency_key))
    count = db.scalar(select(func.count()).select_from(RoomRequestFollowUp).where(RoomRequestFollowUp.room_request_id == req.id))
    if dup:
        return {"reference": req.reference, "follow_up_count": count, "_message": "Ese seguimiento ya estaba registrado."}
    target = _effective(db, req)
    db.add(RoomRequestFollowUp(room_request_id=req.id, conversation_id=conversation_id, reason=reason,
                               observed_status=target.status, idempotency_key=idempotency_key))
    count += 1
    _hist(req, "guest_follow_up", "agent", reason=reason, count=count)
    if new_priority:
        if new_priority not in PRIORITIES:
            raise ServiceError("invalid_priority", "La prioridad debe ser urgent, medium o normal.")
        _hist(target, "priority_changed", "agent", old=target.priority, new=new_priority, reason=new_priority_reason)
        target.priority = new_priority
    resource = f"room_request:{target.id}"
    notified = TEAM_LABEL[target.team]
    if target.status == "completed":
        review = RoomRequest(reference=public_reference("RV"), room_id=req.room_id, floor_id=req.floor_id,
                             booking_id=req.booking_id, parent_request_id=target.id, type="review", team=target.team,
                             description=f"Entrega disputada de {req.reference}: {reason}", priority=target.priority)
        db.add(review)
        db.flush()
        _hist(review, "created", "agent", disputed=req.reference)
        N.notify_team(db, target.team, req.floor_id, "disputed_delivery", f"room_request:{review.id}", target.priority)
        msg = "Figuraba como completado; registré que no lo recibió y el equipo va a revisarlo."
    elif target.status == "pending":
        N.notify_team(db, target.team, target.floor_id, "follow_up", resource, target.priority)
        msg = f"Volví a avisar a {notified}."
    elif target.status == "in_progress":
        assignee = db.get(StaffUser, target.assigned_to) if target.assigned_to else None
        if assignee and assignee.notifications_enabled and N.covers_floor(assignee, target.floor_id):
            N.notify_users(db, [assignee], "follow_up", resource, target.priority)
        else:
            N.notify_supervisors(db, target.team, "follow_up_reassign", resource, target.priority)
        msg = f"Avisé de nuevo a quien está atendiendo el pedido ({notified})."
    else:
        msg = f"La solicitud está en estado {target.status}."
    if count >= 2 and target.status in ("pending", "in_progress"):
        N.notify_supervisors(db, target.team, "follow_up_escalation", resource, target.priority)
    db.commit()
    return {"reference": req.reference, "follow_up_count": count, "observed_status": target.status,
            "team_notified": notified, "_message": msg + " No inventes una hora de entrega."}


# ---------------------------------------------------------------- cambios y cancelaciones (agente)
def _check_change_preconditions(db, room_context_id, reference, expected_version, confirmed, idempotency_key):
    room, _ = room_from_context(db, room_context_id)
    req = _get_room_request(db, room, reference)
    for h in req.history_json or []:
        if h.get("idem") == idempotency_key:
            return req, h.get("result")
    if not confirmed:
        raise ServiceError("confirmation_required", "Resumí el cambio y pedí confirmación antes de aplicarlo.")
    if expected_version != req.version:
        raise ServiceError("request_changed", "La solicitud cambió mientras hablaban. Consultá el estado y confirmá de nuevo.",
                           {"current_version": req.version})
    if req.change_status == "pending":
        raise ServiceError("change_already_pending", "Ya hay un cambio esperando confirmación del personal.")
    return req, None


def amend_request(db: Session, *, room_context_id: str, reference: str, new_items: list[dict], expected_version: int,
                  confirmed: bool, idempotency_key: str) -> dict:
    """`new_items` es el pedido FINAL (cantidades totales). El agente aclara antes «¿en total o más?»."""
    req, prev = _check_change_preconditions(db, room_context_id, reference, expected_version, confirmed, idempotency_key)
    if prev:
        return prev
    eff = _effective(db, req)
    if req.status in ("completed", "cancelled") or (req.type != "food" and eff.status == "completed"):
        result = {"result": "rejected", "_message": "Esa solicitud ya está cerrada; si quiere algo nuevo, se crea otra solicitud."}
    elif req.status == "pending":
        if req.type == "food":
            _apply_stock(db, req.items_json, +1)
            resolved, total, _ = _resolve_food_items(db, new_items)
            _apply_stock(db, resolved, -1)
            req.items_json, req.total_cents = resolved, _charge(req, total)
        else:
            req.items_json = new_items
        req.version += 1
        N.notify_team(db, req.team, req.floor_id, "request_changed", f"room_request:{req.id}", req.priority)
        result = {"result": "applied", "version": req.version, "total_text": fmt_ars(req.total_cents) if req.total_cents else None,
                  "included_in_plan": req.payment_method == INCLUDED,
                  "_message": "Cambio aplicado." + (f" Sigue incluido en la reserva ({req.meal}): sin costo." if req.payment_method == INCLUDED else "")}
    elif req.status == "in_progress":
        if req.type == "food":
            _resolve_food_items(db, new_items)  # valida que exista y haya stock; se aplica al aceptar
        req.pending_change_json = {"items": new_items}
        req.change_status = "pending"
        _notify_assignee_or_supervisor(db, req, "change_requested")
        result = {"result": "pending_staff_confirmation", "_message": "Pedí el cambio; falta que el personal lo confirme."}
    else:  # comida lista o en reparto
        old = {i["name"].lower(): i["quantity"] for i in req.items_json}
        resolved, _, _ = _resolve_food_items(db, new_items)
        additions = [{**i, "quantity": i["quantity"] - old.get(i["name"].lower(), 0)} for i in resolved
                     if i["quantity"] > old.get(i["name"].lower(), 0)]
        removals = any(old.get(i["name"].lower(), 0) > i["quantity"] for i in resolved) or \
            any(name not in {i["name"].lower() for i in resolved} for name in old)
        if additions and not removals:
            extra_items, extra_total, _ = _resolve_food_items(db, additions)
            _apply_stock(db, extra_items, -1)
            extra = RoomRequest(reference=public_reference("RQ"), room_id=req.room_id, floor_id=req.floor_id,
                                booking_id=req.booking_id, parent_request_id=req.id, type="food", team="kitchen",
                                description=f"Adicional de {req.reference}", items_json=extra_items,
                                total_cents=0 if req.payment_method == INCLUDED else extra_total,
                                payment_method=req.payment_method or "to_be_defined", meal=req.meal, priority=req.priority)
            db.add(extra)
            db.flush()
            _hist(extra, "created", "agent", addition_to=req.reference)
            N.notify_team(db, "kitchen", req.floor_id, "new_request", f"room_request:{extra.id}", req.priority)
            result = {"result": "applied", "additional_reference": extra.reference,
                      "total_text": fmt_ars(extra.total_cents) if extra.total_cents else None,
                      "_message": f"El pedido original ya estaba listo; registré los platos adicionales como {extra.reference}."}
        else:
            _create_review(db, req, f"Cambio pedido con la comida ya lista: {new_items}")
            result = {"result": "pending_staff_confirmation",
                      "_message": "La comida ya está preparada o en camino; registré el pedido de cambio para que el equipo lo revise. No prometas que se quitó nada."}
    _hist(req, "amend_requested", "agent", idem=idempotency_key, result=result, new_items=new_items)
    db.commit()
    return result


def cancel_request(db: Session, *, room_context_id: str, reference: str, reason: str, expected_version: int,
                   confirmed: bool, idempotency_key: str) -> dict:
    req, prev = _check_change_preconditions(db, room_context_id, reference, expected_version, confirmed, idempotency_key)
    if prev:
        return prev
    if req.status in ("completed", "cancelled"):
        result = {"result": "rejected", "_message": "Esa solicitud ya está cerrada y no se puede cancelar."}
    elif req.status == "pending":
        req.status = "cancelled"
        if req.type == "food":
            _apply_stock(db, req.items_json, +1)
        req.version += 1
        N.notify_team(db, req.team, req.floor_id, "request_cancelled", f"room_request:{req.id}", req.priority)
        result = {"result": "applied", "_message": "Solicitud cancelada."}
    elif req.status == "in_progress":
        req.pending_change_json = {"cancel": True, "reason": reason}
        req.change_status = "pending"
        _notify_assignee_or_supervisor(db, req, "cancel_requested")
        result = {"result": "pending_staff_confirmation", "_message": "Pedí la cancelación; falta que el personal la confirme."}
    else:
        _create_review(db, req, f"Pedido de cancelación con la comida ya lista: {reason}")
        result = {"result": "pending_staff_confirmation",
                  "_message": "La comida ya está preparada o en camino; registré el pedido para revisión. No confirmes la cancelación."}
    _hist(req, "cancel_requested", "agent", idem=idempotency_key, result=result, reason=reason)
    db.commit()
    return result


def _notify_assignee_or_supervisor(db: Session, req: RoomRequest, type_: str):
    assignee = db.get(StaffUser, req.assigned_to) if req.assigned_to else None
    if assignee and assignee.notifications_enabled:
        N.notify_users(db, [assignee], type_, f"room_request:{req.id}", req.priority)
    else:
        N.notify_supervisors(db, req.team, type_, f"room_request:{req.id}", req.priority)


def _create_review(db: Session, req: RoomRequest, description: str):
    eff = _effective(db, req)
    review = RoomRequest(reference=public_reference("RV"), room_id=req.room_id, floor_id=req.floor_id,
                         booking_id=req.booking_id, parent_request_id=req.id, type="review", team=eff.team,
                         description=description, priority=req.priority)
    db.add(review)
    db.flush()
    N.notify_team(db, eff.team, req.floor_id, "review_requested", f"room_request:{review.id}", req.priority)


# ---------------------------------------------------------------- acciones del personal
def staff_visible(db: Session, user: StaffUser, include_closed: bool = False) -> list[RoomRequest]:
    q = select(RoomRequest)
    if not include_closed:
        q = q.where(RoomRequest.status.in_(("pending", "in_progress", "needs_review")))
    reqs = db.scalars(q.order_by(RoomRequest.created_at.desc()).limit(300)).all()
    return [r for r in reqs if N.can_see_request(user, r)]


def _load_for_staff(db: Session, user: StaffUser, req_id: int) -> RoomRequest:
    req = db.get(RoomRequest, req_id)
    if not req or not N.can_see_request(user, req):
        raise ServiceError("not_found", "Tarea inexistente o fuera de tu cobertura.", http_status=404)
    return req


def claim(db: Session, user: StaffUser, req_id: int) -> RoomRequest:
    req = _load_for_staff(db, user, req_id)
    if not (user.team == req.team or (req.scope == "global" and req.team == "all")):
        raise ServiceError("forbidden", "Esta tarea es de otro equipo.", http_status=403)
    res = db.execute(update(RoomRequest).where(
        RoomRequest.id == req_id, RoomRequest.status == "pending", RoomRequest.assigned_to.is_(None),
    ).values(status="in_progress", assigned_to=user.id, updated_at=now_utc()))
    if res.rowcount != 1:
        db.rollback()
        raise ServiceError("already_claimed", "Otra persona ya tomó esta tarea.", http_status=409)
    db.refresh(req)
    _hist(req, "claimed", f"staff:{user.id}", name=user.name)
    db.commit()
    return req


def release(db: Session, user: StaffUser, req_id: int) -> RoomRequest:
    req = _load_for_staff(db, user, req_id)
    if req.assigned_to != user.id or req.status != "in_progress":
        raise ServiceError("forbidden", "Solo quien tomó la tarea puede devolverla.", http_status=403)
    req.status, req.assigned_to = "pending", None
    _hist(req, "released", f"staff:{user.id}", name=user.name)
    N.notify_team(db, req.team, req.floor_id, "request_released", f"room_request:{req.id}", req.priority)
    db.commit()
    return req


def complete(db: Session, user: StaffUser, req_id: int) -> RoomRequest:
    req = _load_for_staff(db, user, req_id)
    if req.status != "in_progress":
        raise ServiceError("invalid_state", "Solo se puede finalizar una tarea en curso.", http_status=409)
    if req.assigned_to != user.id and not N.is_supervisor_of(user, req.team):
        raise ServiceError("forbidden", "Solo la persona asignada o un encargado puede finalizarla.", http_status=403)
    if req.change_status == "pending":
        raise ServiceError("change_pending", "Hay un cambio pendiente: aceptalo o rechazalo antes de finalizar.", http_status=409)
    if req.type == "food":
        req.status = "ready"
        _hist(req, "ready", f"staff:{user.id}", name=user.name)
        delivery = RoomRequest(reference=f"{req.reference}-E", room_id=req.room_id, floor_id=req.floor_id,
                               booking_id=req.booking_id, parent_request_id=req.id, type="food_delivery",
                               team="room_service", description=f"Entregar pedido {req.reference}",
                               items_json=req.items_json, total_cents=req.total_cents, payment_method=req.payment_method,
                               meal=req.meal, priority=req.priority)
        db.add(delivery)
        db.flush()
        _hist(delivery, "created", "system", from_kitchen=req.reference)
        N.notify_team(db, "room_service", req.floor_id, "delivery_ready", f"room_request:{delivery.id}", req.priority)
    else:
        req.status, req.completed_at = "completed", now_utc()
        _hist(req, "completed", f"staff:{user.id}", name=user.name)
    db.commit()
    return req


def resolve_change(db: Session, user: StaffUser, req_id: int, accept: bool, reason: str | None) -> RoomRequest:
    req = _load_for_staff(db, user, req_id)
    if req.change_status != "pending":
        raise ServiceError("no_change_pending", "No hay cambio pendiente.", http_status=409)
    if req.assigned_to != user.id and not N.is_supervisor_of(user, req.team):
        raise ServiceError("forbidden", "Solo la persona asignada o un encargado resuelve el cambio.", http_status=403)
    change = req.pending_change_json or {}
    if accept:
        if change.get("cancel"):
            req.status = "cancelled"
            if req.type == "food":
                _apply_stock(db, req.items_json, +1)
        else:
            if req.type == "food":
                _apply_stock(db, req.items_json, +1)
                resolved, total, _ = _resolve_food_items(db, change["items"], check_time=False)
                _apply_stock(db, resolved, -1)
                req.items_json, req.total_cents = resolved, _charge(req, total)
            else:
                req.items_json = change["items"]
        req.version += 1
        req.change_status = "accepted"
    else:
        if not reason:
            raise ServiceError("reason_required", "Indicá el motivo por el que no se puede aplicar.", http_status=422)
        req.change_status = "rejected"
    _hist(req, "change_accepted" if accept else "change_rejected", f"staff:{user.id}", change=change, reason=reason)
    req.pending_change_json = None
    db.commit()
    return req


def set_eta(db: Session, user: StaffUser, req_id: int, minutes: int) -> RoomRequest:
    req = _load_for_staff(db, user, req_id)
    req.eta_minutes = minutes
    _hist(req, "eta_set", f"staff:{user.id}", minutes=minutes)
    db.commit()
    return req


def set_priority(db: Session, user: StaffUser, req_id: int, priority: str, reason: str) -> RoomRequest:
    if priority not in PRIORITIES or not reason:
        raise ServiceError("invalid_priority", "Prioridad inválida o sin motivo.", http_status=422)
    req = _load_for_staff(db, user, req_id)
    _hist(req, "priority_changed", f"staff:{user.id}", old=req.priority, new=priority, reason=reason)
    req.priority = priority
    db.commit()
    return req


def create_global_task(db: Session, user: StaffUser, description: str, priority: str = "normal") -> RoomRequest:
    if user.role != "admin" and not user.supervised_teams_json:
        raise ServiceError("forbidden", "Solo un responsable puede crear tareas globales.", http_status=403)
    req = RoomRequest(reference=public_reference("GL"), type="global", team="all", scope="global",
                      description=description, priority=priority)
    db.add(req)
    db.flush()
    _hist(req, "created", f"staff:{user.id}")
    N.notify_team(db, "all", None, "global_task", f"room_request:{req.id}", priority)
    db.commit()
    return req


def staff_view(db: Session, req: RoomRequest) -> dict:
    fu = db.scalars(select(RoomRequestFollowUp).where(RoomRequestFollowUp.room_request_id == req.id)
                    .order_by(RoomRequestFollowUp.created_at)).all()
    last_progress = max((datetime.fromisoformat(h["at"]) for h in req.history_json or []
                         if h["event"] in ("created", "claimed", "ready", "completed")), default=req.created_at)
    return {
        "id": req.id, "reference": req.reference, "type": req.type, "team": req.team,
        "room": req.room.number if req.room else None, "floor_id": req.floor_id, "description": req.description,
        "items": req.items_json, "total_text": fmt_ars(req.total_cents) if req.total_cents else None,
        "meal": req.meal, "included_in_plan": req.payment_method == INCLUDED,
        "priority": req.priority, "priority_reason": req.priority_reason, "status": req.status,
        "assigned_to": req.assigned_to, "eta_minutes": req.eta_minutes, "version": req.version,
        "pending_change": req.pending_change_json, "change_status": req.change_status,
        "follow_up_count": len(fu), "last_follow_up_reason": fu[-1].reason if fu else None,
        "minutes_since_progress": int((now_utc() - last_progress).total_seconds() // 60),
        "parent_request_id": req.parent_request_id, "history": req.history_json, "created_at": req.created_at.isoformat(),
    }
