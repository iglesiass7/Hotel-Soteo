import re
import threading
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.responses import ServiceError
from app.core.timeutil import hotel_today
from app.integrations.email import CONSOLE_OUTBOX
from app.main import app
from app.services import booking


def _dates(offset=20, nights=3):
    cin = hotel_today() + timedelta(days=offset)
    return cin.isoformat(), (cin + timedelta(days=nights)).isoformat()


def _quote(agent, room_type="Confort", offset=20):
    cin, cout = _dates(offset)
    r = agent.post("/v1/agent/availability", json={"check_in": cin, "check_out": cout, "adults": 2, "conversation_id": "c1"}).json()
    assert r["status"] == "ok", r
    return next(o for o in r["data"]["options"] if o["room_type"] == room_type)


def _hold(agent, quote_id, key="k1"):
    return agent.post("/v1/agent/booking-holds", json={
        "quote_id": quote_id, "guest_name": "Ana Prueba", "document": "12.345.678", "email": "ana@example.com",
        "confirmed": True, "idempotency_key": key, "conversation_id": "c1"}).json()


def test_agent_secret_required():
    r = TestClient(app).get("/v1/agent/hotel-info")
    assert r.status_code == 401


def test_reserva_feliz_y_pago_idempotente(agent, login):
    opt = _quote(agent)
    assert opt["total_cents"] == 12_000_000 * 3
    hold = _hold(agent, opt["quote_id"])
    assert hold["status"] == "ok"
    ctx, ref = hold["data"]["booking_context_id"], hold["data"]["reference"]

    # Idempotencia: la misma clave no crea otra pre-reserva.
    again = _hold(agent, opt["quote_id"])
    assert again["data"]["reference"] == ref

    sent = agent.post("/v1/agent/booking-holds/payment-email", json={"booking_context_id": ctx}).json()
    assert sent["status"] == "ok"
    token = re.search(r"/checkout/([\w-]+)", CONSOLE_OUTBOX[-1]["html"]).group(1)

    st = agent.get(f"/v1/agent/bookings/{ref}/status", params={"booking_context_id": ctx}).json()
    assert st["data"]["status"] == "pending_demo_payment"

    c = TestClient(app)
    assert "no se cobrará dinero" in c.get(f"/checkout/{token}").text
    assert c.post(f"/checkout/{token}/simulate-payment").status_code == 200
    assert c.post(f"/checkout/{token}/simulate-payment").status_code == 200  # doble clic

    st = agent.get(f"/v1/agent/bookings/{ref}/status", params={"booking_context_id": ctx}).json()
    assert st["data"]["status"] == "confirmed_demo_paid"

    rec = login("recepcion")
    notifs = rec.get("/v1/staff/notifications").json()
    assert sum(1 for n in notifs if n["resource"] == f"booking:{ref}") == 1


def test_estado_sin_contexto_deriva_a_recepcion(agent):
    r = agent.get("/v1/agent/bookings/SOT-LLEGA1/status", params={"booking_context_id": "falso"}).json()
    assert r["status"] == "error" and r["error_code"] == "identity_required"


def test_sin_confirmacion_no_crea_hold(agent):
    opt = _quote(agent)
    r = agent.post("/v1/agent/booking-holds", json={
        "quote_id": opt["quote_id"], "guest_name": "X", "document": "1", "email": "x@example.com",
        "confirmed": False, "idempotency_key": "nc"}).json()
    assert r["error_code"] == "confirmation_required"


def test_doble_reserva_ultimo_cuarto_secuencial(agent):
    # Suite Jacuzzi: 301 y 302. La tercera pre-reserva para las mismas noches debe fallar.
    quotes = [_quote(agent, "Suite Jacuzzi", offset=40)["quote_id"] for _ in range(3)]
    assert _hold(agent, quotes[0], "a")["status"] == "ok"
    assert _hold(agent, quotes[1], "b")["status"] == "ok"
    third = _hold(agent, quotes[2], "c")
    assert third["error_code"] == "no_availability"


def test_doble_reserva_concurrente(agent):
    q1 = _quote(agent, "Suite Jacuzzi", offset=50)["quote_id"]
    _hold(agent, q1, "first")  # queda una sola suite libre
    q2 = _quote(agent, "Suite Jacuzzi", offset=50)["quote_id"]
    q3 = _quote(agent, "Suite Jacuzzi", offset=50)["quote_id"]
    results = []

    def worker(qid, key):
        db = SessionLocal()
        try:
            booking.create_hold(db, quote_id=qid, guest_name="T", document="9", email="t@example.com", confirmed=True,
                                idempotency_key=key, conversation_id=None)
            results.append("ok")
        except ServiceError as e:
            results.append(e.error_code)
        finally:
            db.close()

    ts = [threading.Thread(target=worker, args=(q2, "t1")), threading.Thread(target=worker, args=(q3, "t2"))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == ["no_availability", "ok"]


def test_cotizacion_vencida(agent, monkeypatch):
    opt = _quote(agent)
    db = SessionLocal()
    from app.models import Quote
    q = db.get(Quote, opt["quote_id"])
    q.expires_at = q.expires_at - timedelta(hours=1)
    db.commit()
    db.close()
    assert _hold(agent, opt["quote_id"])["error_code"] == "quote_expired"


def test_lead_sin_consentimiento_no_guarda_contacto(agent, login):
    r = agent.post("/v1/agent/leads", json={"need": "Suite fin de semana", "reason": "precio", "consent": False,
                                            "contact": "no@guardar.com"}).json()
    assert r["status"] == "ok"
    leads = login("recepcion").get("/v1/reception/leads").json()
    assert leads[0]["contact"] is None


def test_info_y_servicio_cerrado(agent, login):
    info = agent.get("/v1/agent/hotel-info", params={"topic": "categorias"}).json()
    tipos = {t["name"]: t["amenities"] for t in info["data"]["room_types"]}
    # Todas tienen wifi y baño privado; la TV solo desde Confort; el jacuzzi solo en la Suite.
    assert all("wifi" in a and "baño privado" in a for a in tipos.values())
    assert "TV" not in tipos["Estándar"] and "TV" in tipos["Confort"]
    assert "jacuzzi privado" in tipos["Suite Jacuzzi"] and "jacuzzi privado" not in tipos["Confort"]
    today = hotel_today().isoformat()
    admin = login("admin")
    assert admin.put(f"/v1/admin/services/sauna/date-overrides/{today}", json={"closed": True, "reason": "mantenimiento"}).status_code == 200
    r = agent.get("/v1/agent/services/availability", params={"service": "sauna", "date": today}).json()
    assert r["data"]["open"] is False and r["data"]["usual_hours"]["close"] == "20:00"


def test_pastas_externas(agent):
    menu = agent.get("/v1/agent/menu").json()
    assert not any("pasta" in i["name"].lower() for i in menu["data"]["items"])
    places = agent.get("/v1/agent/nearby-places", params={"preference": "pasta"}).json()
    assert places["data"]["places"][0]["name"] == "La Marchigiana Centro"


def test_extras_con_cargo_y_total_final(agent):
    opt = _quote(agent)  # Confort, 3 noches, 2 adultos
    cin, cout = _dates(20)
    av = agent.post("/v1/agent/availability", json={"check_in": cin, "check_out": cout, "adults": 2}).json()
    assert av["data"]["options"][0]["breakfast_included"] is False
    assert {e["code"] for e in av["data"]["extras_catalog"]} == {"breakfast", "lunch", "dinner", "spa"}
    # Desayuno para 2 y spa para 1: (15.000 x 2 + 20.000 x 1) x 3 noches = 150.000
    price = agent.post("/v1/agent/booking-price", json={
        "quote_id": opt["quote_id"], "extras": [{"code": "desayuno"}, {"code": "spa", "persons": 1}]}).json()
    assert price["status"] == "ok"
    assert price["data"]["total_cents"] == 12_000_000 * 3 + 15_000_000
    hold = agent.post("/v1/agent/booking-holds", json={
        "quote_id": opt["quote_id"], "guest_name": "Ana Prueba", "document": "1", "email": "ana@example.com",
        "confirmed": True, "idempotency_key": "ex1", "extras": [{"code": "desayuno"}, {"code": "spa", "persons": 1}]}).json()
    assert hold["data"]["total_cents"] == price["data"]["total_cents"]
    assert len(hold["data"]["extras"]) == 2


def test_extra_inexistente(agent):
    opt = _quote(agent)
    r = agent.post("/v1/agent/booking-price", json={"quote_id": opt["quote_id"], "extras": [{"code": "masajes"}]}).json()
    assert r["error_code"] == "unknown_extra"


def test_hotel_info_extras_no_incluidos(agent):
    info = agent.get("/v1/agent/hotel-info", params={"topic": "extras"}).json()
    assert len(info["data"]["paid_extras"]) == 4 and "no están incluidos" in info["data"]["note_extras"]


def test_camas_en_busqueda_y_hotel_info(agent):
    opt = _quote(agent, "Confort")
    assert opt["beds"]["codes"] == ["matrimonial", "separadas"]
    info = agent.get("/v1/agent/hotel-info", params={"topic": "categorias"}).json()
    suite = next(c for c in info["data"]["room_types"] if c["name"] == "Suite Jacuzzi")
    assert suite["beds"]["options"] == ["una cama king size"]


def test_preferencia_de_camas_se_guarda(agent):
    opt = _quote(agent, "Confort")
    r = agent.post("/v1/agent/booking-holds", json={
        "quote_id": opt["quote_id"], "guest_name": "Ana Prueba", "document": "12.345.678", "email": "ana@example.com",
        "confirmed": True, "idempotency_key": "k-camas", "conversation_id": "c1", "bed_preference": "individuales"}).json()
    assert r["status"] == "ok", r
    assert r["data"]["beds"] == "dos camas individuales"


def test_preferencia_de_camas_invalida(agent):
    opt = _quote(agent, "Suite Jacuzzi")
    r = agent.post("/v1/agent/booking-holds", json={
        "quote_id": opt["quote_id"], "guest_name": "Ana Prueba", "document": "12.345.678", "email": "ana@example.com",
        "confirmed": True, "idempotency_key": "k-camas2", "conversation_id": "c1", "bed_preference": "separadas"}).json()
    assert r["status"] == "error" and r["error_code"] == "invalid_bed_preference"


def test_modo_consola_no_dice_que_se_envio(agent):
    opt = _quote(agent)
    ctx = _hold(agent, opt["quote_id"], key="k-consola")["data"]["booking_context_id"]
    sent = agent.post("/v1/agent/booking-holds/payment-email", json={"booking_context_id": ctx}).json()
    assert sent["status"] == "ok"
    assert sent["data"]["delivery_status"] == "console"
    assert "NO salió" in sent["message_for_agent"]
