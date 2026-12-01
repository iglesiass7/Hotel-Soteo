"""Traslado aeroportuario con combis compartidas (spec 3.5 y 4.5).

Tiempos guardados en UTC naive; ventanas de servicio en hora local del hotel.
Algoritmo de demo: ordena por horario y coloca en la primera combi compatible (greedy).
No pretende una optimización global.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.responses import ServiceError
from ..core.timeutil import fmt_ars, fmt_local, now_utc, to_local
from ..integrations import flights
from ..models import Booking, HotelContent, StaffUser, TransferRequest, TransferRun
from . import mailer
from .booking import booking_from_context, expire_holds

DIRECTIONS = ("airport_to_hotel", "hotel_to_airport")
ACTIVE_REQ = ("requested", "assigned", "confirmed")


def _cfg_row(db: Session) -> HotelContent:
    row = db.scalar(select(HotelContent).where(HotelContent.slug == "transfer"))
    if not row:
        raise ServiceError("service_unavailable", "El servicio de traslado no está configurado.")
    return row


def cfg(db: Session) -> dict:
    return _cfg_row(db).details_json


def _in_windows(local_dt: datetime, windows: list[list[str]]) -> bool:
    hhmm = local_dt.strftime("%H:%M")
    return any(a <= hhmm <= b for a, b in windows)


def _day_status(c: dict, service_date: date, direction: str) -> tuple[bool, list, str | None]:
    override = (c.get("date_overrides") or {}).get(f"{service_date.isoformat()}:{direction}")
    enabled = c.get("default_enabled", True) if override is None else override.get("enabled", True)
    windows = (override or {}).get("windows") or c["windows"][direction]
    return bool(enabled), windows, (override or {}).get("reason")


def used_capacity(db: Session, service_date: date, direction: str) -> int:
    expire_holds(db)
    used = sum(r.passengers for r in db.scalars(select(TransferRequest).where(
        TransferRequest.service_date == service_date, TransferRequest.direction == direction,
        TransferRequest.status.in_(ACTIVE_REQ))).all())
    # Los holds vigentes apartan cupo diario mientras no vencen.
    for b in db.scalars(select(Booking).where(Booking.status == "pending_demo_payment")).all():
        for leg in (b.extras_json or {}).get("transfers", []):
            if leg["direction"] == direction and leg["service_date"] == service_date.isoformat():
                used += leg["passengers"]
    return used


def _compute(db: Session, direction: str, airport: str, flight_number: str, flight_date: date, passengers: int) -> dict:
    """Núcleo compartido por check_offer y revalidate_leg. Devuelve dict con available/motivo/precio."""
    if direction not in DIRECTIONS:
        raise ServiceError("invalid_direction", "Dirección inválida: airport_to_hotel u hotel_to_airport.")
    if passengers < 1 or passengers > 16:
        raise ServiceError("invalid_passengers", "Cantidad de pasajeros inválida.")
    c = cfg(db)
    if airport.upper() != c.get("airport", "MDZ"):
        return {"available": False, "reason": "airport_not_served",
                "message": f"El traslado solo cubre el aeropuerto {c.get('airport', 'MDZ')}."}
    try:
        f = flights.get_flight(flight_number, flight_date, airport.upper())
    except flights.FlightNotFound:
        raise ServiceError("flight_not_found", "No encontré ese vuelo para esa fecha. Pedí que confirme número y fecha.")
    except flights.FlightProviderUnavailable:
        raise ServiceError("flight_provider_unavailable",
                           "No puedo verificar el vuelo ahora. No ofrezcas traslado ni precio; se puede seguir sin traslado o pedir revisión a recepción.")
    if direction == "airport_to_hotel":
        if f.destination != airport.upper():
            raise ServiceError("flight_not_found", "Ese vuelo no llega a Mendoza en esa fecha.")
        flight_time = f.estimated_arrival_utc or f.scheduled_arrival_utc
        target = flight_time + timedelta(minutes=c["terminal_exit_minutes"])  # cuándo puede subir a la combi
    else:
        if f.origin != airport.upper():
            raise ServiceError("flight_not_found", "Ese vuelo no sale de Mendoza en esa fecha.")
        flight_time = f.estimated_departure_utc or f.scheduled_departure_utc
        target = flight_time - timedelta(minutes=c["airport_buffer_minutes"] + c["travel_minutes"])  # salida máx. del hotel
    target_local = to_local(target)
    service_date = target_local.date()
    enabled, windows, reason = _day_status(c, service_date, direction)
    base = {
        "direction": direction, "airport": airport.upper(), "flight_number": f.number, "flight_date": flight_date.isoformat(),
        "passengers": passengers, "service_date": service_date.isoformat(),
        "flight_time_utc": flight_time.isoformat(), "flight_time_text": fmt_local(flight_time),
        "target_time_utc": target.isoformat(), "target_time_text": fmt_local(target),
        "terminal": f.terminal, "flight_source": f.source, "flight_checked_at": f.checked_at.isoformat(),
        "offer_version": c.get("offer_version", 1),
    }
    if not enabled:
        return {**base, "available": False, "reason": "service_unavailable",
                "message": f"Disculpá, ese día ({service_date:%d/%m}) el hotel no tiene traslado disponible."}
    if not _in_windows(target_local, windows):
        return {**base, "available": False, "reason": "outside_service_hours",
                "message": "El horario de ese vuelo queda fuera de la ventana del traslado. No ofrezcas ni cotices."}
    if used_capacity(db, service_date, direction) + passengers > c["daily_capacity"]:
        return {**base, "available": False, "reason": "no_transfer_capacity",
                "message": "No queda cupo de traslado para ese día."}
    price = c["price_per_person_cents"] * passengers
    return {**base, "available": True, "reason": None, "price_cents": price, "currency": c.get("currency", "ARS"),
            "price_text": fmt_ars(price, c.get("currency", "ARS")),
            "message": (f"Traslado disponible por {fmt_ars(price)} en total para {passengers} pasajero(s). "
                        "Es una solicitud sujeta a confirmación de la combi; la hora exacta llega por correo.")}


def check_offer(db: Session, direction: str, airport: str, flight_number: str, flight_date: date, passengers: int) -> dict:
    out = _compute(db, direction, airport, flight_number, flight_date, passengers)
    db.commit()
    out["_message"] = out.pop("message")
    return out


def revalidate_leg(db: Session, leg: dict) -> dict:
    out = _compute(db, leg["direction"], leg.get("airport", "MDZ"), leg["flight_number"],
                   date.fromisoformat(str(leg["flight_date"])), int(leg["passengers"]))
    if not out["available"]:
        raise ServiceError(out["reason"] if out["reason"] != "outside_service_hours" else "service_unavailable",
                           out["message"] + " ¿Querés seguir con la reserva sin traslado?")
    if leg.get("offer_version") is not None and int(leg["offer_version"]) != out["offer_version"]:
        raise ServiceError("price_changed", "La oferta de traslado cambió. Volvé a consultarla y confirmá el nuevo precio.")
    if leg.get("price_cents") is not None and int(leg["price_cents"]) != out["price_cents"]:
        raise ServiceError("price_changed", f"El precio del traslado ahora es {out['price_text']}. Pedí nueva confirmación.")
    return {k: out[k] for k in ("direction", "airport", "flight_number", "flight_date", "passengers", "service_date",
                                "flight_time_utc", "target_time_utc", "terminal", "flight_source", "price_cents",
                                "offer_version")}


def _request_from_leg(booking: Booking, leg: dict) -> TransferRequest:
    return TransferRequest(
        booking_id=booking.id, direction=leg["direction"], service_date=date.fromisoformat(leg["service_date"]),
        airport=leg["airport"], terminal=leg.get("terminal"), flight_number=leg["flight_number"],
        flight_date=date.fromisoformat(leg["flight_date"]), passengers=leg["passengers"],
        flight_scheduled_at=datetime.fromisoformat(leg["flight_time_utc"]),
        flight_estimated_at=datetime.fromisoformat(leg["flight_time_utc"]),
        flight_provider=leg.get("flight_source"), flight_checked_at=now_utc(),
        target_time_at=datetime.fromisoformat(leg["target_time_utc"]), quoted_price_cents=leg["price_cents"],
        offer_version=leg.get("offer_version", 1), status="requested",
    )


def create_requests_from_booking(db: Session, booking: Booking) -> int:
    """Se llama al confirmar el pago simulado. Crea las solicitudes UNA sola vez."""
    if db.scalar(select(TransferRequest.id).where(TransferRequest.booking_id == booking.id)):
        return 0
    legs = (booking.extras_json or {}).get("transfers", [])
    for leg in legs:
        db.add(_request_from_leg(booking, leg))
    db.flush()
    return len(legs)


def add_transfer_to_confirmed_booking(db: Session, *, booking_context_id: str, leg: dict, confirmed: bool) -> dict:
    if not confirmed:
        raise ServiceError("confirmation_required", "Confirmá el trayecto y el precio adicional antes de registrarlo.")
    b = booking_from_context(db, booking_context_id)
    if b.status != "confirmed_demo_paid":
        raise ServiceError("invalid_state", "El traslado se agrega después a una reserva confirmada; esta todavía no lo está.")
    checked = revalidate_leg(db, leg)
    req = _request_from_leg(b, checked)
    db.add(req)
    extras = dict(b.extras_json or {})
    extras["transfers"] = [*extras.get("transfers", []), {**checked, "added_after_confirmation": True}]
    b.extras_json = extras
    b.total_cents += checked["price_cents"]
    db.commit()
    return {"transfer_request_id": req.id, "status": req.status,
            "_message": f"Solicitud de traslado registrada (adicional simulado {fmt_ars(checked['price_cents'])}). La combi y la hora se confirman por correo."}


# ---------------------------------------------------------------- agrupación
def _req_time(r: TransferRequest) -> datetime:
    return r.target_time_at


def _fits(run_reqs: list[TransferRequest], r: TransferRequest, c: dict, capacity: int) -> bool:
    if sum(x.passengers for x in run_reqs) + r.passengers > capacity:
        return False
    if run_reqs and (run_reqs[0].airport != r.airport or (r.terminal and run_reqs[0].terminal and r.terminal != run_reqs[0].terminal)):
        return False
    times = [_req_time(x) for x in run_reqs] + [_req_time(r)]
    return (max(times) - min(times)) <= timedelta(minutes=c["max_wait_minutes"])


def _run_departure(reqs: list[TransferRequest], direction: str) -> datetime:
    times = [_req_time(x) for x in reqs]
    # Llegadas: la combi sale cuando puede subir el último. Salidas: cuando debe salir el más apurado.
    return max(times) if direction == "airport_to_hotel" else min(times)


def propose_runs(db: Session, service_date: date, direction: str) -> list[TransferRun]:
    c = cfg(db)
    for run in db.scalars(select(TransferRun).where(TransferRun.service_date == service_date,
                                                    TransferRun.direction == direction, TransferRun.status == "draft")).all():
        for r in db.scalars(select(TransferRequest).where(TransferRequest.run_id == run.id)).all():
            r.run_id, r.status = None, "requested"
        db.delete(run)
    db.flush()
    pending = db.scalars(select(TransferRequest).where(
        TransferRequest.service_date == service_date, TransferRequest.direction == direction,
        TransferRequest.status == "requested", TransferRequest.run_id.is_(None),
        TransferRequest.flight_unverified.is_(False))).all()
    groups: list[list[TransferRequest]] = []
    for r in sorted(pending, key=_req_time):
        for g in groups:
            if _fits(g, r, c, c["vehicle_capacity"]):
                g.append(r)
                break
        else:
            groups.append([r])
    runs = []
    for g in groups:
        dep = _run_departure(g, direction)
        run = TransferRun(direction=direction, airport=g[0].airport, terminal=g[0].terminal, service_date=service_date,
                          departure_at=dep, arrival_at=dep + timedelta(minutes=c["travel_minutes"]),
                          capacity=c["vehicle_capacity"], status="draft")
        db.add(run)
        db.flush()
        for r in g:
            r.run_id, r.status = run.id, "assigned"
        runs.append(run)
    db.commit()
    return runs


def _overlaps(db: Session, run: TransferRun) -> bool:
    others = db.scalars(select(TransferRun).where(TransferRun.status.in_(("confirmed", "en_route")), TransferRun.id != run.id)).all()
    for o in others:
        same = (run.vehicle and o.vehicle == run.vehicle) or (run.driver and o.driver == run.driver)
        if same and o.departure_at < run.arrival_at and run.departure_at < (o.arrival_at or o.departure_at):
            return True
    return False


def _send_run_emails(db: Session, run: TransferRun, kind: str, old_departure: datetime | None = None) -> list[str]:
    statuses = []
    for r in db.scalars(select(TransferRequest).where(TransferRequest.run_id == run.id, TransferRequest.status != "cancelled")).all():
        b = r.booking
        if run.direction == "airport_to_hotel":
            detail = (f"<p>Vuelo <b>{r.flight_number}</b> · {r.service_date:%d/%m/%Y}</p>"
                      f"<p>Punto de encuentro: hall de arribos, terminal {run.terminal or 'principal'} (aeropuerto {run.airport}).</p>"
                      f"<p>Hora de recogida: <b>{fmt_local(run.departure_at)}</b></p>")
        else:
            detail = (f"<p>Vuelo <b>{r.flight_number}</b></p><p>Salida desde la recepción del hotel: <b>{fmt_local(run.departure_at)}</b></p>"
                      f"<p>Llegada prevista al aeropuerto: {fmt_local(run.arrival_at)}</p>")
        if old_departure:
            detail = f"<p>Hora anterior: <s>{fmt_local(old_departure)}</s></p>" + detail
        body = (f"<p>Reserva {b.reference} · referencia de traslado TR-{r.id}</p>{detail}"
                "<p>Consultamos el estado de tu vuelo. Si detectamos un cambio que afecte el traslado, revisaremos el horario y te avisaremos por correo.</p>")
        title = {"transfer_confirmed": "Tu traslado está confirmado", "transfer_updated": "Cambió la hora de tu traslado",
                 "transfer_still_valid": "Tu traslado sigue vigente"}[kind]
        d = mailer.send_tracked(db, kind=kind, to=b.email, subject=f"Hotel Soteo · {title}", html=mailer.wrap_html(title, body),
                                booking_id=b.id, transfer_request_id=r.id, schedule_version=run.schedule_version)
        statuses.append(d.status)
    return statuses


def confirm_run(db: Session, run_id: int, vehicle: str, driver: str, departure_local: datetime | None,
                driver_user_id: int | None = None) -> dict:
    run = db.get(TransferRun, run_id)
    if not run:
        raise ServiceError("not_found", "Salida inexistente.", http_status=404)
    if run.status == "confirmed":  # doble clic: no reenvía
        return {"run_id": run.id, "status": run.status, "emails": "already_sent"}
    if run.status != "draft":
        raise ServiceError("invalid_state", "Solo se confirma una salida en borrador.", http_status=409)
    if not vehicle or not driver:
        raise ServiceError("vehicle_driver_required", "Indicá vehículo y chofer.", http_status=422)
    run.vehicle, run.driver, run.driver_user_id = vehicle, driver, driver_user_id
    if departure_local:
        from ..core.timeutil import local_to_utc_naive
        run.departure_at = local_to_utc_naive(departure_local)
        run.arrival_at = run.departure_at + timedelta(minutes=cfg(db)["travel_minutes"])
    if _overlaps(db, run):
        raise ServiceError("vehicle_overlap", "Ese vehículo o chofer ya tiene una salida que se superpone.", http_status=409)
    run.status, run.confirmed_at = "confirmed", now_utc()
    for r in db.scalars(select(TransferRequest).where(TransferRequest.run_id == run.id)).all():
        r.status = "confirmed"
    statuses = _send_run_emails(db, run, "transfer_confirmed")
    db.commit()
    return {"run_id": run.id, "status": run.status, "emails": statuses}


def reschedule_run(db: Session, run_id: int, new_departure_local: datetime) -> dict:
    from ..core.timeutil import local_to_utc_naive
    run = db.get(TransferRun, run_id)
    if not run or run.status != "confirmed":
        raise ServiceError("invalid_state", "Solo se reprograma una salida confirmada.", http_status=409)
    old = run.departure_at
    run.departure_at = local_to_utc_naive(new_departure_local)
    run.arrival_at = run.departure_at + timedelta(minutes=cfg(db)["travel_minutes"])
    run.schedule_version += 1
    run.needs_review, run.review_reason = False, None
    statuses = _send_run_emails(db, run, "transfer_updated", old_departure=old)
    db.commit()
    return {"run_id": run.id, "schedule_version": run.schedule_version, "emails": statuses}


def keep_schedule(db: Session, run_id: int, notify: bool) -> dict:
    run = db.get(TransferRun, run_id)
    if not run or run.status != "confirmed":
        raise ServiceError("invalid_state", "Salida no confirmada.", http_status=409)
    run.needs_review, run.review_reason = False, None
    statuses = []
    if notify:
        run.schedule_version += 1
        statuses = _send_run_emails(db, run, "transfer_still_valid")
    db.commit()
    return {"run_id": run.id, "emails": statuses}


def move_request(db: Session, req_id: int, target_run_id: int) -> dict:
    r, target = db.get(TransferRequest, req_id), db.get(TransferRun, target_run_id)
    if not r or not target or target.direction != r.direction or target.service_date != r.service_date:
        raise ServiceError("invalid_move", "La solicitud y la salida no son compatibles.", http_status=422)
    if target.status not in ("draft", "confirmed"):
        raise ServiceError("invalid_move", "La salida de destino no admite cambios.", http_status=409)
    members = [x for x in db.scalars(select(TransferRequest).where(TransferRequest.run_id == target.id,
                                                                   TransferRequest.status != "cancelled")).all() if x.id != r.id]
    if not _fits(members, r, cfg(db), target.capacity):
        raise ServiceError("no_transfer_capacity", "No entra en esa salida (plazas o márgenes).", http_status=409)
    r.run_id = target.id
    r.status = "confirmed" if target.status == "confirmed" else "assigned"
    db.commit()
    return {"transfer_request_id": r.id, "run_id": target.id}


def cancel_request(db: Session, req_id: int, reason: str) -> dict:
    r = db.get(TransferRequest, req_id)
    if not r or r.status == "cancelled":
        raise ServiceError("not_found", "Solicitud inexistente o ya cancelada.", http_status=404)
    r.status, r.run_id = "cancelled", None
    b = r.booking
    extras = dict(b.extras_json or {})
    extras["transfer_adjustments"] = [*extras.get("transfer_adjustments", []),
                                      {"transfer_request_id": r.id, "original_cents": r.quoted_price_cents,
                                       "adjustment_cents": -r.quoted_price_cents, "reason": reason, "simulated": True,
                                       "at": now_utc().isoformat()}]
    b.extras_json = extras
    html = mailer.wrap_html("No podemos realizar tu traslado",
                            f"<p>Lamentamos avisarte que el traslado TR-{r.id} (vuelo {r.flight_number}) fue cancelado: {reason}.</p>"
                            f"<p>Tu estadía {b.reference} sigue confirmada. El extra simulado de {fmt_ars(r.quoted_price_cents)} quedó ajustado.</p>")
    mailer.send_tracked(db, kind="transfer_cancelled", to=b.email, subject="Hotel Soteo · Traslado cancelado", html=html,
                        booking_id=b.id, transfer_request_id=r.id, schedule_version=0)
    db.commit()
    return {"transfer_request_id": r.id, "status": "cancelled"}


def refresh_flights(db: Session) -> dict:
    """Reconsulta vuelos únicos de solicitudes activas futuras (con caché y cuota)."""
    reqs = db.scalars(select(TransferRequest).where(TransferRequest.status.in_(ACTIVE_REQ),
                                                    TransferRequest.service_date >= to_local(now_utc()).date())).all()
    c = cfg(db)
    seen: dict[tuple[str, date], flights.FlightInfo | None] = {}
    changed, failed = 0, 0
    for r in reqs:
        key = (r.flight_number, r.flight_date)
        if key not in seen:
            try:
                seen[key] = flights.get_flight(r.flight_number, r.flight_date, r.airport, force_refresh=True)
            except (flights.FlightNotFound, flights.FlightProviderUnavailable):
                seen[key] = None
        f = seen[key]
        if f is None:
            failed += 1
            continue  # se conserva el último dato con su antigüedad
        new_time = (f.estimated_arrival_utc or f.scheduled_arrival_utc) if r.direction == "airport_to_hotel" \
            else (f.estimated_departure_utc or f.scheduled_departure_utc)
        r.flight_checked_at, r.flight_status, r.flight_provider = f.checked_at, f.status, f.source
        if new_time != r.flight_estimated_at:
            delta = timedelta(minutes=c["terminal_exit_minutes"]) if r.direction == "airport_to_hotel" \
                else -timedelta(minutes=c["airport_buffer_minutes"] + c["travel_minutes"])
            r.flight_estimated_at, r.target_time_at = new_time, new_time + delta
            changed += 1
            if r.run and r.run.status == "confirmed":
                r.run.needs_review = True
                r.run.review_reason = f"Vuelo {r.flight_number} cambió a {fmt_local(new_time)}"
    db.flush()
    # Re-proponer borradores afectados.
    for d, direction in {(r.service_date, r.direction) for r in reqs if r.run is None or r.run.status == "draft"}:
        propose_runs(db, d, direction)
    db.commit()
    return {"checked_requests": len(reqs), "changed": changed, "failed": failed, "mode": flights.settings.flights_mode}


def set_date_override(db: Session, user: StaffUser, service_date: date, direction: str, enabled: bool,
                      windows: list[list[str]] | None, reason: str) -> dict:
    row = _cfg_row(db)
    d = dict(row.details_json)
    overrides = dict(d.get("date_overrides") or {})
    overrides[f"{service_date.isoformat()}:{direction}"] = {"enabled": enabled, "windows": windows, "reason": reason,
                                                            "by": user.username, "at": now_utc().isoformat()}
    d["date_overrides"] = overrides
    row.details_json = d
    row.reviewed_at = now_utc()
    db.commit()
    return {"date": service_date.isoformat(), "direction": direction, "enabled": enabled}


def driver_mark(db: Session, user: StaffUser, run_id: int, status: str) -> dict:
    run = db.get(TransferRun, run_id)
    if not run or (run.driver_user_id and run.driver_user_id != user.id and user.role != "admin"):
        raise ServiceError("forbidden", "Viaje no asignado a vos.", http_status=403)
    allowed = {"confirmed": "en_route", "en_route": "completed"}
    if allowed.get(run.status) != status:
        raise ServiceError("invalid_state", f"No se puede pasar de {run.status} a {status}.", http_status=409)
    run.status = status
    if status == "completed":
        for r in db.scalars(select(TransferRequest).where(TransferRequest.run_id == run.id, TransferRequest.status == "confirmed")).all():
            r.status = "completed"
    db.commit()
    return {"run_id": run.id, "status": run.status}


def run_view(db: Session, run: TransferRun) -> dict:
    reqs = db.scalars(select(TransferRequest).where(TransferRequest.run_id == run.id, TransferRequest.status != "cancelled")).all()
    return {
        "id": run.id, "direction": run.direction, "service_date": run.service_date.isoformat(), "airport": run.airport,
        "terminal": run.terminal, "departure_text": fmt_local(run.departure_at), "arrival_text": fmt_local(run.arrival_at),
        # Para los campos de fecha y hora del panel (hora de Mendoza, sin zona).
        "departure_local": to_local(run.departure_at).strftime("%Y-%m-%dT%H:%M") if run.departure_at else None,
        "arrival_local": to_local(run.arrival_at).strftime("%Y-%m-%dT%H:%M") if run.arrival_at else None,
        "driver_user_id": run.driver_user_id,
        "capacity": run.capacity, "occupied": sum(r.passengers for r in reqs), "vehicle": run.vehicle, "driver": run.driver,
        "status": run.status, "schedule_version": run.schedule_version, "needs_review": run.needs_review,
        "review_reason": run.review_reason, "requests": [request_view(r) for r in reqs],
    }


def request_view(r: TransferRequest) -> dict:
    return {
        "id": r.id, "booking": r.booking.reference, "guest": r.booking.guest_name, "direction": r.direction,
        "service_date": r.service_date.isoformat(), "flight": r.flight_number, "passengers": r.passengers,
        "flight_time_text": fmt_local(r.flight_estimated_at), "flight_status": r.flight_status,
        "flight_source": r.flight_provider, "flight_checked_text": fmt_local(r.flight_checked_at),
        "flight_unverified": r.flight_unverified, "run_id": r.run_id, "status": r.status,
        "price_text": fmt_ars(r.quoted_price_cents),
    }
