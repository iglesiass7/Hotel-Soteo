# Tests y validación

```bash
cd backend && pytest -q        # 36 tests, ~10 s
```

Cada test arranca con la base de demo recién cargada (`seed_demo`). El correo corre en modo
consola (`CONSOLE_OUTBOX`) y los vuelos en modo mock; la hora de room service se fija en 14:00.

## Qué invariantes cubren (criterios de la sección 10 de la spec)

| Archivo | Invariantes |
|---|---|
| `test_booking.py` | secreto obligatorio · reserva feliz + pago idempotente · estado sin contexto → recepción · sin confirmación no hay hold · **doble reserva** (secuencial y con 2 hilos concurrentes) · cotización vencida · lead sin consentimiento sin contacto · servicio cerrado por fecha vs horario habitual · pastas externas |
| `test_room_service.py` | habitación inexistente / sin estadía / validación sin PIN · `get_room_stay` por contexto o número · **205 → limpieza del piso 1** · idempotencia · **«Tomar» atómico** + devolver a cola + historial · seguimiento idempotente + escalado al encargado · cambio en `pending` vs `in_progress` + `request_changed` + no finalizar con cambio pendiente · cancelar pendiente · comida cocina → entrega room service · franja almuerzo cobrado / cena incluida sin costo · check-in sin PIN · agotado no se ordena · fuga urgente solo a mantenimiento · cobertura de pisos · alertas apagadas · interés de mejora |
| `test_lost_items.py` | hallazgo previo: código de identidad → coincidencia → código de retiro de un solo uso · intentos de código · descripción vaga → revisión · conocer el documento no alcanza · pasaporte crítico · hallazgo posterior con aviso automático |
| `test_transfers.py` | vuelo compatible con precio · fuera de horario · vuelo inexistente · **cruce de medianoche** + día cerrado · reserva con traslado crea la solicitud una sola vez · precio cambiado · agrupación de 10 pasajeros en 2 combis + confirmación sin correos duplicados · recepción ve pero no edita · demora → revisión sin cambiar la hora |

## Pruebas de voz (ElevenLabs)
Los tests de conversación se crean en ElevenLabs (spec sección 8, paso 10): selección de rama,
reserva completa, correo mal dictado, toallas, segundo llamado, vuelo no encontrado.
