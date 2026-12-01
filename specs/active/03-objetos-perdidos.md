# Spec 03 · Objetos perdidos

Fuente: Especificación v1.15, secciones 3.3, 3.6 y 4.3.

## Intención
Quien perdió algo puede reclamarlo por voz; solo recupera el objeto quien demuestra identidad
y describe el objeto de forma coincidente y única.

## Escenarios
- **Hallazgo previo.** El personal carga un celular. El reclamante da nombre, documento y su
  propia descripción; recibe un código de identidad en el correo de la reserva, lo dice, y si
  la coincidencia es fuerte y única recibe un código de retiro (voz + correo).
- **Hallazgo posterior.** El reclamo queda `searching` sin vencimiento; al cargarse el objeto,
  si identidad y correo ya estaban verificados, se envía el aviso con código.
- **Ambiguo.** Dos celulares parecidos o «celular negro» → revisión manual, sin código.
- **Retiro.** Recepción ingresa código + documento; el código sirve una sola vez.
- **Urgente.** Pasaporte con viaje mañana → prioridad crítica.

## Requisitos
- Nunca leer la ficha del hallazgo antes de la descripción del reclamante.
- Código de identidad: 10 minutos, 5 intentos, enviado al correo **de la reserva** sin leerlo.
- Coincidencia automática: un único candidato, identidad verificada, tipo y lugar compatibles,
  dos características concordantes y un rasgo distintivo no genérico.
- Prioridad: crítica (documento, medicación, salida inminente), alta (<48 h), normal.

## Criterios de aceptación
Sección 10: «Objeto urgente», «Hallazgo previo», «Hallazgo posterior», «Entrega en
recepción», «Coincidencia ambigua», «Privacidad», «Búsqueda sin reserva».
