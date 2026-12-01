from datetime import date, datetime, timezone

from .config import settings


def now_utc() -> datetime:
    """UTC naive (así lo guarda SQLite)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_local(dt_utc_naive: datetime) -> datetime:
    return dt_utc_naive.replace(tzinfo=timezone.utc).astimezone(settings.tz)


def local_to_utc_naive(dt_local: datetime) -> datetime:
    if dt_local.tzinfo is None:
        dt_local = dt_local.replace(tzinfo=settings.tz)
    return dt_local.astimezone(timezone.utc).replace(tzinfo=None)


def hotel_now() -> datetime:
    return datetime.now(settings.tz)


def hotel_today() -> date:
    return hotel_now().date()


def fmt_ars(cents: int, currency: str = "ARS") -> str:
    units = cents // 100
    return f"{currency} {units:,.0f}".replace(",", ".")


def fmt_local(dt_utc_naive: datetime | None) -> str | None:
    if dt_utc_naive is None:
        return None
    return to_local(dt_utc_naive).strftime("%d/%m/%Y %H:%M (hora de Mendoza)")
