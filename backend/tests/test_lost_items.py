import re

from app.integrations.email import CONSOLE_OUTBOX

LUCIA = {"name": "Lucía Fernández", "document": "30.111.222"}


def _case(agent, key="l1", **desc):
    body = {**LUCIA, "category": "celular", "brand": "Samsung", "color": "negro",
            "distinctive_feature": "funda con iniciales LF", "lost_place": "habitación", "idempotency_key": key, **desc}
    return agent.post("/v1/agent/lost-items", json=body).json()


def _verify(agent, ref):
    assert agent.post(f"/v1/agent/lost-items/{ref}/claimant-code").json()["status"] == "ok"
    mail = CONSOLE_OUTBOX[-1]
    assert mail["to"] == "lucia.demo@example.com"
    code = re.search(r"<b>(\d{6})</b>", mail["html"]).group(1)
    return agent.post("/v1/agent/claimant-verifications", json={"case_reference": ref, "code": code}).json()


def test_hallazgo_previo_codigo_y_retiro(agent, login):
    c = _case(agent)
    assert c["data"]["stay_found"] is True
    ref = c["data"]["case_reference"]
    # Sin identidad verificada no se informa coincidencia.
    assert agent.post(f"/v1/agent/lost-items/{ref}/match").json()["error_code"] == "identity_required"
    assert _verify(agent, ref)["data"]["verified"] is True
    m = agent.post(f"/v1/agent/lost-items/{ref}/match").json()
    assert m["data"]["result"] == "matched"
    code = m["data"]["pickup_code"]
    assert "sticker" not in m["message_for_agent"]  # no revela rasgos internos
    rec = login("recepcion")
    case_id = next(x["id"] for x in rec.get("/v1/reception/lost-items").json() if x["reference"] == ref)
    bad = rec.post("/v1/reception/pickups/redeem", json={"case_id": case_id, "code": "ZZZZZZ", "receiver_name": "Lucía", "identity_checked": True})
    assert bad.status_code == 409
    ok = rec.post("/v1/reception/pickups/redeem", json={"case_id": case_id, "code": code, "receiver_name": "Lucía", "identity_checked": True})
    assert ok.status_code == 200 and ok.json()["status"] == "delivered"
    again = rec.post("/v1/reception/pickups/redeem", json={"case_id": case_id, "code": code, "receiver_name": "Lucía", "identity_checked": True})
    assert again.status_code == 409


def test_codigo_identidad_intentos(agent):
    ref = _case(agent)["data"]["case_reference"]
    agent.post(f"/v1/agent/lost-items/{ref}/claimant-code")
    for i in range(5):
        r = agent.post("/v1/agent/claimant-verifications", json={"case_reference": ref, "code": "000000"}).json()
    r = agent.post("/v1/agent/claimant-verifications", json={"case_reference": ref, "code": "000000"}).json()
    assert r["error_code"] == "claimant_code_attempts_exceeded"


def test_descripcion_vaga_va_a_revision(agent, login):
    ref = _case(agent, key="v1", brand=None, distinctive_feature=None)["data"]["case_reference"]
    _verify(agent, ref)
    m = agent.post(f"/v1/agent/lost-items/{ref}/match").json()
    assert m["data"]["result"] == "manual_review" and "pickup_code" not in m["data"]


def test_solo_conocer_documento_no_alcanza(agent):
    # Un tercero con nombre y documento crea el caso, pero sin acceso al correo no obtiene nada.
    ref = _case(agent, key="t3")["data"]["case_reference"]
    r = agent.post(f"/v1/agent/lost-items/{ref}/status").json()
    assert r["error_code"] == "identity_required"


def test_pasaporte_viaje_manana_es_critico(agent, login):
    c = _case(agent, key="p1", category="pasaporte", brand=None, color="azul", travel_within_hours=20)
    assert c["data"]["priority"] == "critical"
    assert any(n["type"] == "lost_item_urgent" for n in login("recepcion").get("/v1/staff/notifications").json())


def test_hallazgo_posterior_envia_correo(login):
    rec = login("recepcion")
    r = rec.post("/v1/reception/found-items", json={"category": "billetera", "brand": "Prune", "color": "marron",
                                                    "distinctive_feature": "iniciales MG grabadas en el cuero",
                                                    "room_number": "301", "custody_location": "Caja fuerte"}).json()
    assert r["match_outcome"] == "auto_matched_email_sent"
    assert CONSOLE_OUTBOX[-1]["to"] == "martin.demo@example.com"
    assert any(x["reference"] == "LO-MARTIN" for x in rec.get("/v1/reception/today").json()["pending_pickups"])


def test_detalle_de_reclamo_con_candidatos_y_entrega_manual(agent, login):
    ref = _case(agent, key="d1", brand=None, distinctive_feature=None)["data"]["case_reference"]
    _verify(agent, ref)
    agent.post(f"/v1/agent/lost-items/{ref}/match")  # queda en revisión manual
    rec = login("recepcion")
    case_id = next(x["id"] for x in rec.get("/v1/reception/lost-items").json() if x["reference"] == ref)
    d = rec.get(f"/v1/reception/lost-items/{case_id}").json()
    assert d["status"] == "manual_review" and d["candidates"]
    assert all(c["category"] == "celular" for c in d["candidates"])
    item_id = d["candidates"][0]["id"]
    sin_identidad = rec.post(f"/v1/reception/lost-items/{case_id}/verify-and-issue-code",
                             json={"found_item_id": item_id, "identity_checked": False})
    assert sin_identidad.status_code == 422
    ok = rec.post(f"/v1/reception/lost-items/{case_id}/verify-and-issue-code",
                  json={"found_item_id": item_id, "identity_checked": True})
    assert ok.status_code == 200 and ok.json()["status"] == "awaiting_pickup"
    d2 = rec.get(f"/v1/reception/lost-items/{case_id}").json()
    assert d2["found_item"]["id"] == item_id and d2["candidates"] == []
    assert rec.get("/v1/reception/lost-items/99999").status_code == 404


def test_revision_manual_sin_correo_da_error_claro(login):
    from sqlalchemy import select

    from app.core.db import SessionLocal
    from app.models import LostItemCase

    with SessionLocal() as db:  # reclamante sin estadía y sin correo
        db.scalar(select(LostItemCase).where(LostItemCase.reference == "LO-EVA")).email = None
        db.commit()
    rec = login("recepcion")
    eva = next(x for x in rec.get("/v1/reception/lost-items").json() if x["reference"] == "LO-EVA")
    d = rec.get(f"/v1/reception/lost-items/{eva['id']}").json()
    assert d["has_email"] is False and len(d["candidates"]) == 2
    r = rec.post(f"/v1/reception/lost-items/{eva['id']}/verify-and-issue-code",
                 json={"found_item_id": d["candidates"][0]["id"], "identity_checked": True})
    assert r.status_code == 422 and r.json()["detail"]["error_code"] == "no_contact_email"
    assert rec.get(f"/v1/reception/lost-items/{eva['id']}").json()["status"] == "manual_review"
