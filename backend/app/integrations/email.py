"""Adaptador de correo.

- Con RESEND_API_KEY: envía por la API de Resend y guarda el id devuelto.
  "sent" significa que Resend aceptó el envío, no que llegó a la bandeja.
- Sin clave: modo consola (status "console"), útil para desarrollo y tests.
  El panel muestra el modo para que nadie crea que salió un correo real.
"""
import logging
import re
from html import unescape

import httpx

from ..core.config import settings

log = logging.getLogger("hotel_soteo.email")

# Bandeja en memoria del modo consola (solo para tests/desarrollo).
CONSOLE_OUTBOX: list[dict] = []


class EmailResult:
    def __init__(self, status: str, provider_id: str | None = None, error: str | None = None):
        self.status = status
        self.provider_id = provider_id
        self.error = error


def send_email(to: str, subject: str, html: str) -> EmailResult:
    if not settings.resend_api_key:
        CONSOLE_OUTBOX.append({"to": to, "subject": subject, "html": html})
        # Sin proveedor el correo NO sale: se muestra en la consola para que quien presenta
        # pueda abrir el enlace o leer el código.
        links = re.findall(r"href=['\"]([^'\"]+)['\"]", html)
        text = unescape(re.sub(r"<[^>]+>", " ", html))
        text = re.sub(r"\s+", " ", text).strip()
        log.warning("[CORREO NO ENVIADO · modo demo sin Resend] para=%s | asunto=%s | %s%s",
                    to, subject, text[:400], "".join(f" | ENLACE: {u}" for u in links))
        return EmailResult("console")
    try:
        resp = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={"from": settings.resend_from_email, "to": [to], "subject": subject, "html": html},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        return EmailResult("failed", error=f"network: {exc.__class__.__name__}")
    if resp.status_code >= 300:
        # No loguear la clave ni el cuerpo completo (puede tener el enlace con token).
        return EmailResult("failed", error=f"resend HTTP {resp.status_code}: {resp.text[:200]}")
    return EmailResult("sent", provider_id=resp.json().get("id"))
