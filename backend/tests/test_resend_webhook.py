import base64
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.db import SessionLocal
from app.integrations import resend_webhook
from app.main import app
from app.models import EmailDelivery

SECRET = "whsec_" + base64.b64encode(b"clave-de-prueba-soteo-32-bytes!!").decode()
URL = "/v1/integrations/resend/webhook"


def test_vector_oficial_de_svix():
    # docs.svix.com/receiving/verifying-payloads/how-manual
    sig = resend_webhook.sign("whsec_plJ3nmyCDGBKInavdOK15jsl", "msg_loFOjxBNrRLzqYUf", "1731705121",
                              b'{"event_type":"ping","data":{"success":true}}')
    assert sig == "rAvfW3dJ/X/qxhsaXPOyyCGmRKsaKWcsNccKXlIktD0="


@pytest.fixture
def secret(monkeypatch):
    monkeypatch.setattr(settings, "resend_webhook_secret", SECRET)


def _delivery(email_id="re_123", status="sent") -> int:
    with SessionLocal() as db:
        d = EmailDelivery(kind="payment_link", recipient="huesped.demo@example.com", subject="Prueba",
                          status=status, resend_email_id=email_id)
        db.add(d)
        db.commit()
        return d.id


def _post(event: dict, *, ts: int | None = None, secret: str = SECRET, msg_id: str = "msg_1"):
    body = json.dumps(event).encode()
    ts = ts or int(time.time())
    sig = resend_webhook.sign(secret, msg_id, str(ts), body)
    return TestClient(app).post(URL, content=body, headers={
        "svix-id": msg_id, "svix-timestamp": str(ts), "svix-signature": f"v1,otrafirma v1,{sig}",
        "content-type": "application/json"})


def _status(did: int) -> tuple[str, str | None]:
    with SessionLocal() as db:
        d = db.get(EmailDelivery, did)
        return d.status, d.error


def test_sin_clave_configurada_responde_503(monkeypatch):
    monkeypatch.setattr(settings, "resend_webhook_secret", "")
    assert _post({"type": "email.delivered", "data": {"email_id": "x"}}).status_code == 503


def test_firma_invalida_o_vieja_se_rechaza(secret):
    did = _delivery()
    other = "whsec_" + base64.b64encode(b"otra-clave-distinta-de-la-buena!").decode()
    assert _post({"type": "email.delivered", "data": {"email_id": "re_123"}}, secret=other).status_code == 401
    assert _post({"type": "email.delivered", "data": {"email_id": "re_123"}}, ts=int(time.time()) - 3600).status_code == 401
    assert TestClient(app).post(URL, content=b"{}").status_code == 401
    assert _status(did)[0] == "sent"


def test_entregado_y_luego_rebote(secret):
    did = _delivery()
    r = _post({"type": "email.delivered", "data": {"email_id": "re_123"}})
    assert r.status_code == 200 and r.json()["status"] == "delivered"
    # Un "demorado" que llega tarde no retrocede el estado.
    _post({"type": "email.delivery_delayed", "data": {"email_id": "re_123"}}, msg_id="msg_2")
    assert _status(did) == ("delivered", None)
    _post({"type": "email.bounced", "data": {"email_id": "re_123", "bounce": {"type": "Permanent", "message": "No existe"}}},
          msg_id="msg_3")
    status, error = _status(did)
    assert status == "bounced" and "Permanent" in error and "No existe" in error
    _post({"type": "email.delivered", "data": {"email_id": "re_123"}}, msg_id="msg_4")
    assert _status(did)[0] == "bounced"


def test_eventos_ignorados(secret):
    did = _delivery()
    assert _post({"type": "email.opened", "data": {"email_id": "re_123"}}).json()["ignored"] == "email.opened"
    assert _post({"type": "email.delivered", "data": {"email_id": "re_otro"}}).json()["ignored"] == "email_id desconocido"
    assert _status(did)[0] == "sent"
