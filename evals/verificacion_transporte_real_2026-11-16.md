# Comprobación de transporte real · 16 de noviembre de 2026

Prueba desde la interfaz local, con las claves introducidas por la usuaria en
campos protegidos. No se han leído, copiado ni guardado las claves en este informe.
Se utilizó Qwen3 local, API.SH para transporte y SerpApi para alojamiento.

## Condiciones

- Origen: León, sin permitir cambios de ciudad de salida.
- Dos adultos, tres noches y fechas flexibles en el periodo del formulario.
- Presupuesto: 800 € de grupo, con margen autorizado de 100 €.
- Medios permitidos: tren y autobús. Objetivo: una opción con total confirmado.
- Sin preferencias ni filtros adicionales de alojamiento.

## Resultados observados

La aplicación terminó con 12 consultas de herramientas y 22 decisiones del modelo.
API.SH contabilizó 10 peticiones HTTP, incluidas las búsquedas de ciudades.
Se recibieron opciones de Renfe y Alsa, con estaciones, horarios y enlaces.

| Fechas | Destino | Transporte del grupo, ida y vuelta | Estancia publicada | Total provisional |
|---|---|---:|---:|---:|
| 12–15 enero 2027 | Madrid | Tren: 76,00 € | 45,00 € | 121,00 € |
| 23–26 noviembre 2026 | Madrid | Autobús: 71,08 € | 50,00 € | 121,08 € |
| 18–21 diciembre 2026 | Madrid | Tren: 109,00 € | 79,00 € | 188,00 € |

Los alojamientos no incluían confirmación explícita de impuestos en la respuesta
normalizada. Se mostraron como alternativas provisionales, sin contarlas como
viajes con total completo confirmado. No se ha comprobado el importe final de
reserva de los alojamientos ni se ha realizado ninguna reserva.

## Contraste directo con Omio

Se abrieron los enlaces de la primera opción de tren, sin iniciar una reserva:

- Ida, 12 de enero: Renfe INTERCITY, León 18:53 → Madrid Chamartín 21:12.
  Omio mostraba 38 € para dos viajeros y un trayecto de ida.
- Vuelta, 15 de enero: Renfe INTERCITY, Madrid Chamartín 07:04 → León 09:25.
  Omio mostraba 38 € para dos viajeros y un trayecto de ida.

La suma comprobada es 38 + 38 = 76 € del grupo. En este caso el importe devuelto
por la consulta ya correspondía a los dos viajeros: no debía multiplicarse otra vez.
El precio puede cambiar y el proveedor advierte de posibles cargos antes del pago.
El autobús y las demás tarifas se recibieron de API.SH, pero no se contrastaron
individualmente en las páginas de reserva.

Esta ejecución verifica una conexión real y el alcance del precio de un caso de
tren. No demuestra cobertura de todas las rutas, un precio final de reserva ni
superioridad frente al agente único.
