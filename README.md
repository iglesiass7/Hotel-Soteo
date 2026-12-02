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
- Tests: `python -m pytest -q` (51 en verde)

### Panel web del personal (React)
Requiere **Node.js 20 o más nuevo**. En otra terminal:

```bash
cd frontend
npm install          # una sola vez
npm run build        # genera frontend/dist; el backend lo sirve en http://localhost:8010/panel
```

Para trabajar en el diseño con recarga automática: `npm run dev` y abrir <http://localhost:5173/panel>
(Vite reenvía `/v1` al backend del puerto 8010, así que el backend tiene que estar encendido).

### URL pública para ElevenLabs
ElevenLabs necesita HTTPS público. Lo más rápido es un túnel:

```bash
ngrok http 127.0.0.1:8010   # dominio fijo gratis: no cambia al reiniciar (usar 127.0.0.1, no localhost)
```

Copiá la URL en `backend/.env` (`PUBLIC_BASE_URL=...`, ver `.env.example`), reiniciá y exportá las tools:

```bash
python scripts/export_elevenlabs_tools.py https://TU-URL
```

## Datos de demo (del seed)

| Qué | Dato |
|---|---|
| Usuarios del panel | `admin, recepcion, cocina, limpieza1, limpieza2, roomservice, mantenimiento, encargada, chofer` · contraseña `demo1234` |
| Huésped alojado | habitación **205** (registrada en el **piso 1**) · sin PIN · reserva SOT-ALOJ205 con desayuno y cena contratados |
| Llega hoy | SOT-LLEGA1 (Sofía Pereyra, hab. 101) |
| Pre-reserva sin pago | SOT-PEND01 |
| Objeto en custodia | celular Samsung negro, funda con iniciales LF (estadía de **Lucía Fernández**, doc **30111222**) |
| Reclamo abierto | LO-MARTIN (billetera; se resuelve al cargar el hallazgo en recepción) |
| Combis | 10 pasajeros en 3 vuelos (AR1402, AR1406, FO5104) para hoy + 5 días |
| Revisión manual | LO-EVA (anteojos negros, dos candidatos parecidos en custodia) |
| Tareas del personal | limpieza (RS-302, RS-298 con cambio pendiente, RS-294 con 2 llamados) · cocina (RS-310, RS-307, RS-301 lista) · room service (RS-301-E) · mantenimiento (MT-021 urgente, MT-018, MT-017) · solo con `seed_demo` por línea de comandos |
| Oportunidades | 3 (una con interés en Suite Jacuzzi desde la habitación 205) |
| Vuelos mock | AR1402, AR1406, FO5104, JA3072 (cruza medianoche), AR1403/AR1407 (salidas), AR1499 (fuera de horario) |

## Modos de las integraciones

| Integración | Sin clave | Con clave |
|---|---|---|
| Correo | `console`: se registra en `email_deliveries` y se loguea | `RESEND_API_KEY` + `RESEND_FROM_EMAIL` de un dominio verificado |
| Estado de entrega (opcional) | la pantalla Correos muestra «Aceptado por el proveedor» | webhook de Resend → `https://TU-TUNEL/v1/integrations/resend/webhook` + `RESEND_WEBHOOK_SECRET` (whsec_…): pasa a «Entregado» o «Rebotó» |
| Vuelos | `mock`: tabla en `integrations/flights.py` | `RAPIDAPI_KEY` (AeroDataBox, plan gratuito) |

> ⚠️ Sin dominio verificado, Resend solo deja enviar desde su remitente de prueba, y únicamente
> a la dirección dueña de la cuenta. Para la demo alcanza con usar ese correo como "huésped".
> Verificalo en el panel de Resend.

## Mapa del repo
Ver `AGENTS.md`. Specs por flujo en `specs/active/`, plan técnico en `docs/architecture.md`,
prompts y tools de ElevenLabs en `elevenlabs/`; la información estática del hotel (categorías, extras,
horarios, políticas, lugares cercanos) está en `elevenlabs/knowledge/hotel-soteo-info.md`, cargada como
base de conocimiento de los dos agentes.

## Estado

| Parte | Estado |
|---|---|
| Backend: 17 tablas, 4 flujos, 25 tools + base de conocimiento, panel API, SSE | ✅ con tests |
| Prompts de nodos y `tools.json` | ✅ listos para cargar |
| Agentes en ElevenLabs | ✅ cargados (workflow público + room service) |
| Panel React: 37 pantallas del Figma en escritorio, tablet y móvil | ✅ revisado en navegador |
| Alembic | ⏳ hoy se usa `create_all` desde el seed |
| URLs oficiales de los lugares | ⏳ marcadas `TODO_VERIFICAR` en `seed_demo.py` |
