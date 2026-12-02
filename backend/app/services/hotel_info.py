"""Camas por categoría y disponibilidad de servicios por fecha.

La información estática del hotel (categorías, extras, políticas y lugares cercanos) vive en la base de
conocimiento de los agentes: elevenlabs/knowledge/hotel-soteo-info.md.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.responses import ServiceError
from ..core.timeutil import hotel_today
from ..models import HotelContent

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
