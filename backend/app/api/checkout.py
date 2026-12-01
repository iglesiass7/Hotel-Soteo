"""Página pública de pago SIMULADO. Token propio, permisos mínimos, sin datos sensibles."""
from html import escape

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.responses import ServiceError
from ..core.timeutil import fmt_ars, fmt_local
from ..services import booking

router = APIRouter(tags=["checkout de demostración"])

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre"]

# Estilo S26/S27 del Figma: mismos tokens que el panel (bordó, marfil, Cormorant + Manrope).
STYLE = """<style>
@font-face{font-family:Manrope;font-weight:400;font-display:swap;src:url(/static/fonts/manrope-latin-400-normal.woff2) format('woff2')}
@font-face{font-family:Manrope;font-weight:600;font-display:swap;src:url(/static/fonts/manrope-latin-600-normal.woff2) format('woff2')}
@font-face{font-family:Manrope;font-weight:700;font-display:swap;src:url(/static/fonts/manrope-latin-700-normal.woff2) format('woff2')}
@font-face{font-family:'Cormorant Garamond';font-weight:600;font-display:swap;src:url(/static/fonts/cormorant-garamond-latin-600-normal.woff2) format('woff2')}
:root{--bordo:#731f35;--bordo-h:#561629;--ivory:#f7f4ef;--ink:#241c20;--muted:#695e62;--border:#8f8187;--tint:#f4e7eb;--black:#171315;--gold:#d8b56b}
*{box-sizing:border-box}body{margin:0;background:var(--ivory);color:var(--ink);font:400 16px/1.5 Manrope,system-ui,sans-serif}
.top{background:var(--black);padding:16px 40px;display:flex;justify-content:space-between;align-items:center}
.top b{color:var(--gold);font-size:24px;font-weight:700}.top span{color:#fff;font-size:13px;font-weight:500}
main{max-width:1200px;padding:32px 40px;display:flex;flex-direction:column;gap:24px}
.eyebrow{font-size:12px;font-weight:700;color:var(--bordo);text-transform:uppercase;margin:0}
h1{font:600 44px/1.1 'Cormorant Garamond',Georgia,serif;font-variant-numeric:lining-nums;margin:8px 0}
.sub{font-size:14px;color:var(--muted);margin:0}
.banner{background:var(--tint);border-radius:8px;padding:16px}.banner b{display:block;color:var(--bordo);font-weight:600}
.banner p{margin:4px 0 0;font-size:14px}
.card{background:#fff;border:1px solid var(--border);border-radius:12px;padding:24px}
.card h2{font-size:20px;font-weight:600;margin:0 0 16px}
.kv{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 24px;margin:0}
.kv dt{font-size:13px;color:var(--muted)}.kv dd{margin:2px 0 0}
.kv ul{margin:0;padding-left:18px}
button{background:var(--bordo);color:#fff;border:0;border-radius:8px;height:48px;padding:0 24px;font:600 16px Manrope,sans-serif;cursor:pointer;align-self:flex-start}
button:hover{background:var(--bordo-h)}button:focus-visible{outline:3px solid var(--gold);outline-offset:2px}
.note{font-size:14px;color:var(--muted);margin:0}.foot{font-size:11px;font-weight:500;color:var(--muted);margin:0}
@media(max-width:599px){.top{padding:16px 20px}main{padding:24px 20px}h1{font-size:34px}.kv{grid-template-columns:1fr}button{width:100%}}
</style>"""


def _range(ci, co) -> str:
    if ci.month == co.month and ci.year == co.year:
        return f"{ci.day}–{co.day} {MONTHS[co.month - 1]} {co.year}"
    return f"{ci.day} {MONTHS[ci.month - 1]} – {co.day} {MONTHS[co.month - 1]} {co.year}"


def _page(title: str, subtitle: str, body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><html lang='es-AR'><head><meta charset='utf-8'><meta name='viewport' "
        f"content='width=device-width,initial-scale=1'><title>{escape(title)} · Hotel Soteo</title>{STYLE}</head><body>"
        "<header class='top'><b>SOTEO</b><span>Mendoza · 4 estrellas</span></header><main>"
        f"<div><p class='eyebrow'>Huésped / Hotel Soteo</p><h1>{escape(title)}</h1><p class='sub'>{escape(subtitle)}</p></div>"
        f"{body}<p class='foot'>HOTEL SOTEO · CUATRO ESTRELLAS · DEMOSTRACIÓN</p></main></body></html>",
        status_code=status)


def _banner(title: str, text: str) -> str:
    return f"<div class='banner' role='status'><b>{escape(title)}</b><p>{escape(text)}</p></div>"


def _kv(rows: list[tuple[str, str]]) -> str:
    # Los valores ya vienen escapados (algunos llevan <ul>).
    return "<dl class='kv'>" + "".join(f"<div><dt>{escape(k)}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl>"


def _guests(b) -> str:
    g = f"{b.adults} adulto{'s' if b.adults != 1 else ''}"
    if b.children:
        g += f" · {b.children} menor{'es' if b.children != 1 else ''}"
    return g


def _confirmed(b, note: str) -> HTMLResponse:
    stay = {"checked_in": "Alojada", "checked_out": "Finalizada"}.get(b.stay_status or "", "Esperada")
    return _page("Reserva confirmada", f"{b.reference} · Confirmación de demostración",
                 _banner("Simulación registrada correctamente", "No se realizó ningún cobro ni movimiento de dinero.")
                 + "<section class='card'><h2>Resumen de tu reserva</h2>" + _kv([
                     ("Estado de reserva", "Confirmada · pago simulado"),
                     ("Estadía", f"{stay} · {_range(b.check_in, b.check_out)}"),
                     ("Categoría", f"{escape(b.room.room_type.name)} · {_guests(b)}"),
                     ("Referencia", escape(b.reference)),
                     ("Total simulado", fmt_ars(b.total_cents, b.currency)),
                 ]) + f"</section><p class='note'>{escape(note)}</p>")


def _error(title: str, text: str, status: int) -> HTMLResponse:
    return _page(title, "Pago de demostración", _banner(title, text)
                 + "<p class='note'>Si necesitás ayuda, escribile al hotel o pedile al asistente que vuelva a armar la reserva.</p>",
                 status)


@router.get("/checkout/{token}", response_class=HTMLResponse)
def checkout_page(token: str, db: Session = Depends(get_db)):
    try:
        b = booking.checkout_view(db, token)
    except ServiceError:
        return _error("Enlace no válido", "Este enlace no es válido o la pre-reserva ya venció.", 404)
    if b.status == "confirmed_demo_paid":
        return _confirmed(b, "Si abrís el enlace o pulsás dos veces, se muestra el mismo resultado; no se duplica la operación.")
    if b.status != "pending_demo_payment":
        return _error("La pre-reserva venció", "Pasó el plazo para pagar y el cupo quedó libre.", 410)

    data = b.extras_json or {}
    nights = (b.check_out - b.check_in).days
    bed = (data.get("bed") or {}).get("label")
    room = f"{escape(b.room.room_type.name)} · {_guests(b)}" + (f" · {escape(bed)}" if bed else "")
    extras = data.get("extras", [])
    extras_html = ("<ul>" + "".join(
        f"<li>{escape(e['name'])} · {e['persons']} pers. × {e['nights']} noche{'s' if e['nights'] != 1 else ''}: "
        f"{escape(e['subtotal_text'])}</li>" for e in extras) + "</ul>") if extras else "Sin extras"
    transfers = data.get("transfers", [])
    transfers_html = ("<ul>" + "".join(
        f"<li>{'Aeropuerto → hotel' if t['direction'].startswith('airport') else 'Hotel → aeropuerto'} · vuelo "
        f"{escape(t['flight_number'])}: {fmt_ars(t['price_cents'])}</li>" for t in transfers) + "</ul>"
    ) if transfers else "Sin traslado seleccionado"
    expires = fmt_local(b.hold_expires_at)
    rows = [
        ("Habitación", room),
        ("Fechas", f"{_range(b.check_in, b.check_out)} · {nights} noche{'s' if nights != 1 else ''}"),
        ("Extras", extras_html),
        ("Traslado", transfers_html),
        ("Total de demostración", f"<b>{fmt_ars(b.total_cents, b.currency)}</b> · impuestos incluidos"),
        ("Vigencia del enlace", f"Hasta {escape(expires)}" if expires else "—"),
    ]
    return _page("Tu reserva en Hotel Soteo", f"{b.reference} · Mendoza · hotel ficticio de demostración",
                 _banner("Pago de demostración: no se cobrará dinero",
                         "No ingreses datos de tarjeta. Al pulsar Pagar, se registra una simulación y se confirma la reserva.")
                 + f"<section class='card'><h2>Resumen de tu reserva</h2>{_kv(rows)}</section>"
                 f"<form method='post' action='/checkout/{escape(token)}/simulate-payment'>"
                 "<button type='submit'>Pagar (demo)</button></form>")


@router.post("/checkout/{token}/simulate-payment", response_class=HTMLResponse)
def simulate_payment(token: str, db: Session = Depends(get_db)):
    try:
        b = booking.simulate_payment(db, token)
    except ServiceError as e:
        return _error("No se pudo confirmar", e.message, e.http_status)
    return _confirmed(b, "Si abrís el enlace o pulsás dos veces, se muestra el mismo resultado; no se duplica la operación. "
                         "¡Te esperamos en Mendoza!")
