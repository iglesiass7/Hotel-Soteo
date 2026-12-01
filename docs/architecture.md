# Arquitectura (plan técnico)

Fuente: Especificación v1.15, secciones 2, 5, 6 y 8. Este documento es el **cómo**; el **qué**
está en `specs/active/`.

## Vista general

```
Persona ──voz web──► Agente público (1 agent_id, workflow con 2 ramas)
                       ├─ rama ventas_reservas
                       └─ rama objetos_perdidos
Huésped ──voz web──► Agente room_service_interno (otro agent_id)
                       │
                       ▼  webhooks HTTPS + header X-Agent-Secret
                  FastAPI  ──►  services/ (reglas)  ──►  SQLite (fuente de verdad)
                       ├──► Resend (correo real; modo consola si no hay clave)
                       ├──► AeroDataBox vía RapidAPI (modo mock si no hay clave)
                       └──► /checkout/{token} (página de pago simulado)
Panel (React) ──cookie de sesión──► /v1/staff, /v1/reception, /v1/admin
```

## Capas del backend

| Carpeta | Responsabilidad |
|---|---|
| `app/api/` | Routers. Validan entrada (Pydantic) y llaman servicios |
| `app/services/` | Reglas de negocio y transacciones |
| `app/integrations/` | Adaptadores de correo y vuelos (reemplazables en tests) |
| `app/core/` | Config, DB, seguridad (hash, HMAC, tokens firmados) |
| `app/models.py` | 17 tablas SQLAlchemy |

## Las 17 tablas
`floors, room_types, rooms, quotes, bookings, email_deliveries, hotel_content, leads,
found_items, lost_item_cases, menu_items, room_requests, room_request_follow_ups,
staff_users, notifications, transfer_requests, transfer_runs`.

## Estados oficiales

```
Reserva:      pending_demo_payment ─► confirmed_demo_paid
                    ├─► expired
                    └─► cancelled
Estadía:      expected ─► checked_in ─► checked_out
Ticket:       pending ─► in_progress ─► completed   (│ cancelled │ needs_review)
Comida:       pending ─► in_progress ─► ready  ─► crea food_delivery (pending…completed)
Hallazgo:     unclaimed ─► matched ─► delivered
Reclamo:      searching ─► awaiting_pickup ─► delivered   (│ manual_review)
Traslado:     requested ─► assigned ─► confirmed ─► completed   (│ cancelled)
Salida combi: draft ─► confirmed ─► en_route ─► completed   (│ cancelled)
Lead:         new ─► pending_followup ─► contacted ─► won / lost
```

## Decisiones clave (y por qué)

| Decisión | Motivo |
|---|---|
| Contextos firmados (`booking_context_id`, `room_context_id`) con vencimiento | El agente no puede "afirmar" identidad; el backend la emite y la verifica |
| `idempotency_key` único por operación | ElevenLabs puede reintentar una tool |
| `UPDATE ... WHERE status='pending' AND assigned_to IS NULL` | "Tomar" atómico sin locks |
| Correo y vuelos con modo fallback (consola / mock) | La demo no se cae si falta una clave; el panel muestra el modo |
| SQLite con `BEGIN IMMEDIATE` en el hold | Serializa escrituras para evitar doble reserva |

## Guía de prompt común (de la spec, sección 8)

> «Hablás en español claro como asistente de Hotel Soteo. Solo informás datos devueltos por
> herramientas o conocimiento aprobado. Antes de crear una operación que afecte al huésped,
> resumís datos y pedís confirmación. Si falta información o falla una herramienta, lo decís y
> ofrecés alternativa. Nunca anunciás pago, reserva, disponibilidad, entrega o traslado
> confirmado sin el estado oficial correspondiente».

## Pendiente / deuda conocida
- Alembic: el esquema hoy se crea con `create_all` desde `seed_demo.py`.
- Panel React: ver `frontend/`.
