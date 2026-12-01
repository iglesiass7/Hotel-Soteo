import re
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.timeutil import hotel_today
from app.integrations.email import CONSOLE_OUTBOX
from app.main import app


def _offer(agent, flight, days=15, direction="airport_to_hotel", pax=2):
    d = (hotel_today() + timedelta(days=days)).isoformat()
    return agent.post("/v1/agent/transfers/check-offer", json={"direction": direction, "flight_number": flight,
                                                                "flight_date": d, "passengers": pax}).json()


def test_vuelo_compatible_con_precio(agent):
    r = _offer(agent, "AR1406")
    assert r["data"]["available"] is True and r["data"]["price_cents"] == 3_000_000
    assert r["data"]["flight_source"] == "mock"


def test_vuelo_fuera_de_horario(agent):
    r = _offer(agent, "AR1499")
    assert r["data"]["available"] is False and r["data"]["reason"] == "outside_service_hours"


def test_vuelo_inexistente(agent):
    assert _offer(agent, "XX9999")["error_code"] == "flight_not_found"


def test_cruce_de_medianoche_usa_el_dia_siguiente(agent, login):
    flight_day = hotel_today() + timedelta(days=15)
    r = _offer(agent, "JA3072")
    assert r["data"]["service_date"] == (flight_day + timedelta(days=1)).isoformat()
    # Cerrar el día siguiente → ya no se ofrece.
    login("admin").put(f"/v1/admin/services/transfer/date-overrides/{flight_day + timedelta(days=1)}",
                       json={"direction": "airport_to_hotel", "enabled": False, "reason": "sin combis"})
    r2 = _offer(agent, "JA3072")
    assert r2["data"]["available"] is False and r2["data"]["reason"] == "service_unavailable"
    # La vuelta sigue habilitada.
    assert _offer(agent, "AR1403", days=16, direction="hotel_to_airport")["data"]["available"] is True


def test_reserva_con_traslado_crea_solicitud_una_vez(agent, login):
    cin = hotel_today() + timedelta(days=15)
    av = agent.post("/v1/agent/availability", json={"check_in": cin.isoformat(), "check_out": (cin + timedelta(days=2)).isoformat(),
                                                     "adults": 2}).json()
    q = av["data"]["options"][0]
    offer = _offer(agent, "AR1406")["data"]
    hold = agent.post("/v1/agent/booking-holds", json={
        "quote_id": q["quote_id"], "guest_name": "Tito Test", "document": "1", "email": "tito@example.com", "confirmed": True,
        "idempotency_key": "tr1", "transfers": [{"direction": "airport_to_hotel", "flight_number": "AR1406",
                                                 "flight_date": cin.isoformat(), "passengers": 2,
                                                 "price_cents": offer["price_cents"], "offer_version": offer["offer_version"]}]}).json()
    assert hold["data"]["total_cents"] == q["total_cents"] + offer["price_cents"]
    agent.post("/v1/agent/booking-holds/payment-email", json={"booking_context_id": hold["data"]["booking_context_id"]})
    token = re.search(r"/checkout/([\w-]+)", CONSOLE_OUTBOX[-1]["html"]).group(1)
    c = TestClient(app)
    c.post(f"/checkout/{token}/simulate-payment")
    c.post(f"/checkout/{token}/simulate-payment")
    reqs = [r for r in login("recepcion").get("/v1/staff/transfers/requests").json() if r["guest"] == "Tito Test"]
    assert len(reqs) == 1 and reqs[0]["status"] == "requested"


def test_precio_de_traslado_cambiado(agent):
    cin = hotel_today() + timedelta(days=15)
    av = agent.post("/v1/agent/availability", json={"check_in": cin.isoformat(), "check_out": (cin + timedelta(days=2)).isoformat(),
                                                     "adults": 2}).json()
    r = agent.post("/v1/agent/booking-holds", json={
        "quote_id": av["data"]["options"][0]["quote_id"], "guest_name": "T", "document": "1", "email": "t@example.com",
        "confirmed": True, "idempotency_key": "pc", "transfers": [{"direction": "airport_to_hotel", "flight_number": "AR1406",
                                                                   "flight_date": cin.isoformat(), "passengers": 2, "price_cents": 1}]}).json()
    assert r["error_code"] == "price_changed"


def test_agrupacion_confirmacion_y_correos(login):
    admin = login("admin")
    day = (hotel_today() + timedelta(days=5)).isoformat()
    runs = admin.post("/v1/admin/transfers/propose-runs", json={"service_date": day, "direction": "airport_to_hotel"}).json()
    # 10 pasajeros: AR1402 (2) a la mañana; AR1406 (5) + FO5104 (3) a la tarde con 45 min de diferencia = 8 plazas.
    occupancy = sorted(r["occupied"] for r in runs)
    assert sum(occupancy) == 10 and all(o <= 8 for o in occupancy) and len(runs) == 2
    big = next(r for r in runs if r["occupied"] == 8)
    before = len(CONSOLE_OUTBOX)
    c1 = admin.post(f"/v1/admin/transfers/runs/{big['id']}/confirm", json={"vehicle": "Combi 1", "driver": "Chelo"}).json()
    assert c1["status"] == "confirmed" and len(CONSOLE_OUTBOX) - before == 4  # 4 reservas en esa combi
    admin.post(f"/v1/admin/transfers/runs/{big['id']}/confirm", json={"vehicle": "Combi 1", "driver": "Chelo"})
    assert len(CONSOLE_OUTBOX) - before == 4  # doble clic no reenvía
    # Recepción ve, pero no edita.
    rec = login("recepcion")
    assert len(rec.get("/v1/staff/transfers/runs").json()["runs"]) == 2
    assert rec.post("/v1/admin/transfers/propose-runs", json={"service_date": day, "direction": "airport_to_hotel"}).status_code == 403


def test_demora_marca_revision_sin_cambiar_hora(login):
    from app.integrations import flights
    admin = login("admin")
    day = hotel_today() + timedelta(days=5)
    runs = admin.post("/v1/admin/transfers/propose-runs", json={"service_date": day.isoformat(), "direction": "airport_to_hotel"}).json()
    big = next(r for r in runs if r["occupied"] == 8)
    admin.post(f"/v1/admin/transfers/runs/{big['id']}/confirm", json={"vehicle": "Combi 1", "driver": "Chelo"})
    flights.MOCK_DELAYS[("AR1406", day)] = 50
    admin.post("/v1/admin/transfers/refresh-flights")
    run = next(r for r in admin.get("/v1/staff/transfers/runs").json()["runs"] if r["id"] == big["id"])
    assert run["needs_review"] is True and run["departure_text"] == big["departure_text"]
