"""Webhooks entrantes de proveedores externos."""
import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from ..core.config import settings
from ..core.db import SessionLocal
from ..integrations import resend_webhook
from ..models import EmailDelivery

log = logging.getLogger("hotel_soteo.resend_webhook")
router = APIRouter(tags=["integraciones"])

# Evento de Resend → estado que guardamos. opened/clicked no se guardan (no hacen falta para operar).
EVENT_STATUS = {
    "email.delivery_delayed": "delayed",
    "email.delivered": "delivered",
    "email.bounced": "bounced",
    "email.complained": "complained",
    "email.failed": "failed",
    "email.suppressed": "suppressed",
}
FINAL_BAD = {"bounced", "complained", "failed", "suppressed"}


def _next_status(current: str, incoming: str) -> str:
    """Los eventos pueden llegar desordenados o repetidos: nunca se retrocede."""
    if incoming in FINAL_BAD:
        return incoming  # un rebote o una queja pisan cualquier estado
    if current in FINAL_BAD or current == "delivered":
        return current
    if incoming == "delayed" and current not in ("queued", "sent"):
        return current
    return incoming


def _reason(evt_type: str, data: dict) -> str | None:
    if evt_type == "email.bounced":
        b = data.get("bounce") or {}
        return " · ".join(x for x in (b.get("type"), b.get("subType"), b.get("message")) if x) or "Rebote informado por Resend"
    if evt_type == "email.failed":
        return (data.get("failed") or {}).get("reason") or "Falla informada por Resend"
    if evt_type == "email.complained":
        return "El destinatario lo marcó como spam"
    if evt_type == "email.suppressed":
        return "Resend suprimió el envío (destinatario en lista de supresión)"
    return None


def _apply(evt_type: str, data: dict) -> dict:
    status = EVENT_STATUS.get(evt_type)
    email_id = data.get("email_id")
    if not status or not email_id:
        return {"ok": True, "ignored": evt_type or "sin tipo"}
    with SessionLocal() as db:
        delivery = db.scalar(select(EmailDelivery).where(EmailDelivery.resend_email_id == email_id))
        if not delivery:
            # Correo que no salió de esta base: se acepta igual para que Resend no reintente.
            return {"ok": True, "ignored": "email_id desconocido"}
        new = _next_status(delivery.status, status)
        if new != delivery.status:
            delivery.status = new
            if new in FINAL_BAD:
                delivery.error = _reason(evt_type, data)
            db.commit()
        return {"ok": True, "email_delivery_id": delivery.id, "status": delivery.status}


@router.post("/v1/integrations/resend/webhook")
async def resend_events(request: Request):
    """Async para leer el cuerpo crudo (la firma se calcula sobre él); la base se toca en un hilo."""
    if not settings.resend_webhook_secret:
        raise HTTPException(503, "Webhook de Resend no configurado: falta RESEND_WEBHOOK_SECRET en backend/.env")
    body = await request.body()
    try:
        resend_webhook.verify(settings.resend_webhook_secret, {k.lower(): v for k, v in request.headers.items()}, body)
    except resend_webhook.InvalidSignature as e:
        log.warning("Webhook de Resend rechazado: %s", e)
        raise HTTPException(401, "Firma inválida") from e
    try:
        event = json.loads(body or b"{}")
    except json.JSONDecodeError as e:
        raise HTTPException(400, "JSON inválido") from e
    return await asyncio.to_thread(_apply, event.get("type", ""), event.get("data") or {})
