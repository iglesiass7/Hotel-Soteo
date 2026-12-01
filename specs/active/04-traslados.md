# Spec 04 · Traslado aeroportuario (combis compartidas)

Fuente: Especificación v1.15, secciones 3.5 y 4.5.

## Intención
El asistente ofrece un traslado aeropuerto↔hotel solo cuando hay servicio, el vuelo real cae
en horario y hay cupo; administración agrupa pasajeros en combis y la hora llega por correo.

## Escenarios
- **Día cerrado.** El asistente no ofrece traslado («Disculpá, ese día el hotel no tiene
  traslado disponible»).
- **Vuelo fuera de horario.** `outside_service_hours`; no se cotiza.
- **Vuelo compatible.** Se dice el precio que devuelve el backend y se suma a la pre-reserva;
  queda como solicitud pendiente de combi.
- **Cruce de medianoche.** La recogida cae al día siguiente; se usa el horario de ese día.
- **Agrupación.** Diez huéspedes en dos o tres vuelos se reparten en el menor número de
  salidas que permite el algoritmo (8 plazas, 45 min de espera, 120 min de margen).
- **Confirmación.** Administración confirma vehículo, chofer y hora; cada reserva recibe un
  correo. Doble clic no manda dos correos.
- **Cambio de vuelo.** Una salida confirmada mantiene su hora y queda en revisión.
- **API caída.** No se inventa horario ni precio; se ofrece revisión por recepción.

## Requisitos
- Aeropuerto: Mendoza El Plumerillo (MDZ).
- Recepción ve toda la programación sin editar; solo administración edita.
- Cuota de vuelos: caché por número+fecha y límite mensual configurable.

## Criterios de aceptación
Sección 10: «Traslado opcional», «Día sin combi», «Vuelo fuera de horario», «Vuelo compatible
y precio», «Vuelo no verificable», «Horario fijo y email», «Agrupación de combi», «Demora o
adelanto», «Cambio de día», «Traslado sin combi».
