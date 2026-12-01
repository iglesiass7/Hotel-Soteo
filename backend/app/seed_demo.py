"""Carga la base de demo. Fechas relativas al día de la presentación.

Uso:  python -m app.seed_demo --reset
"""
import argparse
from datetime import datetime, time, timedelta

from sqlalchemy import select

from .core.db import Base, SessionLocal, engine
from .core.security import document_lookup_hash, hash_password, hash_secret
from .core.timeutil import hotel_today, local_to_utc_naive, now_utc
from .models import (
    Booking, FoundItem, Floor, HotelContent, Lead, LostItemCase, MenuItem, Room, RoomRequest, RoomType, StaffUser,
)

DEMO_PASSWORD = "demo1234"
DEMO_PIN_205 = "4321"

PLACES = [
    # TODO_VERIFICAR: reemplazar source_url por la URL oficial antes de la demo (spec sección 12.3).
    ("parque-san-martin", "Parque General San Martín", "park", "Av. del Libertador, Ciudad de Mendoza (Portones del Parque)",
     ["naturaleza", "caminata", "parque"], "TODO_VERIFICAR: sitio oficial Gobierno de Mendoza"),
    ("cerro-gloria", "Cerro de la Gloria", "viewpoint", "Dentro del Parque General San Martín",
     ["mirador", "historia", "monumento"], "TODO_VERIFICAR: sitio oficial Gobierno de Mendoza"),
    ("museo-moyano", "Museo de Ciencias Naturales Juan Cornelio Moyano", "museum", "Parque General San Martín, Ciudad de Mendoza",
     ["museo", "ciencia", "naturaleza"], "TODO_VERIFICAR: sitio oficial Gobierno de Mendoza"),
    ("la-marchigiana-centro", "La Marchigiana Centro", "restaurant", "Patricias Mendocinas 1550, Ciudad de Mendoza",
     ["pasta", "pastas", "italiana"], "TODO_VERIFICAR: sitio oficial de La Marchigiana"),
]

MENU = [
    ("Bife de chorizo con papas", "carnes", "Bife de 350 g a la parrilla con papas rústicas", "carne vacuna, papa, sal, aceite de oliva", [], 2400000),
    ("Lomo al malbec", "carnes", "Medallón de lomo con reducción de malbec y puré", "carne vacuna, vino malbec, papa, manteca, leche", ["lácteos"], 2900000),
    ("Trucha a la manteca", "pescados", "Trucha patagónica con vegetales grillados", "trucha, manteca, limón, vegetales", ["pescado", "lácteos"], 2600000),
    ("Salmón grillado", "pescados", "Salmón rosado con ensalada verde", "salmón, lechuga, rúcula, limón", ["pescado"], 3100000),
    ("Combinado de sushi 15 piezas", "sushi", "Rolls y nigiris variados", "arroz, salmón, langostinos, palta, alga nori, soja", ["pescado", "crustáceos", "soja"], 2800000),
    ("Roll Mendoza", "sushi", "Roll de salmón, queso crema y almendras", "arroz, salmón, queso crema, almendras, alga nori", ["pescado", "lácteos", "frutos secos"], 1900000),
    ("Flan casero con dulce de leche", "postres", "Flan de la casa", "huevo, leche, azúcar, dulce de leche", ["huevo", "lácteos"], 800000),
    ("Agua mineral 500 ml", "bebidas", "Con o sin gas", "agua", [], 250000),
]

STAFF = [
    ("admin", "Ana Admin", "admin", "admin", False, [], ["housekeeping", "room_service", "maintenance", "kitchen"]),
    ("recepcion", "Rocío Recepción", "reception", "reception", False, [], []),
    ("cocina", "Carlos Cocina", "kitchen", "kitchen", False, [], []),
    ("limpieza1", "Laura Limpieza (pisos 1 y 2)", "housekeeping", "housekeeping", False, [1, 2], []),
    ("limpieza2", "Lidia Limpieza (piso 3)", "housekeeping", "housekeeping", False, [3], []),
    ("roomservice", "Ramiro Room Service", "room_service", "room_service", True, [], []),
    ("mantenimiento", "Mario Mantenimiento", "maintenance", "maintenance", True, [], []),
    ("encargada", "Elena Encargada", "housekeeping", "housekeeping", True, [], ["housekeeping", "room_service", "maintenance", "kitchen"]),
    ("chofer", "Chelo Chofer", "transport", "transport", False, [], []),
]


def reset_schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def seed():
    db = SessionLocal()
    today = hotel_today()
    if db.scalar(select(Floor.id)):
        print("La base ya tiene datos. Usá --reset para reiniciar la demo.")
        return

    floors = {n: Floor(number=n, label=f"Piso {n}") for n in (1, 2, 3)}
    db.add_all(floors.values())
    rt = {
        "Estándar": RoomType(name="Estándar", capacity=2, nightly_rate_cents=8_000_000,
                             description="Habitación simple, con las comodidades básicas.",
                             amenities_json=["wifi", "baño privado"],
                             beds_json={"choices": {"matrimonial": "una cama matrimonial",
                                                    "separadas": "dos camas individuales"},
                                        "note": "Se elige al reservar: matrimonial o camas separadas."}),
        "Confort": RoomType(name="Confort", capacity=3, nightly_rate_cents=12_000_000,
                            description="Más comodidades: televisión y colchón de mayor confort.",
                            amenities_json=["wifi", "baño privado", "TV", "colchón de mayor confort"],
                            beds_json={"choices": {"matrimonial": "una cama matrimonial",
                                                   "separadas": "dos camas individuales"},
                                       "note": "Se elige al reservar. Para una tercera persona se suma una cama individual."}),
        "Suite Jacuzzi": RoomType(name="Suite Jacuzzi", capacity=4, nightly_rate_cents=18_000_000,
                                  description="La mejor categoría: todo lo de Confort más jacuzzi privado.",
                                  amenities_json=["wifi", "baño privado", "TV", "colchón de mayor confort", "jacuzzi privado"],
                                  beds_json={"choices": {"king": "una cama king size"},
                                             "note": "Cama king size; para 3 o 4 personas se suma un sofá cama doble."}),
    }
    db.add_all(rt.values())
    db.flush()
    # 205 registrada en el piso 1 a propósito: el número NO determina el piso.
    room_defs = [("101", 1, "Estándar"), ("102", 1, "Confort"), ("103", 1, "Estándar"), ("205", 1, "Confort"),
                 ("201", 2, "Estándar"), ("202", 2, "Confort"), ("203", 2, "Estándar"),
                 ("301", 3, "Suite Jacuzzi"), ("302", 3, "Suite Jacuzzi"), ("303", 3, "Confort")]
    rooms = {n: Room(number=n, floor_id=floors[f].id, room_type_id=rt[t].id) for n, f, t in room_defs}
    db.add_all(rooms.values())

    services = [
        ("breakfast", "Desayuno", {"hours": {"open": "07:00", "close": "10:30"}, "included": "No incluido: se agrega a la reserva con cargo (ver extras)"}),
        ("restaurant", "Restaurante del hotel", {"hours": {"open": "12:00", "close": "23:00"}, "included": "Almuerzo y cena con cargo (se pueden agregar a la reserva)", "notes": "Carnes, pescados y sushi. Sin pastas."}),
        ("room_service", "Comida a la habitación", {"hours": {"open": "12:00", "close": "22:30"}, "notes": "Pago a definir en esta demo."}),
        ("spa", "Spa", {"hours": {"open": "10:00", "close": "21:00"}, "included": "No incluido: el acceso se agrega a la reserva con cargo (ver extras); sin tratamientos reservables en la demo"}),
        ("sauna", "Sauna (dentro del spa)", {"hours": {"open": "10:00", "close": "20:00"}, "included": "Incluido en el acceso al spa (con cargo)"}),
    ]
    for slug, title, det in services:
        db.add(HotelContent(kind="service", slug=slug, title=title, details_json={**det, "date_overrides": {}}))
    db.add(HotelContent(kind="service", slug="transfer", title="Traslado aeropuerto (combi compartida)", details_json={
        "airport": "MDZ", "default_enabled": True, "offer_version": 1, "currency": "ARS",
        "price_per_person_cents": 1_500_000, "daily_capacity": 16, "vehicle_capacity": 8,
        "travel_minutes": 30, "terminal_exit_minutes": 30, "max_wait_minutes": 45, "airport_buffer_minutes": 120,
        "windows": {"airport_to_hotel": [["00:00", "01:30"], ["06:00", "23:59"]], "hotel_to_airport": [["04:00", "21:00"]]},
        "date_overrides": {},
    }))
    # Extras con cargo (precios ficticios de demo, por persona y por noche). Editables por administración.
    db.add(HotelContent(kind="system", slug="extras", title="Extras de la estadía", details_json={"items": {
        "breakfast": {"name": "Desayuno", "price_cents": 1_500_000, "unit": "por persona por noche", "notes": "07:00 a 10:30"},
        "lunch": {"name": "Almuerzo en el restaurante", "price_cents": 2_500_000, "unit": "por persona por noche", "notes": "menú del día"},
        "dinner": {"name": "Cena en el restaurante", "price_cents": 3_000_000, "unit": "por persona por noche", "notes": "menú del día"},
        "spa": {"name": "Acceso al spa y sauna", "price_cents": 2_000_000, "unit": "por persona por noche", "notes": "spa 10:00 a 21:00, sauna hasta 20:00"},
    }}))
    db.add(HotelContent(kind="policy", slug="policy-checkin", title="Horarios de ingreso y salida (demo)",
                        details_json={"text": "Check-in desde las 14:00 y check-out hasta las 10:00 (datos ficticios de la demo)."}))
    db.add(HotelContent(kind="policy", slug="policy-hold", title="Pre-reservas",
                        details_json={"text": "La pre-reserva se guarda 30 minutos hasta completar el pago de demostración."}))
    db.add(HotelContent(kind="policy", slug="policy-towels", title="Batas y toallas",
                        details_json={"text": "Sin cargo, sujetas a disponibilidad del personal."}))
    for slug, title, cat, addr, tags, url in PLACES:
        db.add(HotelContent(kind="place", slug=slug, title=title,
                            details_json={"category": cat, "address": addr, "tags": tags, "source_url": url}))
    for name, cat, desc, ingr, allergens, price in MENU:
        db.add(MenuItem(name=name, category=cat, description=desc, ingredients=ingr, allergens_json=allergens,
                        price_cents=price, stock_qty=20, sale_from="12:00", sale_until="22:30"))
    staff = {}
    for username, name, role, team, all_floors, floor_numbers, supervised in STAFF:
        u = StaffUser(username=username, name=name, role=role, team=team, password_hash=hash_password(DEMO_PASSWORD),
                      all_floors=all_floors, floor_ids_json=[floors[n].id for n in floor_numbers],
                      supervised_teams_json=supervised)
        db.add(u)
        staff[username] = u
    db.flush()

    def booking(ref, room, name, doc, email, cin, cout, status, stay=None, **kw):
        b = Booking(reference=ref, room_id=rooms[room].id, guest_name=name, document_lookup_hash=document_lookup_hash(doc),
                    document_last3=doc[-3:], email=email, check_in=cin, check_out=cout, adults=kw.pop("adults", 2),
                    total_cents=rooms[room].room_type.nightly_rate_cents * (cout - cin).days if rooms[room].room_type else 0,
                    status=status, stay_status=stay, **kw)
        db.add(b)
        return b

    db.flush()
    for r in rooms.values():
        db.refresh(r)
    booking("SOT-LLEGA1", "101", "Sofía Pereyra", "40111222", "sofia.demo@example.com", today, today + timedelta(days=2),
            "confirmed_demo_paid", "expected", demo_paid_at=now_utc())
    booking("SOT-ALOJ205", "205", "Diego Ramírez", "35222333", "diego.demo@example.com", today - timedelta(days=1),
            today + timedelta(days=2), "confirmed_demo_paid", "checked_in", demo_paid_at=now_utc(),
            checked_in_at=now_utc() - timedelta(hours=20), checked_in_by=staff["recepcion"].id,
            room_pin_hash=hash_secret(DEMO_PIN_205))
    booking("SOT-PEND01", "102", "Valentina Sosa", "38444555", "valentina.demo@example.com", today + timedelta(days=10),
            today + timedelta(days=12), "pending_demo_payment", hold_expires_at=now_utc() + timedelta(minutes=25))
    lucia = booking("SOT-LUCIA1", "102", "Lucía Fernández", "30111222", "lucia.demo@example.com", today - timedelta(days=6),
                    today - timedelta(days=3), "confirmed_demo_paid", "checked_out", demo_paid_at=now_utc() - timedelta(days=8),
                    checked_out_at=now_utc() - timedelta(days=3))
    martin = booking("SOT-MARTIN", "301", "Martín Gómez", "27999888", "martin.demo@example.com", today - timedelta(days=9),
                     today - timedelta(days=5), "confirmed_demo_paid", "checked_out", demo_paid_at=now_utc() - timedelta(days=12),
                     checked_out_at=now_utc() - timedelta(days=5))
    db.flush()

    # Celular encontrado ANTES de cualquier reclamo (para el escenario "hallazgo previo").
    db.add(FoundItem(category="celular", brand="samsung", color="negro",
                     distinctive_feature="funda transparente con las iniciales LF y sticker de un gato",
                     room_id=rooms["102"].id, place="mesa de luz",
                     found_at=local_to_utc_naive(datetime.combine(today - timedelta(days=3), time(11, 0))),
                     custody_location="Caja fuerte de recepción, estante B", registered_by=staff["recepcion"].id))
    # Reclamo abierto sin hallazgo (para el escenario "hallazgo posterior").
    db.add(LostItemCase(reference="LO-MARTIN", booking_id=martin.id, claimant_name="Martín Gómez",
                        claimant_document_hash=document_lookup_hash("27999888"), category="billetera", brand="prune",
                        color="marron", distinctive_feature="cuero gastado con iniciales MG grabadas",
                        lost_place="habitación 301", email=martin.email, priority="normal", status="searching",
                        identity_verified_at=now_utc() - timedelta(days=4),
                        contact_email_verified_at=now_utc() - timedelta(days=4)))
    # Dos anteojos parecidos sin reclamo + un reclamo vago → revisión manual (pantalla S32).
    for feature, custody in (("patillas finas doradas", "Armario A · casillero 04"),
                             ("estuche rígido negro", "Armario A · casillero 05")):
        db.add(FoundItem(category="anteojos", color="negro", distinctive_feature=feature, place="lobby",
                         found_at=local_to_utc_naive(datetime.combine(today - timedelta(days=1), time(18, 30))),
                         custody_location=custody, registered_by=staff["recepcion"].id))
    db.add(LostItemCase(reference="LO-EVA", claimant_name="Eva Gómez", claimant_document_hash=document_lookup_hash("33555666"),
                        category="anteojos", color="negro", lost_place="lobby", description="Anteojos negros, no recuerda más.",
                        email="eva.demo@example.com",
                        priority="normal", status="manual_review"))
    # Caso ya cerrado: objeto entregado.
    llave = FoundItem(category="llave", color="plateado", distinctive_feature="llavero de un mate", place="restaurante",
                      found_at=local_to_utc_naive(datetime.combine(today - timedelta(days=8), time(21, 0))),
                      custody_location="Caja fuerte de recepción, estante A", registered_by=staff["recepcion"].id,
                      status="delivered")
    db.add(llave)
    db.flush()
    db.add(LostItemCase(reference="LO-ENTREG", booking_id=martin.id, found_item_id=llave.id, claimant_name="Martín Gómez",
                        claimant_document_hash=document_lookup_hash("27999888"), category="llave", color="plateado",
                        distinctive_feature="llavero de un mate", lost_place="restaurante", email=martin.email,
                        priority="normal", status="delivered", identity_verified_at=now_utc() - timedelta(days=7),
                        contact_email_verified_at=now_utc() - timedelta(days=7), delivered_at=now_utc() - timedelta(days=6),
                        delivered_by=staff["recepcion"].id, delivered_to="Martín Gómez"))
    # Oportunidades comerciales (pantalla S12).
    aloj = db.scalar(select(Booking).where(Booking.reference == "SOT-ALOJ205"))
    db.add_all([
        Lead(need="Interés en pasar a la Suite Jacuzzi", reason="Aniversario", consent=True, contact="Habitación 205",
             booking_id=aloj.id if aloj else None, source="room_service", status="pending_followup"),
        Lead(need="Consulta de alojamiento · 3 noches en enero", budget="ARS 300.000", consent=True,
             contact="consulta.demo@example.com", source="public", status="pending_followup"),
        Lead(need="Consulta de precios para un grupo de 6", consent=False, source="public", status="new"),
    ])
    db.commit()

    # 10 huéspedes ficticios en 3 vuelos para la demo de combis (día +5).
    from .services.transfers import create_requests_from_booking, revalidate_leg
    tday = today + timedelta(days=5)
    groups = [("SOT-COMBI1", "103", "Pablo Ríos", "AR1406", 3), ("SOT-COMBI2", "201", "Carla Núñez", "FO5104", 2),
              ("SOT-COMBI3", "202", "Juan Ibáñez", "AR1406", 2), ("SOT-COMBI4", "203", "Mora Díaz", "AR1402", 2),
              ("SOT-COMBI5", "303", "Iván Paz", "FO5104", 1)]
    for i, (ref, room, name, flight, pax) in enumerate(groups):
        leg = revalidate_leg(db, {"direction": "airport_to_hotel", "airport": "MDZ", "flight_number": flight,
                                  "flight_date": tday.isoformat(), "passengers": pax})
        b = booking(ref, room, name, f"2000000{i}", f"combi{i + 1}.demo@example.com", tday, tday + timedelta(days=3),
                    "confirmed_demo_paid", "expected", demo_paid_at=now_utc(), adults=pax, extras_json={"transfers": [leg]})
        db.flush()
        b.total_cents += leg["price_cents"]
        create_requests_from_booking(db, b)
    db.commit()
    db.close()
    print(f"""
Base de demo creada ({today}).
  Usuarios del panel (contraseña: {DEMO_PASSWORD}): {', '.join(s[0] for s in STAFF)}
  Huésped alojado: habitación 205 (piso 1) · PIN de demo {DEMO_PIN_205}  ← solo para quien presenta
  Objetos: celular Samsung en custodia (estadía de Lucía Fernández, doc 30111222) · reclamo abierto LO-MARTIN
  Combis: 10 pasajeros en 3 vuelos para el {tday}
""")


def seed_tasks():
    """Tareas de ejemplo para los tableros del personal (solo demo por CLI; los tests no las usan)."""
    from .models import RoomRequestFollowUp

    db = SessionLocal()
    if db.scalar(select(RoomRequest).limit(1)) is not None:
        db.close()
        return
    rooms = {r.number: r for r in db.scalars(select(Room)).all()}
    staff = {u.username: u for u in db.scalars(select(StaffUser)).all()}
    aloj = db.scalar(select(Booking).where(Booking.reference == "SOT-ALOJ205"))
    menu = {m.name: m for m in db.scalars(select(MenuItem)).all()}
    t0 = now_utc()

    def at(minutes_ago: int):
        return t0 - timedelta(minutes=minutes_ago)

    def item(name: str, qty: int) -> dict:
        m = menu[name]
        return {"menu_item_id": m.id, "name": m.name, "quantity": qty, "unit_price_cents": m.price_cents}

    def req(ref, room, type_, team, desc, *, mins, status="pending", who=None, items=None, priority="normal",
            reason=None, eta=None, change=None, parent=None):
        r = rooms[room]
        hist = [{"at": at(mins).isoformat(), "event": "created", "actor": "agent:room"}]
        if who:
            hist.append({"at": at(mins - 3).isoformat(), "event": "claimed", "actor": f"staff:{staff[who].id}",
                         "name": staff[who].name})
        if change:
            hist.append({"at": at(max(mins - 7, 1)).isoformat(), "event": "amend_requested", "actor": "agent:room"})
        total = sum(i.get("unit_price_cents", 0) * i["quantity"] for i in items or [])
        rr = RoomRequest(reference=ref, room_id=r.id, floor_id=r.floor_id, booking_id=aloj.id if room == "205" and aloj else None,
                         type=type_, team=team, description=desc, items_json=items or [], total_cents=total,
                         payment_method="to_be_defined" if type_ == "food" else None, priority=priority,
                         priority_reason=reason, status=status, assigned_to=staff[who].id if who else None,
                         eta_minutes=eta, version=2 if change else 1, pending_change_json=change,
                         change_status="pending" if change else None, history_json=hist, created_at=at(mins),
                         updated_at=at(mins), parent_request_id=parent)
        db.add(rr)
        db.flush()
        return rr

    # Limpieza (Laura cubre pisos 1 y 2).
    req("RS-302", "205", "towels", "housekeeping", "2 toallas adicionales", mins=12, items=[{"name": "toalla", "quantity": 2}],
        reason="pedido de amenities")
    req("RS-298", "103", "towels", "housekeeping", "Toallas para la habitación", mins=20, status="in_progress", who="limpieza1",
        items=[{"name": "toalla", "quantity": 1}], change={"items": [{"name": "toalla", "quantity": 2}],
                                                           "reason": "El huésped confirmó 2 en total"})
    bata = req("RS-294", "201", "towels", "housekeeping", "1 bata para spa", mins=45, items=[{"name": "bata", "quantity": 1}])
    for i, why in enumerate(("Todavía no llegó la bata", "Vuelvo a consultar por la bata")):
        db.add(RoomRequestFollowUp(room_request_id=bata.id, reason=why, observed_status="pending",
                                   idempotency_key=f"seed-fu-{i}", created_at=at(30 - i * 10)))
    # Cocina y room service.
    req("RS-310", "205", "food", "kitchen", "1 bife + 1 sushi", mins=6,
        items=[item("Bife de chorizo con papas", 1), item("Combinado de sushi 15 piezas", 1)])
    req("RS-307", "303", "food", "kitchen", "2 platos de pescado", mins=18, status="in_progress", who="cocina", eta=15,
        items=[item("Trucha a la manteca", 2)])
    carne = req("RS-301", "102", "food", "kitchen", "1 lomo al malbec", mins=40, status="ready", who="cocina",
                items=[item("Lomo al malbec", 1)])
    carne.history_json = carne.history_json + [{"at": at(25).isoformat(), "event": "ready", "actor": f"staff:{staff['cocina'].id}",
                                                "name": staff["cocina"].name}]
    req("RS-301-E", "102", "food_delivery", "room_service", "Entregar pedido RS-301", mins=25, items=carne.items_json,
        parent=carne.id)
    # Mantenimiento.
    req("MT-021", "205", "maintenance", "maintenance", "Fuga de agua con riesgo inmediato", mins=4, priority="urgent",
        reason="riesgo inmediato por fuga de agua")
    req("MT-018", "301", "maintenance", "maintenance", "Revisar aire acondicionado", mins=55, status="in_progress",
        who="mantenimiento", priority="medium", reason="afecta la estadía")
    req("MT-017", "102", "maintenance", "maintenance", "Revisar lámpara de lectura", mins=80)
    db.commit()
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Borra y recrea la base")
    args = parser.parse_args()
    if args.reset:
        reset_schema()
    else:
        Base.metadata.create_all(engine)
    seed()
    seed_tasks()
