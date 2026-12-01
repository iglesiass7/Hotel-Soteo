# Hotel Soteo AI — guía para agentes de código

Demo de hackathon (ElevenLabs). Hotel **ficticio** en Mendoza con dos agentes de voz
que llaman herramientas webhook de un backend FastAPI.

## Regla madre (no negociable)

> **El agente conversa y pide. FastAPI valida, decide, guarda y devuelve el estado oficial.**

Ninguna frase del agente crea una reserva, un pago, un hallazgo o una tarea por sí sola.
Si escribís un endpoint, la regla de negocio vive en `services/`, nunca en el prompt.

## Mapa del repo

| Ruta | Qué hay |
|---|---|
| `docs/architecture.md` | Plan técnico: capas, tablas, estados, decisiones |
| `docs/business-context.md` | Datos del hotel ficticio y lugares reales de Mendoza |
| `docs/testing.md` | Cómo correr y qué invariantes cubren los tests |
| `docs/elevenlabs-tools.md` | Contrato de tools (lo que consume Sol desde ElevenLabs) |
| `specs/active/` | Specs por flujo (qué, sin tecnología) |
| `elevenlabs/` | Prompts de nodos y JSON de tools para cargar en ElevenLabs |
| `backend/app/api/` | Routers: solo validan entrada y llaman servicios |
| `backend/app/services/` | Lógica de negocio |
| `backend/app/integrations/` | Resend (correo) y AeroDataBox (vuelos), sustituibles en tests |
| `frontend/` | Panel del personal (React 19 + Vite, MVC): `models/` tipos, `controllers/` API y estado, `views/` componentes y pantallas. Rutas Sxx del Figma en `views/pages/routes.tsx` |
| `.claude/skills/` | Criterio del equipo para tareas repetidas |

## Convenciones

- Respuesta de toda tool de agente: `{status, data, message_for_agent, error_code}`.
  `status` es `ok` o `error`; nunca devolver éxito con un HTTP de error.
- Importes en **centavos enteros**; fechas de estadía `DATE` local; eventos en UTC.
- Zona horaria del hotel: `America/Argentina/Mendoza`.
- Toda operación que escribe por pedido del agente acepta `idempotency_key`.
- Secretos (documento, PIN, códigos, token de checkout) se guardan como hash/HMAC.
- Nunca deducir el piso del número de habitación: siempre `rooms.floor_id`.
- SQLite usa `BEGIN IMMEDIATE`: código async (como el SSE) nunca consulta la base en el bucle de eventos; usa `asyncio.to_thread` y cierra la sesión antes de `yield`.
- Panel: la UI no concede permisos. Cada pantalla muestra lo que el backend devuelve; si falta un dato, se agrega al endpoint, no se inventa en el front.
- Errores tipados: usar los `error_code` de `docs/elevenlabs-tools.md`.

## Comandos

```bash
cd backend
pip install -r requirements.txt
python -m app.seed_demo --reset     # crea data/hotel_soteo_demo.sqlite3
uvicorn app.main:app --reload --port 8010   # http://localhost:8010/docs (8000 lo usa Rynx en Docker)
pytest -q                           # debe quedar en verde antes de cerrar una tarea
```

## Antes de dar una tarea por terminada

1. `pytest -q` en verde.
2. Si agregaste o cambiaste una tool: actualizar `docs/elevenlabs-tools.md` y `elevenlabs/tools.json`
   (ver skill `nueva-tool-webhook`).
3. Si cambió una regla de negocio: actualizar la spec en `specs/active/`.
