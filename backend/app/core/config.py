"""Configuración por variables de entorno. Las claves viven solo en el servidor."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parents[2]

# Carga simple de backend/.env (sin dependencias). Las variables ya definidas en el entorno ganan.
_env_file = BASE_DIR / ".env"
if _env_file.exists() and not os.environ.get("SOTEO_SKIP_DOTENV"):
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        if "=" in _line and not _line.lstrip().startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


class Settings:
    database_url: str = _env("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'hotel_soteo_demo.sqlite3'}")
    hotel_tz_name: str = _env("HOTEL_TZ", "America/Argentina/Mendoza")
    public_base_url: str = _env("PUBLIC_BASE_URL", "http://localhost:8010").rstrip("/")
    reception_email: str = _env("RECEPTION_EMAIL", "recepcion@hotelsoteo.demo")

    # Secretos (en producción SIEMPRE por entorno; los defaults son solo para desarrollo local)
    agent_secret: str = _env("AGENT_SECRET", "dev-agent-secret")
    signing_secret: str = _env("SIGNING_SECRET", "dev-signing-secret-change-me")
    document_hmac_secret: str = _env("DOCUMENT_HMAC_SECRET", "dev-document-hmac-change-me")

    # Correo (Resend). Sin clave → modo consola: se registra el envío como "console".
    resend_api_key: str = _env("RESEND_API_KEY")
    resend_from_email: str = _env("RESEND_FROM_EMAIL", "Hotel Soteo <onboarding@resend.dev>")
    # Clave de firma del webhook de Resend (empieza con whsec_). Sin ella, el webhook responde 503.
    resend_webhook_secret: str = _env("RESEND_WEBHOOK_SECRET")

    # Vuelos (AeroDataBox por RapidAPI). Sin clave → modo mock con vuelos de demo.
    rapidapi_key: str = _env("RAPIDAPI_KEY")
    flight_monthly_limit: int = int(_env("FLIGHT_MONTHLY_LIMIT", "300"))

    # Vencimientos
    quote_minutes: int = 15
    hold_minutes: int = 30
    booking_context_minutes: int = 120
    room_context_minutes: int = 30
    claimant_code_minutes: int = 10
    pickup_code_days: int = 7
    max_attempts: int = 5

    cookie_secure: bool = _env("COOKIE_SECURE", "false").lower() == "true"

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.hotel_tz_name)

    @property
    def email_mode(self) -> str:
        return "resend" if self.resend_api_key else "console"

    @property
    def flights_mode(self) -> str:
        return "aerodatabox" if self.rapidapi_key else "mock"


settings = Settings()
