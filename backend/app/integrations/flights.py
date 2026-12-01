"""Adaptador de vuelos.

- Con RAPIDAPI_KEY: AeroDataBox (GET /flights/number/{number}/{date}).
- Sin clave: modo mock con vuelos de demo (fuente "mock"); el panel lo indica.

Caché por número+fecha (TTL 30 min) y límite mensual configurable para no agotar la cuota.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import httpx

from ..core.config import settings


@dataclass
class FlightInfo:
    number: str
    flight_date: date
    origin: str
    destination: str
    scheduled_departure_utc: datetime | None
    scheduled_arrival_utc: datetime | None
    estimated_departure_utc: datetime | None
    estimated_arrival_utc: datetime | None
    terminal: str | None
    status: str
    source: str
    checked_at: datetime


class FlightNotFound(Exception):
    pass


class FlightProviderUnavailable(Exception):
    pass


_CACHE: dict[tuple[str, date], tuple[datetime, list[FlightInfo]]] = {}
_USAGE: dict[str, int] = {}
CACHE_TTL = timedelta(minutes=30)

# Vuelos mock: (origen, destino, hora local de salida, hora local de llegada) en hora de Argentina (UTC-3).
# Para la demo real, reemplazar por vuelos que AeroDataBox devuelva para la fecha elegida.
MOCK_FLIGHTS: dict[str, tuple[str, str, str, str]] = {
    "AR1402": ("AEP", "MDZ", "08:00", "09:55"),
    "AR1406": ("AEP", "MDZ", "13:10", "15:05"),
    "FO5104": ("AEP", "MDZ", "14:00", "15:50"),
    "JA3072": ("AEP", "MDZ", "21:50", "23:45"),  # cruza medianoche al sumar la salida de terminal
    "AR1403": ("MDZ", "AEP", "10:30", "12:20"),
    "AR1407": ("MDZ", "AEP", "16:00", "17:50"),
    "AR1499": ("AEP", "MDZ", "02:00", "03:55"),  # fuera de horario de servicio
}
MOCK_DELAYS: dict[tuple[str, date], int] = {}  # minutos de demora simulada (solo pruebas etiquetadas)


def normalize_flight_number(number: str) -> str:
    return "".join(ch for ch in number.upper() if ch.isalnum())


def _mock(number: str, flight_date: date) -> list[FlightInfo]:
    if number not in MOCK_FLIGHTS:
        raise FlightNotFound(number)
    origin, dest, dep, arr = MOCK_FLIGHTS[number]
    art = timezone(timedelta(hours=-3))

    def at(hhmm: str, base: date) -> datetime:
        h, m = map(int, hhmm.split(":"))
        return datetime(base.year, base.month, base.day, h, m, tzinfo=art).astimezone(timezone.utc).replace(tzinfo=None)

    dep_dt = at(dep, flight_date)
    arr_dt = at(arr, flight_date)
    if arr_dt < dep_dt:
        arr_dt += timedelta(days=1)
    delay = timedelta(minutes=MOCK_DELAYS.get((number, flight_date), 0))
    return [FlightInfo(number, flight_date, origin, dest, dep_dt, arr_dt, dep_dt + delay, arr_dt + delay,
                       "A", "Delayed" if delay else "Expected", "mock", datetime.now(timezone.utc).replace(tzinfo=None))]


def _parse_dt(node: dict | None) -> datetime | None:
    if not node or not node.get("utc"):
        return None
    raw = node["utc"].replace("Z", "").strip()
    return datetime.fromisoformat(raw.replace(" ", "T")[:16])


def _aerodatabox(number: str, flight_date: date) -> list[FlightInfo]:
    month = flight_date.strftime("%Y-%m")
    if _USAGE.get(month, 0) >= settings.flight_monthly_limit:
        raise FlightProviderUnavailable("monthly_limit_reached")
    try:
        resp = httpx.get(
            f"https://aerodatabox.p.rapidapi.com/flights/number/{number}/{flight_date.isoformat()}",
            headers={"X-RapidAPI-Key": settings.rapidapi_key, "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"},
            params={"withAircraftImage": "false", "withLocation": "false"},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise FlightProviderUnavailable(str(exc)) from exc
    _USAGE[month] = _USAGE.get(month, 0) + 1
    if resp.status_code in (204, 404):
        raise FlightNotFound(number)
    if resp.status_code >= 300:
        raise FlightProviderUnavailable(f"HTTP {resp.status_code}")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    out = []
    for f in resp.json() or []:
        dep, arr = f.get("departure", {}), f.get("arrival", {})
        out.append(FlightInfo(
            number=number, flight_date=flight_date,
            origin=(dep.get("airport") or {}).get("iata", ""),
            destination=(arr.get("airport") or {}).get("iata", ""),
            scheduled_departure_utc=_parse_dt(dep.get("scheduledTime")),
            scheduled_arrival_utc=_parse_dt(arr.get("scheduledTime")),
            estimated_departure_utc=_parse_dt(dep.get("revisedTime")) or _parse_dt(dep.get("predictedTime")),
            estimated_arrival_utc=_parse_dt(arr.get("revisedTime")) or _parse_dt(arr.get("predictedTime")),
            terminal=arr.get("terminal") or dep.get("terminal"),
            status=f.get("status", "Unknown"), source="aerodatabox", checked_at=now,
        ))
    if not out:
        raise FlightNotFound(number)
    return out


def get_flight(number: str, flight_date: date, airport: str = "MDZ", force_refresh: bool = False) -> FlightInfo:
    """Devuelve el tramo que toca `airport` (llegada o salida)."""
    number = normalize_flight_number(number)
    key = (number, flight_date)
    cached = _CACHE.get(key)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if cached and not force_refresh and now - cached[0] < CACHE_TTL:
        legs = cached[1]
    else:
        legs = _aerodatabox(number, flight_date) if settings.rapidapi_key else _mock(number, flight_date)
        _CACHE[key] = (now, legs)
    for leg in legs:
        if airport in (leg.origin, leg.destination):
            return leg
    raise FlightNotFound(f"{number} no opera en {airport}")


def clear_cache():
    _CACHE.clear()
