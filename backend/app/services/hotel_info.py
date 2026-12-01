"""Información vigente del hotel: categorías, servicios por fecha y lugares externos."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.responses import ServiceError
from ..core.timeutil import fmt_ars, hotel_today
from ..models import HotelContent, RoomType

SERVICE_ALIASES = {
    "desayuno": "breakfast", "breakfast": "breakfast",
    "restaurante": "restaurant", "restaurant": "restaurant",
    "spa": "spa", "sauna": "sauna",
    "room_service": "room_service", "comida_habitacion": "room_service",
    "traslado": "transfer", "transfer": "transfer", "combi": "transfer",
}


def beds_view(rt) -> dict:
    b = rt.beds_json or {}
    return {"options": list((b.get("choices") or {}).values()), "codes": list((b.get("choices") or {}).keys()),
            "note": b.get("note", "")}


def room_types_summary(db: Session) -> list[dict]:
    out = []
    for rt in db.scalars(select(RoomType).order_by(RoomType.nightly_rate_cents)).all():
        out.append({
            "name": rt.name, "capacity": rt.capacity, "amenities": rt.amenities_json,
            "beds": beds_view(rt),
            "base_nightly_rate": fmt_ars(rt.nightly_rate_cents, rt.currency),
            "description": rt.description,
        })
    return out


def get_hotel_info(db: Session, topic: str) -> dict:
    topic = (topic or "todo").lower()
    data: dict = {}
    if topic in ("categorias", "categorías", "habitaciones", "todo"):
        data["room_types"] = room_types_summary(db)
        data["note_rates"] = "Tarifa base por noche; el precio final sale de la cotización por fechas."
    if topic in ("servicios", "horarios", "inclusiones", "todo"):
        services = db.scalars(select(HotelContent).where(HotelContent.kind == "service")).all()
        data["services"] = [
            {"service": s.slug, "title": s.title, "usual_hours": s.details_json.get("hours"),
             "included": s.details_json.get("included"), "notes": s.details_json.get("notes")}
            for s in services if s.slug != "transfer"
        ]
    if topic in ("extras", "precios", "servicios", "todo"):
        from .extras import catalog_view
        data["paid_extras"] = catalog_view(db)
        data["note_extras"] = "Desayuno, almuerzo, cena y spa no están incluidos en la tarifa: se agregan con cargo."
    if topic in ("politicas", "políticas", "todo"):
        policies = db.scalars(select(HotelContent).where(HotelContent.kind == "policy")).all()
        data["policies"] = [{"title": p.title, **p.details_json} for p in policies]
    if not data:
        raise ServiceError("invalid_topic", "Tema no reconocido. Usá: categorias, servicios, extras, politicas o todo.")
    return data


def _service(db: Session, service: str) -> HotelContent:
    slug = SERVICE_ALIASES.get((service or "").lower())
    content = db.scalar(select(HotelContent).where(HotelContent.slug == slug)) if slug else None
    if not content:
        raise ServiceError("unknown_service", f"No tengo el servicio '{service}' cargado.")
    return content


def service_availability(db: Session, service: str, on: date | None, direction: str | None = None) -> dict:
    content = _service(db, service)
    on = on or hotel_today()
    d = content.details_json
    if content.slug == "transfer":
        if direction not in ("airport_to_hotel", "hotel_to_airport"):
            raise ServiceError("direction_required", "Para el traslado indicá la dirección: airport_to_hotel u hotel_to_airport.")
        override = (d.get("date_overrides") or {}).get(f"{on.isoformat()}:{direction}")
        enabled = d.get("default_enabled", True) if override is None else override.get("enabled", True)
        window = (override or {}).get("window") or (d.get("windows") or {}).get(direction)
        return {
            "service": "transfer", "date": on.isoformat(), "direction": direction, "open": bool(enabled),
            "usual_window": (d.get("windows") or {}).get(direction), "window_that_day": window,
            "exception_reason": (override or {}).get("reason"),
            "note": "Es una comprobación preliminar del día; la oferta final depende del vuelo (check_transfer_offer).",
        }
    override = (d.get("date_overrides") or {}).get(on.isoformat())
    closed = bool(override and override.get("closed"))
    return {
        "service": content.slug, "title": content.title, "date": on.isoformat(), "open": not closed,
        "usual_hours": d.get("hours"), "hours_that_day": None if closed else (override or {}).get("hours") or d.get("hours"),
        "exception_reason": (override or {}).get("reason"),
        "is_exception": override is not None,
    }


def nearby_places(db: Session, category: str | None, preference: str | None) -> list[dict]:
    places = db.scalars(select(HotelContent).where(HotelContent.kind == "place")).all()
    out = []
    for p in places:
        det = p.details_json
        if category and det.get("category") != category:
            continue
        if preference and preference.lower() not in " ".join(det.get("tags", [])).lower() + " " + p.title.lower():
            continue
        out.append({
            "name": p.title, "type": det.get("category"), "address_or_zone": det.get("address"),
            "source_url": det.get("source_url"), "external": True,
            "note": "Lugar externo al hotel, sin convenio ni reservas hechas por Hotel Soteo.",
        })
    return out
