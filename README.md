# Hotel Soteo AI · Hackathon ElevenLabs

Hotel **ficticio** en Mendoza con dos agentes de voz de ElevenLabs que operan un backend real.

> **El agente conversa y pide. FastAPI valida, decide, guarda y devuelve el estado oficial.**

```
Persona ─voz─► hotel_publico (ramas: ventas_reservas · objetos_perdidos) ─┐
Huésped ─voz─► room_service_interno ─────────────────────────────────────┤ webhooks + X-Agent-Secret
                                                                          ▼
                          FastAPI ─► SQLite · Resend (correo) · AeroDataBox (vuelos) · /checkout
                                                                          ▲
                                                    Panel del personal ───┘ (cookie de sesión)
```

## Arranque rápido (5 minutos)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed_demo --reset
uvicorn app.main:app --reload --port 8010   # 8000 queda libre para otros proyectos (Rynx)
```

- API y contrato interactivo: <http://localhost:8010/docs>
- Salud y modos: <http://localhost:8010/health> → `email_mode` (`console`/`resend`) y `flights_mode` (`mock`/`aerodatabox`)
- Tests: `python -m pytest -q` (39 en verde)

### URL pública para ElevenLabs
ElevenLabs necesita HTTPS público. Lo más rápido es un túnel:

```bash
cloudflared tunnel --url http://127.0.0.1:8010   # o: ngrok http 8010 (usar 127.0.0.1, no localhost)
```

Copiá la URL en `backend/.env` (`PUBLIC_BASE_URL=...`, ver `.env.example`), reiniciá y exportá las tools:

```bash
python scripts/export_elevenlabs_tools.py https://TU-URL
```

## Datos de demo (del seed)

| Qué | Dato |
|---|---|
| Usuarios del panel | `admin, recepcion, cocina, limpieza1, limpieza2, roomservice, mantenimiento, encargada, chofer` · contraseña `demo1234` |
| Huésped alojado | habitación **205** (registrada en el **piso 1**) · PIN **4321** (solo para quien presenta) |
| Llega hoy | SOT-LLEGA1 (Sofía Pereyra, hab. 101) |
| Pre-reserva sin pago | SOT-PEND01 |
| Objeto en custodia | celular Samsung negro, funda con iniciales LF (estadía de **Lucía Fernández**, doc **30111222**) |
| Reclamo abierto | LO-MARTIN (billetera; se resuelve al cargar el hallazgo en recepción) |
| Combis | 10 pasajeros en 3 vuelos (AR1402, AR1406, FO5104) para hoy + 5 días |
| Vuelos mock | AR1402, AR1406, FO5104, JA3072 (cruza medianoche), AR1403/AR1407 (salidas), AR1499 (fuera de horario) |

## Modos de las integraciones

| Integración | Sin clave | Con clave |
|---|---|---|
| Correo | `console`: se registra en `email_deliveries` y se loguea | `RESEND_API_KEY` + `RESEND_FROM_EMAIL` de un dominio verificado |
| Vuelos | `mock`: tabla en `integrations/flights.py` | `RAPIDAPI_KEY` (AeroDataBox, plan gratuito) |

> ⚠️ Sin dominio verificado, Resend solo deja enviar desde su remitente de prueba, y únicamente
> a la dirección dueña de la cuenta. Para la demo alcanza con usar ese correo como "huésped".
> Verificalo en el panel de Resend.

## Mapa del repo
Ver `AGENTS.md`. Specs por flujo en `specs/active/`, plan técnico en `docs/architecture.md`,
prompts y tools de ElevenLabs en `elevenlabs/`.

## Estado

| Parte | Estado |
|---|---|
| Backend: 17 tablas, 4 flujos, 25 tools, panel API, SSE | ✅ con tests |
| Prompts de nodos y `tools.json` | ✅ listos para cargar |
| Agentes en ElevenLabs | ⏳ siguiente paso |
| Panel React | ⏳ siguiente paso (la API ya está) |
| Alembic | ⏳ hoy se usa `create_all` desde el seed |
| URLs oficiales de los lugares | ⏳ marcadas `TODO_VERIFICAR` en `seed_demo.py` |
