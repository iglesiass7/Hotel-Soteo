import os
import tempfile
from datetime import datetime

import pytest

os.environ["SOTEO_SKIP_DOTENV"] = "1"  # los tests nunca usan claves reales
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.sqlite3"
os.environ.pop("RESEND_API_KEY", None)
os.environ.pop("RAPIDAPI_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.integrations import email as email_adapter, flights  # noqa: E402
from app.main import app  # noqa: E402
from app import seed_demo  # noqa: E402

AGENT = {"X-Agent-Secret": settings.agent_secret}


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    seed_demo.reset_schema()
    seed_demo.seed()
    email_adapter.CONSOLE_OUTBOX.clear()
    flights.clear_cache()
    flights.MOCK_DELAYS.clear()
    # Horario fijo dentro de la ventana de room service (12:00–22:30).
    fixed = datetime(2026, 11, 30, 14, 0, tzinfo=settings.tz)
    monkeypatch.setattr("app.services.room_requests.hotel_now", lambda: fixed)
    monkeypatch.setattr("app.api.agent.hotel_now", lambda: fixed)
    yield


@pytest.fixture
def agent():
    c = TestClient(app)
    c.headers.update(AGENT)
    return c


def staff_client(username: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/v1/staff/login", json={"username": username, "password": seed_demo.DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def login():
    return staff_client
