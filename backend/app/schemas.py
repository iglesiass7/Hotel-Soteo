"""Esquemas de entrada. Las `description` las ve el LLM de ElevenLabs: escribirlas claras."""
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field

try:  # EmailStr necesita email-validator; si no está, usamos str.
    import email_validator  # noqa: F401
except ImportError:  # pragma: no cover
    EmailStr = str  # type: ignore


class AvailabilityIn(BaseModel):
    check_in: date = Field(description="Fecha de entrada absoluta YYYY-MM-DD (confirmada con el huésped)")
    check_out: date = Field(description="Fecha de salida absoluta YYYY-MM-DD")
    adults: int = Field(ge=1, description="Cantidad de adultos")
    children: int = Field(0, ge=0, description="Cantidad de menores")
    conversation_id: str | None = Field(None, description="system__conversation_id de ElevenLabs")


class TransferLegIn(BaseModel):
    direction: str = Field(description="airport_to_hotel u hotel_to_airport")
    airport: str = Field("MDZ", description="Código IATA; el hotel atiende MDZ")
    flight_number: str = Field(description="Número de vuelo, p. ej. AR1402")
    flight_date: date = Field(description="Fecha del vuelo YYYY-MM-DD")
    passengers: int = Field(ge=1, description="Pasajeros de ese vuelo")
    price_cents: int | None = Field(None, description="Precio devuelto por check_transfer_offer (centavos)")
    offer_version: int | None = Field(None, description="offer_version devuelto por check_transfer_offer")


class ExtraIn(BaseModel):
    code: str = Field(description="desayuno | almuerzo | cena | spa")
    persons: int | None = Field(None, description="Cuántas personas lo toman; si no se indica, todos los huéspedes")


class BookingPriceIn(BaseModel):
    quote_id: str = Field(description="quote_id de la opción elegida en search_availability")
    extras: list[ExtraIn] = Field(default_factory=list, description="Extras con cargo que pidió el huésped (opcional)")
    transfers: list[TransferLegIn] = Field(default_factory=list, description="Trayectos de traslado aceptados (opcional)")


class BookingHoldIn(BaseModel):
    quote_id: str = Field(description="quote_id de la opción elegida en search_availability")
    guest_name: str = Field(description="Nombre y apellido del titular")
    document: str = Field(description="Número de documento (ficticio en la demo)")
    email: EmailStr = Field(description="Correo leído de vuelta y confirmado")
    confirmed: bool = Field(description="true solo si el huésped confirmó explícitamente el resumen")
    idempotency_key: str = Field(description="Clave única de esta acción, p. ej. conversation_id + '-hold'")
    conversation_id: str | None = None
    transfers: list[TransferLegIn] = Field(default_factory=list, description="Trayectos de traslado aceptados (opcional)")
    extras: list[ExtraIn] = Field(default_factory=list, description="Extras con cargo confirmados: desayuno, almuerzo, cena, spa")
    bed_preference: str | None = Field(None, description="Camas elegidas: matrimonial | separadas (según beds.codes de la categoría)")


class PaymentEmailIn(BaseModel):
    booking_context_id: str = Field(description="booking_context_id devuelto por create_booking_hold (no leerlo en voz alta)")
    email: EmailStr | None = Field(None, description="Solo si el huésped corrigió el correo")


class LeadIn(BaseModel):
    need: str = Field(description="Qué buscaba la persona (categoría, fechas, motivo)")
    reason: str | None = Field(None, description="Motivo de no conversión")
    budget: str | None = Field(None, description="Presupuesto mencionado")
    consent: bool = Field(description="true si dio permiso para contactarla o registrar el interés")
    contact: str | None = Field(None, description="Correo o teléfono, solo con consentimiento")
    room_context_id: str | None = Field(None, description="Solo agente interno: para mejora de categoría")


class TransferOfferIn(BaseModel):
    direction: str = Field(description="airport_to_hotel u hotel_to_airport")
    airport: str = Field("MDZ")
    flight_number: str
    flight_date: date
    passengers: int = Field(ge=1)


class AddTransferIn(BaseModel):
    booking_context_id: str
    leg: TransferLegIn
    confirmed: bool


class GuestStayIn(BaseModel):
    name: str
    document: str
    reference: str | None = None
    room_number: str | None = None


class LostCaseIn(GuestStayIn):
    category: str = Field(description="Tipo de objeto en una palabra: celular, billetera, pasaporte, campera...")
    brand: str | None = Field(None, description="Marca según el reclamante")
    color: str | None = Field(None, description="Color según el reclamante")
    distinctive_feature: str | None = Field(None, description="Rasgo poco común descripto por el reclamante")
    lost_place: str | None = Field(None, description="Dónde cree que lo perdió")
    description: str | None = None
    contact_email: str | None = Field(None, description="Correo para avisos (opcional)")
    travel_within_hours: int | None = Field(None, description="En cuántas horas viaja, si viaja pronto")
    idempotency_key: str


class ClaimantVerifyIn(BaseModel):
    case_reference: str
    code: str


class RoomContextIn(BaseModel):
    room_number: str = Field(description="Número de habitación dicho por el huésped")
    conversation_id: str | None = None


class RoomStayIn(BaseModel):
    room_context_id: str | None = Field(None, description="room_context_id devuelto por validate_room_context")
    room_number: str | None = Field(None, description="Número de habitación, si no hay room_context_id")


class RoomRequestIn(BaseModel):
    room_context_id: str
    type: str = Field(description="food | towels | housekeeping | amenities | maintenance")
    items: list[dict] = Field(default_factory=list, description="Para comida: [{name, quantity}]. Para toallas/batas: [{name, quantity}]")
    detail: str = Field("", description="Descripción del pedido o del problema y si se puede entrar a la habitación")
    priority: str = Field("normal", description="urgent | medium | normal según lo que cuenta el huésped")
    priority_reason: str = Field("", description="Por qué se eligió esa prioridad")
    confirmed: bool
    idempotency_key: str
    conversation_id: str | None = None


class RoomRequestSearchIn(BaseModel):
    room_context_id: str
    type: str | None = None
    reference: str | None = None


class FollowUpIn(BaseModel):
    room_context_id: str
    reason: str
    idempotency_key: str
    conversation_id: str | None = None
    new_priority: str | None = None
    new_priority_reason: str | None = None


class AmendIn(BaseModel):
    room_context_id: str
    new_items: list[dict] = Field(description="Pedido FINAL con cantidades totales, ya aclarado con el huésped")
    expected_version: int
    confirmed: bool
    idempotency_key: str


class CancelIn(BaseModel):
    room_context_id: str
    reason: str
    expected_version: int
    confirmed: bool
    idempotency_key: str


# ---------------------------------------------------------------- panel
class LoginIn(BaseModel):
    username: str
    password: str


class FloorCoverageIn(BaseModel):
    all_floors: bool
    floor_ids: list[int] = Field(default_factory=list)


class NotificationPrefsIn(BaseModel):
    notifications_enabled: bool


class ResolveChangeIn(BaseModel):
    accept: bool
    reason: str | None = None


class EtaIn(BaseModel):
    minutes: int = Field(ge=1, le=240)


class PriorityIn(BaseModel):
    priority: str
    reason: str


class GlobalTaskIn(BaseModel):
    description: str
    priority: str = "normal"


class FoundItemIn(BaseModel):
    category: str
    brand: str | None = None
    color: str | None = None
    distinctive_feature: str | None = None
    room_number: str | None = None
    place: str | None = None
    custody_location: str
    photo_url: str | None = None


class ManualIssueIn(BaseModel):
    found_item_id: int
    identity_checked: bool
    note: str | None = None  # comprobación realizada; queda con empleado y fecha


class RedeemIn(BaseModel):
    case_id: int
    code: str
    receiver_name: str
    identity_checked: bool


class DateOverrideIn(BaseModel):
    direction: str
    enabled: bool
    windows: list[list[str]] | None = None
    reason: str


class ProposeRunsIn(BaseModel):
    service_date: date
    direction: str


class ConfirmRunIn(BaseModel):
    vehicle: str
    driver: str
    departure_local: datetime | None = None
    driver_user_id: int | None = None


class RescheduleIn(BaseModel):
    new_departure_local: datetime


class KeepScheduleIn(BaseModel):
    notify: bool = True


class MoveIn(BaseModel):
    target_run_id: int


class CancelTransferIn(BaseModel):
    reason: str


class DriverMarkIn(BaseModel):
    status: str


class ServiceOverrideIn(BaseModel):
    closed: bool
    reason: str
    hours: dict | None = None


class MenuItemPatch(BaseModel):
    price_cents: int | None = None
    stock_qty: int | None = None
    available: bool | None = None
