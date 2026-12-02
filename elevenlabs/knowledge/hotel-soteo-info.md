# Hotel Soteo · Información del hotel

## El hotel
- Hotel ficticio de demostración.
- Ubicación: zona de los Portones del Parque General San Martín, Ciudad de Mendoza.
- Precios de alojamiento: no figuran acá. Son dinámicos y se obtienen siempre con `search_availability`.

## Categorías de habitación
Todas las categorías tienen wifi y baño privado.

### Estándar
- Habitación simple, con las comodidades básicas.
- Comodidades: wifi, baño privado.
- Capacidad máxima: 2 personas.
- Camas: una cama matrimonial o dos camas individuales. Se elige al reservar.

### Confort
- Comodidades: wifi, baño privado, TV, colchón de mayor confort.
- Capacidad máxima: 3 personas.
- Camas: una cama matrimonial o dos camas individuales. Se elige al reservar. Para una tercera persona se suma una cama individual.
- Suma frente a Estándar: TV y colchón de mayor confort.

### Suite Jacuzzi
- La mejor categoría.
- Comodidades: wifi, baño privado, TV, colchón de mayor confort, jacuzzi privado.
- Capacidad máxima: 4 personas.
- Camas: una cama king size. Para 3 o 4 personas se suma un sofá cama doble.
- Suma frente a Confort: jacuzzi privado.

## Extras con cargo
- No están incluidos en la tarifa: se agregan a la reserva con cargo.
- El total final con extras se calcula con `price_booking`.

### Desayuno
- Precio: ARS 15.000 por persona por noche.
- Horario: 07:00–10:30.

### Almuerzo en el restaurante
- Precio: ARS 25.000 por persona por noche.
- Incluye: menú del día.
- Se sirve en el restaurante del hotel (horario del restaurante: 12:00–23:00).

### Cena en el restaurante
- Precio: ARS 30.000 por persona por noche.
- Incluye: menú del día.
- Se sirve en el restaurante del hotel (horario del restaurante: 12:00–23:00).

### Acceso al spa y sauna
- Precio: ARS 20.000 por persona por noche.
- Incluye: acceso al spa y a la sauna. No hay tratamientos reservables en la demo.
- Horario: spa 10:00–21:00; sauna 10:00–20:00.

## Servicios y horarios habituales
- Los cierres o cambios puntuales de un día se consultan con `get_service_availability`.
- Desayuno: 07:00–10:30. Con cargo.
- Restaurante del hotel: 12:00–23:00. Carnes, pescados y sushi. Sin pastas. Almuerzo y cena con cargo.
- Comida a la habitación (room service): 12:00–22:30.
  - Los pedidos de 12:00 a 16:59 cuentan como almuerzo.
  - Los pedidos de 17:00 a 22:30 cuentan como cena.
  - Si la reserva tiene esa comida contratada, el pedido no tiene costo. Si no, se cobra; el método de pago queda a definir en esta demo.
  - Si una comida está incluida o no lo confirma `get_room_stay`.
  - El desayuno no se pide a la habitación.
  - No hay merienda.
- Toallas, batas, amenities, limpieza y averías: se piden a la habitación a cualquier hora.
- Spa: 10:00–21:00. Acceso con cargo.
- Sauna (dentro del spa): 10:00–20:00. Incluida en el acceso al spa.
- Traslado al aeropuerto (combi compartida, aeropuerto MDZ):
  - Aeropuerto → hotel: 00:00–01:30 y 06:00–23:59.
  - Hotel → aeropuerto: 04:00–21:00.
  - Combis de hasta 8 pasajeros.
  - Precio de referencia: ARS 15.000 por persona por trayecto. El precio y la disponibilidad finales para un vuelo los confirma `check_transfer_offer`.

## Políticas
- Check-in: desde las 14:00.
- Check-out: hasta las 10:00.
- Pre-reserva: se guarda 30 minutos hasta completar el pago de demostración.
- Pago: es un pago simulado de demostración; no se cobra dinero.
- Batas y toallas: sin cargo, sujetas a disponibilidad del personal.

## Lugares cercanos
- Son lugares externos al hotel, sin convenio ni reservas hechas por Hotel Soteo.
- No informar horarios, precios ni distancias que no figuren acá.

### Actividades y paseos
- Parque General San Martín. Tipo: parque. Temas: naturaleza, caminata. Ubicación: Av. del Libertador, Ciudad de Mendoza (Portones del Parque).
- Cerro de la Gloria. Tipo: mirador. Temas: historia, monumento. Ubicación: dentro del Parque General San Martín.
- Museo de Ciencias Naturales Juan Cornelio Moyano. Tipo: museo. Temas: ciencia, naturaleza. Ubicación: Parque General San Martín, Ciudad de Mendoza.

### Dónde comer
- La Marchigiana Centro. Tipo: restaurante de cocina italiana, con pastas. Ubicación: Patricias Mendocinas 1550, Ciudad de Mendoza.
- Para pastas, recomendar este lugar: el restaurante del hotel no tiene pastas.
