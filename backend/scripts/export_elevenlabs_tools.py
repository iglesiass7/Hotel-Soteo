"""Genera elevenlabs/tools.json desde el OpenAPI de FastAPI: el contrato nunca se desincroniza.

Uso:  python scripts/export_elevenlabs_tools.py https://TU-URL-PUBLICA
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app  # noqa: E402

# Qué herramienta va en qué agente/rama (spec sección 8: permisos acotados por rama).
ASSIGNMENT = {
    "get_hotel_info": ["publico.ventas", "room_service"],
    "get_service_availability": ["publico.ventas", "room_service"],
    "get_nearby_places": ["publico.ventas", "room_service"],
    "search_availability": ["publico.ventas"],
    "price_booking": ["publico.ventas"],
    "create_booking_hold": ["publico.ventas"],
    "send_payment_email": ["publico.ventas"],
    "get_booking_status": ["publico.ventas"],
    "create_sales_lead": ["publico.ventas", "room_service"],
    "check_transfer_offer": ["publico.ventas"],
    "create_transfer_request": ["publico.ventas"],
    "get_flight_status": ["publico.ventas"],
    "find_guest_stay": ["publico.objetos"],
    "create_lost_item_case": ["publico.objetos"],
    "request_claimant_code": ["publico.objetos"],
    "verify_claimant": ["publico.objetos"],
    "match_found_item": ["publico.objetos"],
    "get_lost_item_status": ["publico.objetos"],
    "validate_room_context": ["room_service"],
    "get_menu": ["room_service"],
    "create_room_request": ["room_service"],
    "list_room_requests_for_room": ["room_service"],
    "get_room_request_status": ["room_service"],
    "add_room_request_follow_up": ["room_service"],
    "amend_room_request": ["room_service"],
    "cancel_room_request": ["room_service"],
}

DESCRIPTIONS = {
    "get_hotel_info": "Datos vigentes del hotel: categorías y comodidades, servicios y horarios, extras con cargo (desayuno, almuerzo, cena, spa) y políticas.",
    "get_service_availability": "Si un servicio (desayuno, restaurante, spa, sauna, room_service, traslado) está abierto en una fecha y su horario.",
    "get_nearby_places": "Lugares externos reales aprobados (parque, cerro, museo, restaurante). Sin convenio.",
    "search_availability": "Busca habitaciones libres y cotiza para fechas y huéspedes. Devuelve quote_id por opción.",
    "price_booking": "Calcula el desglose y el TOTAL FINAL (habitación + extras con cargo + traslados) antes de reservar. No guarda nada. Usala siempre antes de pedir la confirmación final.",
    "create_booking_hold": "Crea la pre-reserva tras confirmación explícita del total de price_booking. Devuelve referencia y booking_context_id (no leerlo).",
    "send_payment_email": "Envía el correo con el enlace de pago de DEMOSTRACIÓN. Solo decir 'te lo envié' si status=ok.",
    "get_booking_status": "Estado oficial de la reserva de esta conversación. Solo con booking_context_id.",
    "create_sales_lead": "Registra una oportunidad si no reserva (con o sin consentimiento) o un interés de mejora de categoría.",
    "check_transfer_offer": "Verifica con el vuelo real si hay traslado, la fecha real de recogida y el precio. Ofrecer solo si available=true.",
    "create_transfer_request": "Agrega un traslado a una reserva YA confirmada, tras confirmar el precio adicional.",
    "get_flight_status": "Estado de un vuelo con fuente y hora de consulta.",
    "find_guest_stay": "Busca la estadía por nombre y documento (no prueba identidad).",
    "create_lost_item_case": "Registra el reclamo con la descripción PROPIA del reclamante. Llamar antes de cualquier búsqueda.",
    "request_claimant_code": "Envía un código temporal al correo de la reserva (sin decir la dirección).",
    "verify_claimant": "Valida el código que dice el reclamante (10 min, 5 intentos).",
    "match_found_item": "Busca coincidencias con objetos encontrados. Solo tras verificar identidad.",
    "get_lost_item_status": "Estado del caso; exige identidad verificada.",
    "validate_room_context": "Valida habitación + PIN y devuelve room_context_id (no leerlo). Necesario para pedidos.",
    "get_menu": "Menú vigente con precios, alérgenos, stock y horario. No hay pastas.",
    "create_room_request": "Crea pedido de comida, toallas/batas, limpieza o avería, tras confirmar. El backend decide piso y equipo.",
    "list_room_requests_for_room": "Lista solicitudes recientes de la habitación validada para identificar cuál es.",
    "get_room_request_status": "Estado real de una solicitud de la habitación.",
    "add_room_request_follow_up": "Registra que el huésped volvió a llamar por la misma solicitud. No crea otro pedido.",
    "amend_room_request": "Cambia ítems/cantidades (pedido FINAL ya aclarado). Respeta applied / pending_staff_confirmation / rejected.",
    "cancel_room_request": "Pide cancelar una solicitud. Respeta applied / pending_staff_confirmation / rejected.",
}


COMMON_DESC = {
    "room_context_id": "room_context_id devuelto por validate_room_context (no leerlo en voz alta)",
    "booking_context_id": "booking_context_id devuelto por create_booking_hold (no leerlo en voz alta)",
    "confirmed": "true solo si el huésped confirmó explícitamente el resumen leído",
    "idempotency_key": "Clave única de esta acción: conversation_id + nombre de la acción + número (repetirla si reintentás la misma acción)",
    "expected_version": "Campo version devuelto al consultar la solicitud",
    "reason": "Motivo resumido en una frase",
    "case_reference": "Número de caso del reclamo (p. ej. LO-ABC123)",
    "code": "Código de 6 dígitos que dice el reclamante",
    "name": "Nombre y apellido", "document": "Número de documento", "reference": "Referencia si la recuerda",
    "room_number": "Número de habitación si lo recuerda", "pin": "PIN de la habitación",
    "leg": "Trayecto de traslado verificado con check_transfer_offer", "new_items": "Pedido final [{name, quantity}]",
    "flight_number": "Número de vuelo", "flight_date": "Fecha del vuelo YYYY-MM-DD", "passengers": "Cantidad de pasajeros",
    "airport": "Código IATA (MDZ)", "extras": "Extras con cargo: [{code, persons}] con code = desayuno | almuerzo | cena | spa",
    "persons": "Cuántas personas lo toman (si no se indica, todos los huéspedes)", "new_priority": "Solo si el huésped informa un riesgo nuevo: urgent | medium | normal",
    "new_priority_reason": "Por qué cambia la prioridad", "description": "Descripción libre adicional",
    "type": "Tipo: food | towels | housekeeping | amenities | maintenance", "direction": "airport_to_hotel u hotel_to_airport",
}
ITEM_SCHEMA = {"type": "object", "description": "Ítem del pedido", "properties": {
    "name": {"type": "string", "description": "Nombre del plato tal como figura en get_menu, o del artículo (toalla, bata, almohada)"},
    "quantity": {"type": "integer", "description": "Cantidad TOTAL"}}, "required": ["name", "quantity"]}


def resolve(schema: dict, components: dict, key: str | None = None) -> dict:
    out = _resolve(schema, components)
    if key and "description" not in out and key in COMMON_DESC:
        out["description"] = COMMON_DESC[key]
    if key in ("items", "new_items") and out.get("type") == "array":
        out["items"] = ITEM_SCHEMA
    if out.get("type") == "object" and "properties" in out:
        out["properties"] = {k: resolve_named(v, k) for k, v in out["properties"].items()}
    return out


ARRAY_ITEM_DESC = {"extras": "Extra con cargo", "transfers": "Trayecto de traslado"}


def resolve_named(s: dict, k: str) -> dict:
    if "description" not in s and k in COMMON_DESC:
        s = {**s, "description": COMMON_DESC[k]}
    if k in ("items", "new_items") and s.get("type") == "array":
        s = {**s, "items": ITEM_SCHEMA}
    if k in ARRAY_ITEM_DESC and s.get("type") == "array" and "description" not in s.get("items", {}):
        s = {**s, "items": {**s["items"], "description": ARRAY_ITEM_DESC[k]}}
    return s


def _resolve(schema: dict, components: dict) -> dict:
    if "$ref" in schema:
        return resolve(components[schema["$ref"].split("/")[-1]], components)
    if "anyOf" in schema:  # Optional[X] → X
        non_null = [s for s in schema["anyOf"] if s.get("type") != "null"]
        base = resolve(non_null[0], components) if non_null else {"type": "string"}
        return {**base, **({"description": schema["description"]} if "description" in schema else {})}
    out = {"type": schema.get("type", "string")}
    if "description" in schema:
        out["description"] = schema["description"]
    if out["type"] == "object" and "properties" in schema:
        out["properties"] = {k: resolve(v, components) for k, v in schema["properties"].items()}
        out["required"] = schema.get("required", [])
    if out["type"] == "array":
        out["items"] = resolve(schema.get("items", {"type": "object"}), components)
    return out


def main(base_url: str):
    spec = app.openapi()
    components = spec.get("components", {}).get("schemas", {})
    tools = []
    for path, methods in spec["paths"].items():
        if not path.startswith("/v1/agent/"):
            continue
        for method, op in methods.items():
            name = op.get("summary")
            if name not in ASSIGNMENT:
                continue
            api = {"url": base_url.rstrip("/") + path, "method": method.upper(),
                   "request_headers": {"X-Agent-Secret": "<<configurar como secreto en ElevenLabs>>"}}
            path_params = {p["name"]: {"type": "string", "description": p.get("description", p["name"])}
                           for p in op.get("parameters", []) if p["in"] == "path"}
            query_params = {p["name"]: {**resolve(p["schema"], components), "description": p.get("description") or p["name"]}
                            for p in op.get("parameters", []) if p["in"] == "query"}
            if path_params:
                api["path_params_schema"] = path_params
            if query_params:
                api["query_params_schema"] = {"properties": query_params,
                                              "required": [p["name"] for p in op.get("parameters", []) if p["in"] == "query" and p.get("required")]}
            body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if body:
                b = resolve(body, components)
                if "conversation_id" in b.get("properties", {}):
                    b["properties"]["conversation_id"] = {"type": "string", "dynamic_variable": "system__conversation_id",
                                                          "description": "ID de la conversación (variable de sistema)"}
                api["request_body_schema"] = b
            elif method.upper() == "POST":  # ElevenLabs exige body en los POST
                api["request_body_schema"] = {"type": "object", "properties": {
                    "conversation_id": {"type": "string", "dynamic_variable": "system__conversation_id",
                                        "description": "ID de la conversación (variable de sistema)"}}, "required": []}
            tools.append({"type": "webhook", "name": name, "description": DESCRIPTIONS[name], "assign_to": ASSIGNMENT[name],
                          "api_schema": api})
    out = Path(__file__).resolve().parents[2] / "elevenlabs" / "tools.json"
    out.write_text(json.dumps(sorted(tools, key=lambda t: t["name"]), ensure_ascii=False, indent=2))
    print(f"{len(tools)} tools → {out}")
    missing = set(ASSIGNMENT) - {t["name"] for t in tools}
    if missing:
        raise SystemExit(f"Faltan tools en el OpenAPI: {missing}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "https://CAMBIAR-POR-URL-PUBLICA")
