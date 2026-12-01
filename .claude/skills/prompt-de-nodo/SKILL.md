---
name: prompt-de-nodo
description: Escribe o corrige el prompt de un agente o de un nodo del workflow de ElevenLabs de Hotel Soteo. Usar cuando se pida un prompt, instrucciones de una rama, un nodo de ventas/objetos perdidos/room service o cuando el agente de voz dice algo que no debería.
---

# Escribir el prompt de un nodo

## Estructura obligatoria (en este orden)

1. **Rol y tono**: asistente de Hotel Soteo, español rioplatense claro, frases cortas (es voz).
2. **Objetivo del nodo**: una sola responsabilidad.
3. **Pasos**: numerados, cada uno dice qué tool llamar y cuándo.
4. **Reglas duras**: lo que nunca afirma sin estado oficial (pago, reserva, entrega, traslado).
5. **Errores**: qué hace si `status != ok` (explicar, ofrecer reintento o recepción).

## Antes de escribir, preguntar

- ¿Qué tools tiene este nodo? Nombrarlas exactamente como en `elevenlabs/tools.json`.
- ¿Qué dato sensible podría filtrar? (rasgos de un hallazgo, correo de la reserva, PIN).

## No se negocia

- Usar la "Guía de prompt común" de `docs/architecture.md` como base.
- Confirmar en voz alta antes de cualquier tool que escriba (resumen + "¿confirmás?").
- Leer correos y fechas de vuelta para corregir errores de dictado.
- Decir montos y fechas como los devuelve FastAPI en `message_for_agent`.

## Nunca cerrar sin

- Un test de conversación en ElevenLabs para el camino feliz y uno para el error principal.
