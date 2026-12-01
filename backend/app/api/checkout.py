"""Página pública de pago SIMULADO. Token propio, permisos mínimos, sin datos sensibles."""
from html import escape

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.responses import ServiceError
from ..core.timeutil import fmt_ars
from ..services import booking

router = APIRouter(tags=["checkout de demostración"])

STYLE = """<style>body{font-family:Arial,sans-serif;background:#f6f1e7;margin:0;padding:24px}
.card{max-width:520px;margin:auto;background:#fff;border-radius:12px;padding:28px;box-shadow:0 2px 12px #0001}
.demo{background:#fff3cd;border:2px solid #e0a800;padding:14px;border-radius:8px;font-size:18px;font-weight:bold;text-align:center}
button{background:#7a5c2e;color:#fff;border:0;padding:14px 28px;font-size:18px;border-radius:8px;cursor:pointer;width:100%}
h1{color:#7a5c2e}</style>"""


def _page(body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(f"<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' "
                        f"content='width=device-width,initial-scale=1'><title>Hotel Soteo · Pago de demostración</title>{STYLE}"
                        f"</head><body><div class='card'><h1>Hotel Soteo</h1>{body}</div></body></html>", status_code=status)


@router.get("/checkout/{token}", response_class=HTMLResponse)
def checkout_page(token: str, db: Session = Depends(get_db)):
    try:
        b = booking.checkout_view(db, token)
    except ServiceError:
        return _page("<p>Este enlace no es válido o la pre-reserva venció.</p>", 404)
    if b.status == "confirmed_demo_paid":
        return _page(f"<p>✅ La reserva <b>{escape(b.reference)}</b> ya está confirmada.</p>")
    if b.status != "pending_demo_payment":
        return _page("<p>La pre-reserva venció y el cupo quedó libre.</p>", 410)
    extras = "".join(f"<li>Traslado {escape(t['direction'].replace('_', ' '))} · vuelo {escape(t['flight_number'])}: "
                     f"{fmt_ars(t['price_cents'])}</li>" for t in (b.extras_json or {}).get("transfers", []))
    bed_label = ((b.extras_json or {}).get("bed") or {}).get("label")
    bed = f" · {escape(bed_label)}" if bed_label else ""
    paid = "".join(f"<li>{escape(e['name'])} · {e['persons']} pers. × {e['nights']} noche/s: {e['subtotal_text']}</li>"
                   for e in (b.extras_json or {}).get("extras", []))
    return _page(f"""
<div class='demo'>Pago de demostración: no se cobrará dinero</div>
<p>Reserva <b>{escape(b.reference)}</b> a nombre de {escape(b.guest_name)}</p>
<ul><li>{escape(b.room.room_type.name)} · {b.check_in:%d/%m/%Y} → {b.check_out:%d/%m/%Y}{bed}</li>{paid}{extras}</ul>
<p style='font-size:20px'>Total: <b>{fmt_ars(b.total_cents, b.currency)}</b></p>
<form method='post' action='/checkout/{escape(token)}/simulate-payment'><button type='submit'>Pagar</button></form>""")


@router.post("/checkout/{token}/simulate-payment", response_class=HTMLResponse)
def simulate_payment(token: str, db: Session = Depends(get_db)):
    try:
        b = booking.simulate_payment(db, token)
    except ServiceError as e:
        return _page(f"<p>{escape(e.message)}</p>", e.http_status)
    return _page(f"<div class='demo'>Pago simulado registrado</div><p>✅ Reserva <b>{escape(b.reference)}</b> confirmada. "
                 "No se cobró dinero. ¡Te esperamos en Mendoza!</p>")
