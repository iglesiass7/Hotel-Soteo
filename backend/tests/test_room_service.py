from app.seed_demo import DEMO_PIN_205


def _ctx(agent, room="205", pin=DEMO_PIN_205):
    return agent.post("/v1/agent/rooms/validate-context", json={"room_number": room, "pin": pin, "conversation_id": "c9"}).json()


def _towels(agent, ctx, key="t1", qty=1, priority="normal"):
    return agent.post("/v1/agent/room-requests", json={
        "room_context_id": ctx, "type": "towels", "items": [{"name": "toalla", "quantity": qty}], "detail": "toallas extra",
        "priority": priority, "priority_reason": "pedido simple", "confirmed": True, "idempotency_key": key}).json()


def test_errores_de_habitacion(agent):
    assert _ctx(agent, "999")["error_code"] == "unknown_room"
    assert _ctx(agent, "101")["error_code"] == "room_not_checked_in"  # llega hoy, sin check-in
    bad = _ctx(agent, pin="0000")
    assert bad["error_code"] == "invalid_pin" and bad["data"]["attempts_left"] == 4


def test_toallas_205_van_a_limpieza_piso_1(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    r = _towels(agent, ctx)
    assert r["status"] == "ok" and r["data"]["team"] == "limpieza"
    l1, l2 = login("limpieza1"), login("limpieza2")
    assert len(l1.get("/v1/staff/room-requests").json()) == 1      # cubre pisos 1 y 2
    assert l2.get("/v1/staff/room-requests").json() == []           # cubre solo el 3
    assert login("mantenimiento").get("/v1/staff/room-requests").json() == []
    assert len(l1.get("/v1/staff/notifications").json()) == 1
    # Repetición técnica: misma idempotency_key no duplica.
    assert _towels(agent, ctx)["data"]["reference"] == r["data"]["reference"]
    assert len(l1.get("/v1/staff/room-requests").json()) == 1


def test_tomar_es_atomico_y_devolver_a_cola(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    _towels(agent, ctx)
    l1, enc = login("limpieza1"), login("encargada")
    rid = l1.get("/v1/staff/room-requests").json()[0]["id"]
    assert l1.post(f"/v1/staff/room-requests/{rid}/claim").status_code == 200
    r2 = enc.post(f"/v1/staff/room-requests/{rid}/claim")
    assert r2.status_code == 409 and r2.json()["detail"]["error_code"] == "already_claimed"
    assert l1.post(f"/v1/staff/room-requests/{rid}/release").json()["status"] == "pending"
    assert enc.post(f"/v1/staff/room-requests/{rid}/claim").status_code == 200
    done = enc.post(f"/v1/staff/room-requests/{rid}/complete").json()
    assert done["status"] == "completed"
    assert [h["event"] for h in done["history"]] == ["created", "claimed", "released", "claimed", "completed"]


def test_seguimiento_idempotente_y_escalado(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    ref = _towels(agent, ctx)["data"]["reference"]
    body = {"room_context_id": ctx, "reason": "no llegaron", "idempotency_key": "f1"}
    r1 = agent.post(f"/v1/agent/room-requests/{ref}/follow-ups", json=body).json()
    r1b = agent.post(f"/v1/agent/room-requests/{ref}/follow-ups", json=body).json()
    assert r1["data"]["follow_up_count"] == 1 and r1b["data"]["follow_up_count"] == 1
    agent.post(f"/v1/agent/room-requests/{ref}/follow-ups", json={**body, "idempotency_key": "f2"})
    enc_notifs = login("encargada").get("/v1/staff/notifications").json()
    assert any(n["type"] == "follow_up_escalation" for n in enc_notifs)
    l1 = login("limpieza1")
    t = l1.get("/v1/staff/room-requests").json()[0]
    assert t["follow_up_count"] == 2


def test_cambio_pendiente_vs_en_proceso(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    ref = _towels(agent, ctx)["data"]["reference"]
    # pending → se aplica de inmediato
    a = agent.post(f"/v1/agent/room-requests/{ref}/amend", json={
        "room_context_id": ctx, "new_items": [{"name": "toalla", "quantity": 2}], "expected_version": 1,
        "confirmed": True, "idempotency_key": "a1"}).json()
    assert a["data"]["result"] == "applied" and a["data"]["version"] == 2
    # versión vieja → request_changed
    stale = agent.post(f"/v1/agent/room-requests/{ref}/amend", json={
        "room_context_id": ctx, "new_items": [{"name": "toalla", "quantity": 3}], "expected_version": 1,
        "confirmed": True, "idempotency_key": "a2"}).json()
    assert stale["error_code"] == "request_changed"
    l1 = login("limpieza1")
    rid = l1.get("/v1/staff/room-requests").json()[0]["id"]
    l1.post(f"/v1/staff/room-requests/{rid}/claim")
    # in_progress → queda pendiente de aceptación
    p = agent.post(f"/v1/agent/room-requests/{ref}/amend", json={
        "room_context_id": ctx, "new_items": [{"name": "toalla", "quantity": 3}], "expected_version": 2,
        "confirmed": True, "idempotency_key": "a3"}).json()
    assert p["data"]["result"] == "pending_staff_confirmation"
    assert l1.post(f"/v1/staff/room-requests/{rid}/complete").status_code == 409  # no finaliza con cambio pendiente
    acc = l1.post(f"/v1/staff/room-requests/{rid}/resolve-change", json={"accept": True}).json()
    assert acc["items"] == [{"name": "toalla", "quantity": 3}] and acc["version"] == 3


def test_cancelar_pendiente(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    ref = _towels(agent, ctx)["data"]["reference"]
    r = agent.post(f"/v1/agent/room-requests/{ref}/cancel", json={
        "room_context_id": ctx, "reason": "ya no hace falta", "expected_version": 1, "confirmed": True,
        "idempotency_key": "x1"}).json()
    assert r["data"]["result"] == "applied"
    assert login("limpieza1").get("/v1/staff/room-requests").json() == []


def test_comida_cocina_luego_room_service(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    r = agent.post("/v1/agent/room-requests", json={
        "room_context_id": ctx, "type": "food", "items": [{"name": "Roll Mendoza", "quantity": 2}],
        "detail": "", "priority": "normal", "priority_reason": "", "confirmed": True, "idempotency_key": "food1"}).json()
    assert r["status"] == "ok" and r["data"]["total_text"] == "ARS 38.000"
    ref = r["data"]["reference"]
    cocina, rs = login("cocina"), login("roomservice")
    assert rs.get("/v1/staff/room-requests").json() == []
    rid = cocina.get("/v1/staff/room-requests").json()[0]["id"]
    cocina.post(f"/v1/staff/room-requests/{rid}/claim")
    assert cocina.post(f"/v1/staff/room-requests/{rid}/complete").json()["status"] == "ready"
    deliveries = rs.get("/v1/staff/room-requests").json()
    assert len(deliveries) == 1 and deliveries[0]["type"] == "food_delivery"
    st = agent.get(f"/v1/agent/room-requests/{ref}", params={"room_context_id": ctx}).json()
    assert st["data"]["stage"] == "listo, esperando entrega"
    # Seguimiento con la comida lista → avisa a room service, no a cocina.
    agent.post(f"/v1/agent/room-requests/{ref}/follow-ups", json={"room_context_id": ctx, "reason": "demora", "idempotency_key": "ff"})
    assert any(n["type"] == "follow_up" for n in rs.get("/v1/staff/notifications").json())


def test_producto_agotado_no_se_ordena(agent, login):
    menu = login("cocina").get("/v1/staff/menu").json()
    salmon = next(m for m in menu if m["name"] == "Salmón grillado")
    login("cocina").patch(f"/v1/admin/menu/{salmon['id']}", json={"stock_qty": 0})
    ctx = _ctx(agent)["data"]["room_context_id"]
    r = agent.post("/v1/agent/room-requests", json={
        "room_context_id": ctx, "type": "food", "items": [{"name": "Salmón grillado", "quantity": 1}],
        "priority": "normal", "confirmed": True, "idempotency_key": "s1"}).json()
    assert r["error_code"] == "menu_item_unavailable"


def test_fuga_urgente_solo_mantenimiento(agent, login):
    ctx = _ctx(agent)["data"]["room_context_id"]
    r = agent.post("/v1/agent/room-requests", json={
        "room_context_id": ctx, "type": "maintenance", "detail": "pierde agua el baño, se inunda", "priority": "urgent",
        "priority_reason": "fuga de agua con riesgo inmediato", "confirmed": True, "idempotency_key": "m1"}).json()
    assert r["status"] == "ok"
    notifs = login("mantenimiento").get("/v1/staff/notifications").json()
    assert notifs[0]["priority"] == "urgent"
    assert login("recepcion").get("/v1/staff/notifications").json() == []
    assert login("limpieza1").get("/v1/staff/notifications").json() == []


def test_cobertura_de_pisos(login, agent):
    l1 = login("limpieza1")
    ctx = _ctx(agent)["data"]["room_context_id"]
    _towels(agent, ctx)
    rid = l1.get("/v1/staff/room-requests").json()[0]["id"]
    l1.post(f"/v1/staff/room-requests/{rid}/claim")
    r = l1.put("/v1/staff/me/floor-coverage", json={"all_floors": False, "floor_ids": [2]})
    assert r.status_code == 409  # tiene una tarea activa en el piso 1
    l1.post(f"/v1/staff/room-requests/{rid}/release")
    assert l1.put("/v1/staff/me/floor-coverage", json={"all_floors": False, "floor_ids": [2]}).status_code == 200
    assert l1.get("/v1/staff/room-requests").json() == []
    assert login("recepcion").put("/v1/staff/me/floor-coverage", json={"all_floors": True}).status_code == 403


def test_alertas_desactivadas(agent, login):
    l1 = login("limpieza1")
    l1.patch("/v1/staff/me/notification-preferences", json={"notifications_enabled": False})
    ctx = _ctx(agent)["data"]["room_context_id"]
    _towels(agent, ctx)
    assert l1.get("/v1/staff/notifications").json() == []
    assert len(l1.get("/v1/staff/room-requests").json()) == 1  # la lista sigue disponible


def test_mejora_de_categoria_lead(agent, login):
    rec = login("recepcion")
    before = len(rec.get("/v1/reception/today").json()["upgrade_interests"])  # el seed trae uno de ejemplo
    ctx = _ctx(agent)["data"]["room_context_id"]
    r = agent.post("/v1/agent/leads", json={"need": "Pasar a Suite Jacuzzi", "consent": True, "room_context_id": ctx}).json()
    assert r["status"] == "ok"
    today = rec.get("/v1/reception/today").json()
    assert len(today["upgrade_interests"]) == before + 1


def test_pisos_para_el_selector(login):
    floors = login("limpieza1").get("/v1/staff/floors").json()
    assert [f["number"] for f in floors] == [1, 2, 3]
