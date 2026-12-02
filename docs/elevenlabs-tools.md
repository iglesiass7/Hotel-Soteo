# Contrato de tools (ElevenLabs ↔ FastAPI)

> El JSON completo para cargar en ElevenLabs se **genera** desde el código:
> `cd backend && python scripts/export_elevenlabs_tools.py https://TU-URL` → `elevenlabs/tools.json`.
> Si cambiás un endpoint, volvé a exportar (skill `nueva-tool-webhook`).

## Reglas comunes
- Header `X-Agent-Secret` en **todas** (configurarlo como secreto en ElevenLabs). Sin él → HTTP 401.
- Respuesta: `{status, data, message_for_agent, error_code}`. Los errores de negocio vuelven con
  HTTP 200 y `status: "error"` para que el LLM los lea y los explique.
- `conversation_id` se completa con la variable de sistema `system__conversation_id`.

## Por agente y rama

| Tool | Endpoint | Agente / rama |
|---|---|---|
| get_service_availability | GET /v1/agent/services/availability | ventas · room service |
| search_availability | POST /v1/agent/availability | ventas |
| create_booking_hold | POST /v1/agent/booking-holds | ventas |
| send_payment_email | POST /v1/agent/booking-holds/payment-email ¹ | ventas |
| get_booking_status | GET /v1/agent/bookings/{ref}/status | ventas |
| create_sales_lead | POST /v1/agent/leads | ventas · room service |
| check_transfer_offer | POST /v1/agent/transfers/check-offer | ventas |
| create_transfer_request | POST /v1/agent/transfers | ventas |
| get_flight_status | GET /v1/agent/flights | ventas |
| find_guest_stay | POST /v1/agent/guest-stays/search | objetos |
| create_lost_item_case | POST /v1/agent/lost-items | objetos |
| request_claimant_code | POST /v1/agent/lost-items/{ref}/claimant-code | objetos |
| verify_claimant | POST /v1/agent/claimant-verifications | objetos |
| match_found_item | POST /v1/agent/lost-items/{ref}/match | objetos |
| get_lost_item_status | POST /v1/agent/lost-items/{ref}/status | objetos |
| validate_room_context | POST /v1/agent/rooms/validate-context | room service |
| get_room_stay | POST /v1/agent/rooms/stay | room service |
| get_menu | GET /v1/agent/menu | room service |
| create_room_request | POST /v1/agent/room-requests | room service |
| list_room_requests_for_room | POST /v1/agent/room-requests/search | room service |
| get_room_request_status | GET /v1/agent/room-requests/{ref} | room service |
| add_room_request_follow_up | POST /v1/agent/room-requests/{ref}/follow-ups | room service |
| amend_room_request | POST /v1/agent/room-requests/{ref}/amend | room service |
| cancel_room_request | POST /v1/agent/room-requests/{ref}/cancel | room service |

¹ Cambio respecto de la spec (`/booking-holds/{id}/payment-email`): el id viaja dentro del
`booking_context_id` firmado, así el agente no puede pedir el correo de otra reserva.

## Información estática del hotel (sin tool)
Categorías, extras con precio, horarios habituales, políticas y lugares cercanos ya **no** son
endpoints: viven en `elevenlabs/knowledge/hotel-soteo-info.md`, cargado como base de conocimiento
(«Hotel Soteo · Información del hotel», modo `prompt`) en los dos agentes. Los cierres de un día
siguen saliendo de `get_service_availability`, y los precios de alojamiento, de `search_availability`.

`validate_room_context` pide **solo** el número de habitación (sin PIN). `get_room_stay` recibe
`room_context_id` o `room_number` y devuelve fechas, reserva, categoría, camas, comidas contratadas
(`meals_included`: desayuno, almuerzo, cena), `spa_included`, extras y traslados, y además
`meal_windows`, `current_meal` y `current_meal_included`.

**Franjas de comida a la habitación** (constante `MEAL_WINDOWS` en `room_requests.py`): de 12:00 a
16:59 el pedido cuenta como almuerzo y de 17:00 a 22:30 como cena. `create_room_request` decide con
la hora del hotel si está incluido en la reserva: si lo está, guarda `payment_method =
included_in_plan`, total 0 y lo informa en `message_for_agent`; si no, total con cobro por definir.

## Errores previstos
`invalid_dates, invalid_guests, no_availability, quote_expired, price_changed, confirmation_required,
service_unavailable, outside_service_hours, no_transfer_capacity, email_delivery_failed,
flight_not_found, flight_provider_unavailable, menu_item_unavailable, unknown_room,
room_required, room_not_checked_in, room_configuration_error, request_changed,
change_already_pending, identity_required, invalid_code, claimant_code_expired,
claimant_code_attempts_exceeded, case_not_found, request_not_found`.
