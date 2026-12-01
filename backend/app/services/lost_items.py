"""Objetos perdidos (spec 3.3 y 4.3).

Principios:
- La ficha del hallazgo nunca sale hacia el agente.
- Nombre y documento ayudan a encontrar la estadía, pero NO prueban identidad:
  la identidad se prueba con el código enviado al correo original de la reserva.
- Código de retiro solo con candidato único, coincidencia fuerte e identidad verificada.
"""
import re
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.responses import ServiceError
from ..core.security import (
    document_lookup_hash, hash_secret, numeric_code, pickup_code, public_reference, verify_secret,
)
from ..core.timeutil import now_utc, to_local
from ..models import FoundItem, LostItemCase, Room, StaffUser
from . import mailer
from .booking import find_bookings_for_claim
from .notify import notify_reception

GENERIC_WORDS = {"negro", "negra", "blanco", "blanca", "gris", "azul", "rojo", "roja", "celular", "telefono", "teléfono",
                 "chico", "chica", "grande", "normal", "comun", "común", "funda", "con", "de", "la", "el", "un", "una", "y"}
CRITICAL_CATEGORIES = {"documento", "pasaporte", "dni", "medicacion", "medicación", "remedio", "medicamento"}


def _norm(s: str | None) -> str:
    return (s or "").strip().lower()


def _tokens(s: str | None) -> set[str]:
    return {t for t in re.findall(r"[a-záéíóúñ0-9]+", _norm(s)) if len(t) > 2 and t not in GENERIC_WORDS}


def compute_priority(category: str, travel_within_hours: int | None) -> str:
    if _norm(category) in CRITICAL_CATEGORIES or (travel_within_hours is not None and travel_within_hours <= 24):
        return "critical"
    if travel_within_hours is not None and travel_within_hours <= 48:
        return "high"
    return "normal"


def find_guest_stay(db: Session, name: str, document: str, reference: str | None, room_number: str | None) -> dict:
    cands = find_bookings_for_claim(db, name, document, reference, room_number)
    if len(cands) == 1:
        return {"result": "unique", "_message": "Encontré una estadía compatible. Seguí con la descripción del objeto."}
    if len(cands) > 1:
        return {"result": "multiple", "candidates": len(cands),
                "_message": "Hay varias estadías compatibles: preguntá fechas aproximadas o número de habitación."}
    return {"result": "none", "_message": "No encontré una estadía con esos datos. Igual se puede registrar el reclamo para seguimiento manual."}


def create_case(db: Session, *, name: str, document: str, reference: str | None, room_number: str | None,
                category: str, brand: str | None, color: str | None, distinctive_feature: str | None,
                lost_place: str | None, description: str | None, contact_email: str | None,
                travel_within_hours: int | None, idempotency_key: str) -> dict:
    existing = db.scalar(select(LostItemCase).where(LostItemCase.idempotency_key == idempotency_key))
    if existing:
        return _case_result(existing)
    cands = find_bookings_for_claim(db, name, document, reference, room_number)
    case = LostItemCase(
        reference=public_reference("LO"), booking_id=cands[0].id if len(cands) == 1 else None,
        claimant_name=name.strip(), claimant_document_hash=document_lookup_hash(document),
        category=_norm(category), brand=_norm(brand) or None, color=_norm(color) or None,
        distinctive_feature=distinctive_feature, lost_place=lost_place, description=description or "",
        email=(contact_email or "").strip().lower() or None, priority=compute_priority(category, travel_within_hours),
        idempotency_key=idempotency_key,
    )
    db.add(case)
    db.flush()
    if case.priority == "critical":
        notify_reception(db, "lost_item_urgent", f"lost_case:{case.reference}", "urgent")
    db.commit()
    return _case_result(case)


def _case_result(case: LostItemCase) -> dict:
    stay = "con estadía localizada" if case.booking_id else "sin estadía localizada (seguimiento manual)"
    return {
        "case_reference": case.reference, "priority": case.priority, "status": case.status,
        "stay_found": bool(case.booking_id),
        "_message": (f"Reclamo {case.reference} registrado {stay}, prioridad {case.priority}. "
                     + ("Ahora ofrecé enviar un código de verificación al correo de la reserva (sin decir la dirección)."
                        if case.booking_id else "Recepción deberá verificar la identidad manualmente.")),
    }


def _case(db: Session, ref: str) -> LostItemCase:
    case = db.scalar(select(LostItemCase).where(LostItemCase.reference == (ref or "").upper()))
    if not case:
        raise ServiceError("case_not_found", "No encuentro ese número de caso.")
    return case


def request_claimant_code(db: Session, case_ref: str) -> dict:
    case = _case(db, case_ref)
    if not case.booking_id:
        raise ServiceError("identity_required", "No hay una estadía vinculada para enviar el código; la identidad la verifica recepción.")
    code = numeric_code(6)
    case.claimant_code_hash = hash_secret(code)
    case.claimant_code_expires_at = now_utc() + timedelta(minutes=settings.claimant_code_minutes)
    case.claimant_code_attempts = 0
    html = mailer.wrap_html("Código de verificación",
                            f"<p>Tu código para el reclamo {case.reference} es:</p><p style='font-size:28px;letter-spacing:6px'><b>{code}</b></p>"
                            f"<p>Vence en {settings.claimant_code_minutes} minutos. Si no pediste esto, ignorá el mensaje.</p>")
    d = mailer.send_tracked(db, kind="claimant_code", to=case.booking.email, subject="Hotel Soteo · Código de verificación",
                            html=html, lost_item_case_id=case.id, booking_id=case.booking_id)
    db.commit()
    if not mailer.delivered(d):
        raise ServiceError("email_delivery_failed", "No se pudo enviar el código. Ofrecé verificación en recepción.")
    if d.status == "console":
        msg = ("MODO DEMO SIN CORREO REAL: el código NO salió por correo (no hay proveedor). Decí que en esta demo "
               "el código lo ve quien presenta en el sistema y pedile que te lo diga. No digas la dirección.")
    else:
        msg = "Envié un código de 6 dígitos al correo registrado en la reserva. Pedile que te lo diga. No digas la dirección."
    return {"sent": True, "expires_minutes": settings.claimant_code_minutes, "_message": msg}


def verify_claimant(db: Session, case_ref: str, code: str) -> dict:
    case = _case(db, case_ref)
    if case.identity_verified_at:
        return {"verified": True, "_message": "La identidad ya estaba verificada."}
    if not case.claimant_code_hash:
        raise ServiceError("identity_required", "Primero hay que enviar el código.")
    if case.claimant_code_attempts >= settings.max_attempts:
        raise ServiceError("claimant_code_attempts_exceeded", "Se superaron los intentos. La identidad la verifica recepción.")
    if case.claimant_code_expires_at < now_utc():
        raise ServiceError("claimant_code_expired", "El código venció. Se puede enviar uno nuevo.")
    if not verify_secret(code, case.claimant_code_hash):
        case.claimant_code_attempts += 1
        db.commit()
        left = settings.max_attempts - case.claimant_code_attempts
        raise ServiceError("invalid_code", f"El código no coincide. Quedan {left} intentos.", {"attempts_left": left})
    now = now_utc()
    case.identity_verified_at = now
    case.claimant_code_hash = None
    # El código llegó al correo de la reserva: ese correo queda verificado para avisos.
    case.email = case.booking.email
    case.contact_email_verified_at = now
    db.commit()
    return {"verified": True, "_message": "Identidad verificada. Ahora podés buscar coincidencias con match_found_item."}


# ---------------------------------------------------------------- coincidencias
def _score(case: LostItemCase, item: FoundItem) -> dict:
    """Devuelve {'strong': bool, 'candidate': bool}. Compara campos estructurados."""
    if _norm(item.category) != _norm(case.category):
        return {"strong": False, "candidate": False}
    contradictions = 0
    concordant = 0
    for field in ("brand", "color"):
        a, b = _norm(getattr(case, field)), _norm(getattr(item, field))
        if a and b:
            if a == b:
                concordant += 1
            else:
                contradictions += 1
    distinctive = bool(_tokens(case.distinctive_feature) & _tokens(item.distinctive_feature))
    location_ok = True
    date_ok = True
    if case.booking:
        b = case.booking
        if item.room_id:
            location_ok = item.room_id == b.room_id
        # Compatible si se encontró desde el inicio de la estadía (puede aparecer días después).
        date_ok = item.found_at.date() >= b.check_in
    candidate = contradictions == 0 and (concordant >= 1 or distinctive)
    strong = (candidate and concordant >= 2 and distinctive and location_ok and date_ok and case.booking_id is not None)
    return {"strong": strong, "candidate": candidate}


def _issue_pickup(db: Session, case: LostItemCase, item: FoundItem) -> str:
    code = pickup_code()
    case.found_item_id = item.id
    case.pickup_code_hash = hash_secret(code)
    case.pickup_code_expires_at = now_utc() + timedelta(days=settings.pickup_code_days)
    case.status = "awaiting_pickup"
    item.status = "matched"
    db.flush()
    html = mailer.wrap_html("Encontramos un objeto compatible",
                            f"<p>Para el reclamo {case.reference} tenemos un objeto compatible en custodia.</p>"
                            f"<p>Código de retiro: <b style='font-size:24px;letter-spacing:4px'>{code}</b></p>"
                            f"<p>Presentalo en recepción con tu documento. Es de un solo uso y vence en {settings.pickup_code_days} días.</p>")
    mailer.send_tracked(db, kind="lost_item", to=case.email, subject=f"Hotel Soteo · Reclamo {case.reference}",
                        html=html, lost_item_case_id=case.id, booking_id=case.booking_id)
    notify_reception(db, "pickup_pending", f"lost_case:{case.reference}", "urgent" if case.priority == "critical" else "normal")
    return code


def match_found_item(db: Session, case_ref: str) -> dict:
    case = _case(db, case_ref)
    if case.status == "awaiting_pickup":
        return {"result": "already_matched", "_message": "Este caso ya tiene un objeto compatible y un código de retiro emitido."}
    if case.status in ("delivered",):
        return {"result": "delivered", "_message": "El objeto de este caso ya fue entregado."}
    items = db.scalars(select(FoundItem).where(FoundItem.status == "unclaimed")).all()
    scored = [(i, _score(case, i)) for i in items]
    strong = [i for i, s in scored if s["strong"]]
    candidates = [i for i, s in scored if s["candidate"]]
    if len(strong) == 1 and len(candidates) == 1:
        if not case.identity_verified_at:
            db.commit()
            raise ServiceError("identity_required", "Antes de informar resultados hay que verificar la identidad con el código.")
        code = _issue_pickup(db, case, strong[0])
        db.commit()
        return {"result": "matched", "pickup_code": code,
                "_message": (f"Hay un objeto compatible. Decí el código de retiro {' '.join(code)} y que también lo enviamos al correo verificado. "
                             "Debe presentarlo en recepción con su documento. No describas rasgos del objeto que el huésped no mencionó.")}
    if candidates:
        case.status = "manual_review"
        notify_reception(db, "lost_item_review", f"lost_case:{case.reference}")
        db.commit()
        return {"result": "manual_review",
                "_message": "El personal tiene que revisar la descripción. No prometas entrega; avisaremos por correo cuando haya novedades."}
    db.commit()
    return {"result": "not_found", "case_reference": case.reference,
            "_message": (f"Por ahora no hay un objeto compatible. El caso {case.reference} sigue abierto sin vencimiento "
                         "y vamos a avisar por correo si aparece. No prometas hallazgo ni plazo.")}


def case_status_for_agent(db: Session, case_ref: str) -> dict:
    case = _case(db, case_ref)
    if not case.identity_verified_at:
        raise ServiceError("identity_required", "Para informar el estado hay que verificar la identidad (código por correo).")
    msg = {"searching": "Seguimos buscando; el caso está abierto.",
           "manual_review": "El personal está revisando una posible coincidencia.",
           "awaiting_pickup": "Hay un objeto listo para retirar en recepción con el código enviado.",
           "delivered": "El objeto ya fue entregado."}[case.status]
    return {"case_reference": case.reference, "status": case.status, "priority": case.priority, "_message": msg}


# ---------------------------------------------------------------- recepción
def register_found_item(db: Session, user: StaffUser, *, category: str, brand: str | None, color: str | None,
                        distinctive_feature: str | None, room_number: str | None, place: str | None,
                        custody_location: str, photo_url: str | None) -> dict:
    room_id = None
    if room_number:
        room = db.scalar(select(Room).where(Room.number == str(room_number)))
        if not room:
            raise ServiceError("unknown_room", "Habitación inexistente.", http_status=422)
        room_id = room.id
    item = FoundItem(category=_norm(category), brand=_norm(brand) or None, color=_norm(color) or None,
                     distinctive_feature=distinctive_feature, room_id=room_id, place=place,
                     custody_location=custody_location, photo_url=photo_url, registered_by=user.id)
    db.add(item)
    db.flush()
    notify_reception(db, "found_item_registered", f"found_item:{item.id}")
    # Comparar contra casos abiertos.
    outcome = "no_match"
    open_cases = db.scalars(select(LostItemCase).where(LostItemCase.status.in_(("searching", "manual_review")))).all()
    matches = [(c, _score(c, item)) for c in open_cases]
    strong = [c for c, s in matches if s["strong"]]
    cands = [c for c, s in matches if s["candidate"]]
    if len(strong) == 1 and len(cands) == 1:
        case = strong[0]
        if case.identity_verified_at and case.contact_email_verified_at and case.email:
            _issue_pickup(db, case, item)
            outcome = "auto_matched_email_sent"
        else:
            case.status = "manual_review"
            notify_reception(db, "lost_item_review", f"lost_case:{case.reference}")
            outcome = "review_identity_missing"
    elif cands:
        for c in cands:
            c.status = "manual_review"
            notify_reception(db, "lost_item_review", f"lost_case:{c.reference}")
        outcome = "review_ambiguous"
    db.commit()
    return {"found_item_id": item.id, "match_outcome": outcome}


def manual_verify_and_issue(db: Session, user: StaffUser, case_id: int, found_item_id: int, identity_checked: bool,
                            note: str | None = None) -> dict:
    case = db.get(LostItemCase, case_id)
    item = db.get(FoundItem, found_item_id)
    if not case or not item or item.status != "unclaimed":
        raise ServiceError("not_found", "Caso u objeto inválido o ya vinculado.", http_status=404)
    if not identity_checked:
        raise ServiceError("identity_required", "Recepción debe confirmar la verificación de identidad.", http_status=422)
    if not case.email and not (case.booking and case.booking.email):
        raise ServiceError("no_contact_email", "El reclamo no tiene un correo para enviar el código de retiro. Pedile al "
                           "reclamante que deje su correo hablando con el asistente y volvé a revisar.", http_status=422)
    if not case.identity_verified_at:
        case.identity_verified_at = now_utc()
    if not case.email and case.booking:
        case.email = case.booking.email
    case.contact_email_verified_at = case.contact_email_verified_at or now_utc()
    stamp = to_local(now_utc()).strftime("%d/%m %H:%M")
    case.description = (case.description or "").rstrip() + (
        f"\n[Revisión manual · {user.name} · {stamp}] Vinculado al hallazgo HE-{item.id:03d}."
        + (f" Comprobación: {note.strip()}" if note and note.strip() else ""))
    _issue_pickup(db, case, item)  # el código va solo al correo del huésped; recepción no lo ve
    db.commit()
    return {"case_reference": case.reference, "status": case.status, "pickup_code_sent_by_email": True}


def redeem_pickup(db: Session, user: StaffUser, case_id: int, code: str, receiver_name: str, identity_checked: bool) -> dict:
    case = db.get(LostItemCase, case_id)
    if not case:
        raise ServiceError("not_found", "Caso inexistente.", http_status=404)
    if not identity_checked:
        raise ServiceError("identity_required", "Verificá documento o autorización antes de entregar.", http_status=422)
    if case.status != "awaiting_pickup" or not verify_secret(code, case.pickup_code_hash):
        raise ServiceError("invalid_pickup_code", "El código no corresponde a este caso o ya se usó. No entregues.", http_status=409)
    if case.pickup_code_expires_at < now_utc():
        raise ServiceError("pickup_code_expired", "El código venció. Dejá el caso para revisión.", http_status=409)
    now = now_utc()
    res = db.execute(update(LostItemCase).where(LostItemCase.id == case.id, LostItemCase.status == "awaiting_pickup")
                     .values(status="delivered", pickup_code_hash=None, delivered_at=now, delivered_by=user.id,
                             delivered_to=receiver_name))
    if res.rowcount != 1:
        db.rollback()
        raise ServiceError("invalid_pickup_code", "El código ya se usó.", http_status=409)
    item = db.get(FoundItem, case.found_item_id)
    item.status = "delivered"
    db.commit()
    return {"case_reference": case.reference, "status": "delivered", "custody_released": item.custody_location}
