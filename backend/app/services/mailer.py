"""Registra cada correo en email_deliveries y lo envía por el adaptador."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.timeutil import now_utc
from ..integrations import email as email_adapter
from ..models import EmailDelivery


def send_tracked(
    db: Session, *, kind: str, to: str, subject: str, html: str,
    booking_id: int | None = None, lost_item_case_id: int | None = None,
    transfer_request_id: int | None = None, schedule_version: int | None = None,
) -> EmailDelivery:
    if transfer_request_id is not None and schedule_version is not None:
        existing = db.scalar(select(EmailDelivery).where(
            EmailDelivery.transfer_request_id == transfer_request_id,
            EmailDelivery.kind == kind, EmailDelivery.schedule_version == schedule_version,
        ))
        if existing and existing.status in ACCEPTED_STATUSES:
            return existing  # doble clic: no se manda dos veces
        if existing:  # reintento de un fallo
            delivery = existing
        else:
            delivery = None
    else:
        delivery = None
    if delivery is None:
        delivery = EmailDelivery(
            kind=kind, recipient=to, subject=subject, status="queued", booking_id=booking_id,
            lost_item_case_id=lost_item_case_id, transfer_request_id=transfer_request_id,
            schedule_version=schedule_version,
        )
        db.add(delivery)
        db.flush()
    result = email_adapter.send_email(to, subject, html)
    delivery.status = result.status
    delivery.resend_email_id = result.provider_id
    delivery.error = result.error
    delivery.sent_at = now_utc() if result.status in ("sent", "console") else None
    db.flush()
    return delivery


# "sent" lo pone el envío; "delayed"/"delivered" llegan después por el webhook de Resend.
ACCEPTED_STATUSES = ("sent", "console", "delayed", "delivered")


def delivered(delivery: EmailDelivery) -> bool:
    return delivery.status in ACCEPTED_STATUSES


def wrap_html(title: str, body: str) -> str:
    return f"""<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto">
<h2 style="color:#7a5c2e">Hotel Soteo</h2><h3>{title}</h3>{body}
<p style="color:#888;font-size:12px">Hotel Soteo es un hotel ficticio de demostración (hackathon ElevenLabs).</p></div>"""
