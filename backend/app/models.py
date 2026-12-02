"""Las 17 tablas funcionales de la demo (spec 6.2).

Importes en centavos enteros. Fechas de estadía como DATE local. Eventos en UTC naive.
"""
from datetime import date, datetime

from sqlalchemy import (
    JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.db import Base
from .core.timeutil import now_utc


class Floor(Base):
    __tablename__ = "floors"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(Integer, unique=True)
    label: Mapped[str] = mapped_column(String(50))


class RoomType(Base):
    __tablename__ = "room_types"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)
    nightly_rate_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="ARS")
    description: Mapped[str] = mapped_column(Text, default="")
    amenities_json: Mapped[list] = mapped_column(JSON, default=list)
    # {"choices": {"matrimonial": "...", "separadas": "..."}, "note": "..."}
    beds_json: Mapped[dict] = mapped_column(JSON, default=dict)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(10), unique=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id"), index=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    floor: Mapped[Floor] = relationship()
    room_type: Mapped[RoomType] = relationship()


class Quote(Base):
    __tablename__ = "quotes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id"))
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date] = mapped_column(Date)
    guest_count: Mapped[int] = mapped_column(Integer)
    total_cents: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    room_type: Mapped[RoomType] = relationship()


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (Index("ix_bookings_dates_status", "check_in", "check_out", "status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    quote_id: Mapped[str | None] = mapped_column(ForeignKey("quotes.id"), nullable=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    guest_name: Mapped[str] = mapped_column(String(120))
    document_lookup_hash: Mapped[str] = mapped_column(String(64), index=True)
    document_last3: Mapped[str] = mapped_column(String(3), default="")  # solo para que recepción reconozca
    email: Mapped[str] = mapped_column(String(200))
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date] = mapped_column(Date)
    adults: Mapped[int] = mapped_column(Integer, default=1)
    children: Mapped[int] = mapped_column(Integer, default=0)
    extras_json: Mapped[dict] = mapped_column(JSON, default=dict)
    total_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="ARS")
    status: Mapped[str] = mapped_column(String(30), default="pending_demo_payment")
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    checkout_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    demo_paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stay_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    checked_in_by: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    checked_out_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    checked_out_by: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    conversation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    room: Mapped[Room] = relationship()


class EmailDelivery(Base):
    __tablename__ = "email_deliveries"
    __table_args__ = (UniqueConstraint("transfer_request_id", "kind", "schedule_version", name="uq_transfer_email"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    lost_item_case_id: Mapped[int | None] = mapped_column(ForeignKey("lost_item_cases.id"), nullable=True)
    transfer_request_id: Mapped[int | None] = mapped_column(ForeignKey("transfer_requests.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(40))
    schedule_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recipient: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | sent | console | failed · webhook: delayed | delivered | bounced | complained | suppressed
    resend_email_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


class HotelContent(Base):
    __tablename__ = "hotel_content"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))  # service | policy | place | system
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    need: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    budget: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact: Mapped[str | None] = mapped_column(String(200), nullable=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    source: Mapped[str] = mapped_column(String(20))  # public | room_service
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


class FoundItem(Base):
    __tablename__ = "found_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(50))
    brand: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    distinctive_feature: Mapped[str | None] = mapped_column(Text, nullable=True)
    room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id"), nullable=True)
    place: Mapped[str | None] = mapped_column(String(100), nullable=True)
    found_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    custody_location: Mapped[str] = mapped_column(String(100))
    photo_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    registered_by: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="unclaimed")
    room: Mapped[Room | None] = relationship()


class LostItemCase(Base):
    __tablename__ = "lost_item_cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    found_item_id: Mapped[int | None] = mapped_column(ForeignKey("found_items.id"), unique=True, nullable=True)
    claimant_name: Mapped[str] = mapped_column(String(120))
    claimant_document_hash: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(50))
    brand: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    distinctive_feature: Mapped[str | None] = mapped_column(Text, nullable=True)
    lost_place: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_email_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    priority: Mapped[str] = mapped_column(String(10), default="normal")  # critical | high | normal
    status: Mapped[str] = mapped_column(String(20), default="searching", index=True)
    claimant_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claimant_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    claimant_code_attempts: Mapped[int] = mapped_column(Integer, default=0)
    identity_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    pickup_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pickup_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_by: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    delivered_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    booking: Mapped[Booking | None] = relationship()
    found_item: Mapped[FoundItem | None] = relationship()


class MenuItem(Base):
    __tablename__ = "menu_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    category: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text, default="")
    ingredients: Mapped[str] = mapped_column(Text, default="")
    allergens_json: Mapped[list] = mapped_column(JSON, default=list)
    allergens_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    price_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="ARS")
    stock_qty: Mapped[int] = mapped_column(Integer, default=10)
    sale_from: Mapped[str] = mapped_column(String(5), default="12:00")
    sale_until: Mapped[str] = mapped_column(String(5), default="22:30")
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class RoomRequest(Base):
    __tablename__ = "room_requests"
    __table_args__ = (Index("ix_room_requests_room_status", "room_id", "status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id"), nullable=True)
    floor_id: Mapped[int | None] = mapped_column(ForeignKey("floors.id"), nullable=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    parent_request_id: Mapped[int | None] = mapped_column(ForeignKey("room_requests.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(20))  # food | food_delivery | towels | housekeeping | maintenance | review | global
    team: Mapped[str] = mapped_column(String(20))  # kitchen | room_service | housekeeping | maintenance | reception | all
    description: Mapped[str] = mapped_column(Text, default="")
    items_json: Mapped[list] = mapped_column(JSON, default=list)
    total_cents: Mapped[int] = mapped_column(Integer, default=0)
    payment_method: Mapped[str | None] = mapped_column(String(20), nullable=True)  # to_be_defined | included_in_plan
    meal: Mapped[str | None] = mapped_column(String(10), nullable=True)  # almuerzo | cena (franja del pedido de comida)
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    priority_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope: Mapped[str] = mapped_column(String(10), default="room")  # room | global
    status: Mapped[str] = mapped_column(String(20), default="pending")
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    eta_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    pending_change_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    change_status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # pending | accepted | rejected
    history_json: Mapped[list] = mapped_column(JSON, default=list)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    room: Mapped[Room | None] = relationship()


class RoomRequestFollowUp(Base):
    __tablename__ = "room_request_follow_ups"
    id: Mapped[int] = mapped_column(primary_key=True)
    room_request_id: Mapped[int] = mapped_column(ForeignKey("room_requests.id"))
    conversation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    observed_status: Mapped[str] = mapped_column(String(20))
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


class StaffUser(Base):
    __tablename__ = "staff_users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))  # admin | reception | kitchen | housekeeping | room_service | maintenance | transport
    team: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(200))
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    all_floors: Mapped[bool] = mapped_column(Boolean, default=False)
    floor_ids_json: Mapped[list] = mapped_column(JSON, default=list)
    supervised_teams_json: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_recipient_read", "recipient_user_id", "read_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_user_id: Mapped[int] = mapped_column(ForeignKey("staff_users.id"))
    type: Mapped[str] = mapped_column(String(40))
    resource: Mapped[str] = mapped_column(String(60))  # p. ej. "room_request:12"
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TransferRun(Base):
    __tablename__ = "transfer_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    direction: Mapped[str] = mapped_column(String(20))  # airport_to_hotel | hotel_to_airport
    airport: Mapped[str] = mapped_column(String(5), default="MDZ")
    terminal: Mapped[str | None] = mapped_column(String(10), nullable=True)
    service_date: Mapped[date] = mapped_column(Date)
    departure_at: Mapped[datetime] = mapped_column(DateTime)  # UTC: recogida o salida del hotel
    arrival_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, default=8)
    vehicle: Mapped[str | None] = mapped_column(String(50), nullable=True)
    driver: Mapped[str | None] = mapped_column(String(80), nullable=True)
    driver_user_id: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    schedule_version: Mapped[int] = mapped_column(Integer, default=1)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class TransferRequest(Base):
    __tablename__ = "transfer_requests"
    __table_args__ = (Index("ix_transfer_requests_booking_direction", "booking_id", "direction"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("transfer_runs.id"), nullable=True, index=True)
    direction: Mapped[str] = mapped_column(String(20))
    service_date: Mapped[date] = mapped_column(Date)
    airport: Mapped[str] = mapped_column(String(5), default="MDZ")
    terminal: Mapped[str | None] = mapped_column(String(10), nullable=True)
    flight_number: Mapped[str] = mapped_column(String(10))
    flight_date: Mapped[date] = mapped_column(Date)
    passengers: Mapped[int] = mapped_column(Integer)
    flight_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # UTC
    flight_estimated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    flight_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    flight_provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    flight_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    flight_unverified: Mapped[bool] = mapped_column(Boolean, default=False)
    target_time_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # UTC: recogida mínima o salida máxima
    quoted_price_cents: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="ARS")
    offer_version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="requested")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    booking: Mapped[Booking] = relationship()
    run: Mapped[TransferRun | None] = relationship()
