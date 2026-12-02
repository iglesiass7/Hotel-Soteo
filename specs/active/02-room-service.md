# Spec 02 · Room service (agente interno)

Fuente: Especificación v1.15, secciones 3.4, 4.4 (y subsecciones).

## Intención
Un huésped alojado pide comida, toallas, limpieza o reporta una avería por voz; el pedido
llega solo al equipo y piso correctos, y el personal lo toma y finaliza desde el panel.

## Escenarios
- **Consulta general.** Horarios de spa, sauna, desayuno, restaurante y diferencias de
  categorías se responden con la base de conocimiento, sin pedir la habitación.
- **Pastas.** No están en el menú; se recomienda La Marchigiana Centro como externo.
- **Toallas en la 205.** Con el número de habitación (sin PIN), el ticket va a limpieza que cubre el **piso 1**
  (la 205 está registrada en el piso 1).
- **Fuga de agua.** Prioridad `urgent` con motivo; destaca solo en mantenimiento.
- **Dos empleados pulsan «Tomar».** Uno queda asignado; el otro recibe «ya tomada».
- **Vuelve a llamar por demora.** Se registra un seguimiento del mismo ticket; no se duplica.
- **«Ahora quiero dos toallas».** Se aclara «¿en total o dos más?». Si está pendiente se aplica;
  si está en proceso queda esperando que la empleada acepte.
- **Comida.** Cocina prepara (`ready`) y se crea la entrega para room service del piso.
- **Almuerzo o cena.** Lo pedido de 12:00 a 16:59 cuenta como almuerzo y de 17:00 a 22:30 como
  cena. Si la reserva tiene esa comida incluida, el pedido queda sin cargo (`included_in_plan`)
  y el panel lo muestra así; si no, se registra el total con cobro por definir.

## Requisitos
- Decisión del equipo (cambia la spec v1.15): **no hay PIN**. Se valida solo el número de
  habitación con estadía activa; el contexto vence a los 30 minutos.
- Habitación inexistente → pedir corrección. Sin estadía activa → no autoriza.
  Sin piso válido → `room_configuration_error`, sin aviso a ningún piso.
- El agente envía número de habitación, nunca piso ni destinatarios.
- No inventar stock, alérgenos, tiempos ni «ya va alguien».
- Mejora de categoría: solo lead con consentimiento para recepción.

## Criterios de aceptación
Sección 10: «Room service», «Información general», «Pastas», «Habitación y piso», «Error de
habitación», «Segundo llamado», «Cancelar pendiente», «Cambiar cantidad en proceso»,
«Asignación concurrente», «Devolución a cola», «Rutas por equipo», «Cobertura múltiple».
