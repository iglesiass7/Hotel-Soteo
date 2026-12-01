---
name: nueva-tool-webhook
description: Crea o modifica una herramienta webhook que un agente de ElevenLabs llama en el backend de Hotel Soteo. Usar cuando se pida una tool, un endpoint /v1/agent/..., una acción del agente o un cambio de parámetros de una herramienta.
---

# Crear o cambiar una tool webhook

Una tool son **cuatro piezas que cambian juntas**. Si falta una, la tool está rota.

1. **Schema Pydantic** de entrada en `backend/app/schemas.py` (campos con `description`,
   porque ElevenLabs los muestra al LLM).
2. **Servicio** en `backend/app/services/` con la regla de negocio. El router no decide nada.
3. **Router** en `backend/app/api/agent.py`, protegido con `require_agent_secret`.
4. **Contrato** en `docs/elevenlabs-tools.md` y el JSON en `elevenlabs/tools.json`.

## Antes de escribir, preguntar

- ¿Qué agente o rama la usa? (público-ventas, público-objetos, room service). Solo esa la recibe.
- ¿Escribe datos? Entonces exige `idempotency_key` y, si afecta al huésped, `confirmed: true`.
- ¿Expone datos personales? Entonces exige contexto validado (`booking_context_id`,
  `room_context_id` o identidad verificada).

## No se negocia

- Respuesta `{status, data, message_for_agent, error_code}` vía `ok()` / `fail()`.
- `message_for_agent` en español rioplatense, corto, sin inventar nada que no esté en `data`.
- Nunca leer en voz alta IDs firmados, hashes ni direcciones de correo de la reserva.

## Nunca cerrar sin

- Un test feliz y un test del error principal en `backend/tests/`.
- `pytest -q` en verde.
