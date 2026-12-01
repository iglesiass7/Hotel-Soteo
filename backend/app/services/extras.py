"""Extras con cargo de la estadía: desayuno, almuerzo, cena y spa.

Decisión del equipo (cambia la spec v1.15, que tenía desayuno y spa incluidos):
ninguno está incluido en la tarifa de la habitación. Se cobran por persona y por noche,
y el precio lo calcula SIEMPRE el backend (el agente no hace cuentas).

El catálogo vive en hotel_content (slug "extras") para que administración lo edite.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.responses import ServiceError
from ..core.timeutil import fmt_ars
from ..models import HotelContent

ALIASES = {
    "desayuno": "breakfast", "breakfast": "breakfast",
    "almuerzo": "lunch", "lunch": "lunch",
    "cena": "dinner", "dinner": "dinner",
    "spa": "spa", "sauna": "spa",
}


def catalog(db: Session) -> dict:
    row = db.scalar(select(HotelContent).where(HotelContent.slug == "extras"))
    if not row:
        raise ServiceError("extras_not_configured", "Los extras no están configurados.")
    return row.details_json["items"]


def catalog_view(db: Session) -> list[dict]:
    return [{"code": code, "name": it["name"], "unit": it["unit"],
             "price_cents": it["price_cents"], "price_text": fmt_ars(it["price_cents"]), "notes": it.get("notes")}
            for code, it in catalog(db).items()]


def price_extras(db: Session, requested: list[dict] | None, nights: int, default_persons: int) -> tuple[list[dict], int]:
    """Valida y cotiza. Cada extra: {code, persons?}. Devuelve (líneas, total_cents)."""
    items = catalog(db)
    lines, total, seen = [], 0, set()
    for r in requested or []:
        code = ALIASES.get(str(r.get("code", "")).strip().lower())
        if not code or code not in items:
            raise ServiceError("unknown_extra", f"El extra '{r.get('code')}' no existe. Opciones: desayuno, almuerzo, cena, spa.")
        if code in seen:
            continue
        seen.add(code)
        persons = int(r.get("persons") or default_persons)
        if persons < 1 or persons > default_persons:
            raise ServiceError("invalid_extra_persons", f"La cantidad de personas para {items[code]['name']} debe estar entre 1 y {default_persons}.")
        subtotal = items[code]["price_cents"] * persons * nights
        lines.append({"code": code, "name": items[code]["name"], "persons": persons, "nights": nights,
                      "unit_price_cents": items[code]["price_cents"], "subtotal_cents": subtotal,
                      "subtotal_text": fmt_ars(subtotal)})
        total += subtotal
    return lines, total
