# Contexto de negocio (datos de demo)

Fuente: Especificación v1.15, secciones 1, 3.2 y 6.2. Todo lo del hotel es **ficticio**;
los lugares externos son **reales**.

## Hotel
- Hotel Soteo, zona de los Portones del Parque General San Martín, Ciudad de Mendoza.
- Zona horaria: `America/Argentina/Mendoza`. Aeropuerto: Mendoza El Plumerillo (MDZ).
- Pisos 1, 2, 3. Habitaciones 101, 102, **205 (registrada en el piso 1)**, 301.

## Categorías (tarifa base por noche)
| Categoría | Incluye | ARS |
|---|---|---|
| Estándar | wifi, baño privado · opción simple, comodidades básicas | 80.000 |
| Confort | + TV, colchón de mayor confort | 120.000 |
| Suite Jacuzzi | + jacuzzi privado (la mejor) | 180.000 |

**Camas** (decisión del equipo, datos de demo):
- Estándar y Confort: se elige al reservar, **matrimonial** o **dos individuales**. En Confort, para una tercera persona se suma una cama individual.
- Suite Jacuzzi: cama **king size**; para 3 o 4 personas se suma un sofá cama doble.

Todas tienen wifi y baño privado. **La tarifa es solo alojamiento.**

## Extras con cargo (decisión del equipo: cambia la spec v1.15)
Precios ficticios de demo, **por persona y por noche**, editables en `hotel_content` (slug `extras`):

| Extra | ARS |
|---|---|
| Desayuno | 15.000 |
| Almuerzo | 25.000 |
| Cena | 30.000 |
| Acceso al spa y sauna | 20.000 |

## Servicios (horario habitual; administración puede cerrar por fecha)
| Servicio | Horario |
|---|---|
| Desayuno | 07:00–10:30 |
| Restaurante | 12:00–23:00 (pedidos a la habitación hasta 22:30) |
| Spa | 10:00–21:00 (con cargo) |
| Sauna (dentro del spa) | hasta 20:00 |
| Batas y toallas | sin cargo, según disponibilidad del personal |

Menú: carnes, pescado y sushi. **Sin pastas.**

## Traslado (valores de prueba)
Combi de 8 plazas · cupo diario 16 pasajeros por dirección · espera máxima 45 min ·
salida de terminal 30 min tras aterrizar · recorrido 30 min · margen aeroportuario 120 min.

## Lugares externos reales
- Parque General San Martín y Cerro de la Gloria (Gobierno de Mendoza).
- Museo Juan Cornelio Moyano.
- La Marchigiana Centro — cocina italiana, Patricias Mendocinas 1550, Ciudad de Mendoza.
  Sin convenio ni reservas hechas por el hotel.

> ⚠️ Antes de la demo: cargar las URLs oficiales de cada lugar en `seed_demo.py`
> (hoy hay URLs marcadas `TODO_VERIFICAR`).
