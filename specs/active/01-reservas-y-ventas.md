# Spec 01 · Reservas, ventas y conserjería

Fuente: Especificación v1.15, secciones 3.1, 3.2, 4.1 y 4.2.

## Intención
Una persona que habla con el asistente público puede informarse sobre el hotel y Mendoza,
recibir una cotización real y dejar una pre-reserva que confirma con un pago **simulado**.

## Escenarios
- **Reserva feliz.** Dado que hay cupo, cuando la persona da fechas, huéspedes, nombre,
  documento y correo y confirma, entonces recibe referencia, vencimiento y un correo real con
  un enlace a una página de pago de demostración. Al pulsar «Pagar» la reserva queda
  `confirmed_demo_paid` y el panel lo muestra.
- **Último cuarto.** Dadas dos conversaciones que piden la última habitación para noches
  solapadas, entonces solo una obtiene la pre-reserva.
- **Cotización vencida o precio cambiado.** El asistente ofrece recotizar; nunca confirma el
  precio viejo.
- **Correo fallido.** Se registra `failed`; el asistente no dice «te lo envié».
- **Doble clic en Pagar.** Mismo resultado, un solo pago.
- **No compra.** Con permiso se guarda un lead con motivo y presupuesto; sin permiso, solo un
  resumen anónimo.

## Requisitos
- Noches en intervalo `[entrada, salida)`.
- Todas las categorías tienen wifi y baño privado. Estándar = simple; Confort = más comodidades
  (TV, mejor colchón); Suite Jacuzzi = la mejor, con jacuzzi. Describir lo que cada una suma, no lo
  que le falta. Nunca inventar comodidades ni promociones.
- **La tarifa es solo alojamiento.** Desayuno, almuerzo, cena y spa son extras con cargo por
  persona y por noche; el total final con extras lo calcula el backend (`price_booking`) antes de
  pedir confirmación. *(Decisión del equipo que reemplaza la spec v1.15, donde desayuno y spa
  estaban incluidos.)*
- Horarios y cierres por fecha se consultan siempre; no se ofrece un servicio cerrado ese día.
- «Reserva confirmada» solo tras consultar el estado con el contexto de esa conversación.
- Lugares externos (parque, cerro, museo, La Marchigiana Centro) se presentan como externos,
  sin convenio.

## Fuera de alcance
Cobro real, llamadas salientes, WhatsApp, LSA.

## Criterios de aceptación
Ver sección 10 de la especificación: «Reserva feliz», «Doble reserva», «Precio cambiado»,
«Correo fallido», «Pago duplicado», «Consulta mixta», «Categorías y venta», «Lead».
