def _ctx(agent, room="205"):
    return agent.post("/v1/agent/rooms/validate-context", json={"room_number": room, "conversation_id": "c9"}).json()


def _towels(agent, ctx, key="t1", qty=1, priority="normal"):
    return agent.post("/v1/agent/room-requests", json={
        "room_context_id": ctx, "type": "towels", "items": [{"name": "toalla", "quantity": qty}], "detail": "toallas extra",
        "priority": priority, "priority_reason": "pedido simple", "confirmed": True, "idempotency_key": key}).json()


def test_errores_de_habitacion(agent):
    assert _ctx(agent, "999")["error_code"] == "unknown_room"
    assert _ctx(agent, "101")["error_code"] == "room_not_checked_in"  # llega hoy, sin check-in
    # Sin PIN: alcanza con el número de una habitación con estadía activa.
    assert _ctx(agent)["status"] == "ok"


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


def test_get_room_stay_por_contexto_o_numero(agent):
    ctx = _ctx(agent)["data"]["room_context_id"]
    by_ctx = agent.post("/v1/agent/rooms/stay", json={"room_context_id": ctx}).json()
    by_num = agent.post("/v1/agent/rooms/stay", json={"room_number": "205"}).json()
    assert by_ctx["status"] == "ok" and by_ctx["data"] == by_num["data"]
    d = by_ctx["data"]
    assert d["reference"] == "SOT-ALOJ205" and d["room_type"] == "Confort" and d["nights"] == 3
    assert d["meals_included"] == {"desayuno": True, "almuerzo": False, "cena": True}
    assert d["spa_included"] is False and d["bed"] == "una cama matrimonial"
    assert "desayuno, cena" in by_ctx["message_for_agent"]
    assert agent.post("/v1/agent/rooms/stay", json={"room_number": "101"}).json()["error_code"] == "room_not_checked_in"
    assert agent.post("/v1/agent/rooms/stay", json={}).json()["error_code"] == "room_required"


def _food(agent, ctx, key, qty=1):
    return agent.post("/v1/agent/room-requests", json={
        "room_context_id": ctx, "type": "food", "items": [{"name": "Roll Mendoza", "quantity": qty}],
        "detail": "", "priority": "normal", "priority_reason": "", "confirmed": True, "idempotency_key": key}).json()


def test_franja_almuerzo_se_cobra_si_no_esta_incluido(agent, login):
    # 14:00 (conftest) → almuerzo. La 205 tiene desayuno y cena, no almuerzo.
    ctx = _ctx(agent)["data"]["room_context_id"]
    stay = agent.post("/v1/agent/rooms/stay", json={"room_context_id": ctx}).json()
    assert stay["data"]["current_meal"] == "almuerzo" and stay["data"]["current_meal_included"] is False
    assert stay["data"]["meal_windows"] == {"almuerzo": "12:00–16:59", "cena": "17:00–22:30"}
    r = _food(agent, ctx, "alm1")["data"]
    assert r["meal"] == "almuerzo" and r["included_in_plan"] is False and r["total_text"] == "ARS 19.000"
    t = login("cocina").get("/v1/staff/room-requests").json()[0]
    assert t["meal"] == "almuerzo" and t["included_in_plan"] is False and t["total_text"] == "ARS 19.000"


def test_franja_cena_incluida_no_tiene_costo(agent, login, monkeypatch):
    from datetime import datetime
    from app.core.config import settings
    monkeypatch.setattr("app.services.room_requests.hotel_now", lambda: datetime(2026, 11, 30, 20, 0, tzinfo=settings.tz))
    ctx = _ctx(agent)["data"]["room_context_id"]
    stay = agent.post("/v1/agent/rooms/stay", json={"room_number": "205"}).json()
    assert stay["data"]["current_meal"] == "cena" and stay["data"]["current_meal_included"] is True
    assert "cuentan como cena" in stay["message_for_agent"]
    resp = _food(agent, ctx, "cena1", qty=2)
    r = resp["data"]
    assert r["meal"] == "cena" and r["included_in_plan"] is True and r["total_text"] is None
    assert "no tiene costo" in resp["message_for_agent"]
    # Un cambio con el pedido pendiente sigue sin costo.
    am = agent.post(f"/v1/agent/room-requests/{r['reference']}/amend", json={
        "room_context_id": ctx, "new_items": [{"name": "Roll Mendoza", "quantity": 3}], "expected_version": r["version"],
        "confirmed": True, "idempotency_key": "cena1-am"}).json()["data"]
    assert am["result"] == "applied" and am["total_text"] is None and am["included_in_plan"] is True
    # El panel muestra el pedido como incluido, sin total a cobrar.
    cocina = login("cocina")
    t = cocina.get("/v1/staff/room-requests").json()[0]
    assert t["included_in_plan"] is True and t["meal"] == "cena" and t["total_text"] is None
    cocina.post(f"/v1/staff/room-requests/{t['id']}/claim")
    cocina.post(f"/v1/staff/room-requests/{t['id']}/complete")
    entrega = login("roomservice").get("/v1/staff/room-requests").json()[0]
    assert entrega["included_in_plan"] is True and entrega["total_text"] is None


def test_check_in_sin_pin_habilita_la_habitacion(agent, login):
    rec = login("recepcion")
    bid = next(b["id"] for b in rec.get("/v1/reception/bookings", params={"q": "SOT-LLEGA1"}).json()
               if b["reference"] == "SOT-LLEGA1")
    r = rec.post(f"/v1/reception/bookings/{bid}/check-in")
    assert r.status_code == 200 and r.json() == {"booking_id": bid, "stay_status": "checked_in"}
    assert _ctx(agent, "101")["status"] == "ok"
