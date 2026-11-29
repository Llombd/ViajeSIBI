# Revisión de entrega · 29 de noviembre de 2026

## Qué resuelve el proyecto

Buscar un viaje completo sin exigir que la persona elija primero el destino.
El usuario indica condiciones; Qwen3 elige acciones entre las permitidas y recibe
los resultados de las herramientas antes de decidir el siguiente paso.

Coordinación reparte el trabajo; Destinos elige ciudad y periodo; Transporte
consulta medios autorizados; Alojamiento consulta estancias. Son cuatro roles
del mismo modelo local, no cuatro modelos entrenados por separado.

Python valida restricciones, combina transporte y estancia, calcula importes y
limita las consultas. Esa validación no es aprendizaje ni una decisión del LLM.
La aplicación conserva preferencias confirmadas, sin entrenar los pesos del modelo.

## Correcciones de cierre

- Una decisión JSON con un tipo incorrecto se rechaza y cierra con un mensaje
  controlado. No ejecuta una herramienta inexistente.
- Al comparar dos salidas de avión se reserva una consulta para el alojamiento
  si aún no hay ninguna estancia. Así no se gastan las últimas consultas en
  precios de vuelo sin poder completar el viaje.
- Transporte elige el medio y la búsqueda mediante Qwen3. La herramienta compara
  hasta dos regresos sin pedir al modelo que descarte uno antes de conocer su
  tarifa. Es la misma comparación de tarifas utilizada por el agente único.
- Destinos recibe también el origen y el número de viajeros, además de gustos,
  presupuesto y resultados anteriores.
- El agotamiento de turnos se indica expresamente; no equivale a haber agotado
  todo el mercado.
- Las pruebas comprueban que un fallo posterior de Qwen3 conserva el viaje ya
  verificado, además de los casos de revisión de destino, transporte y hotel.
- La tabla de evaluación mantiene tipos homogéneos cuando faltan métricas en
  resultados antiguos, evitando errores de conversión de la interfaz.

## Resultado de las pruebas automáticas

**259 pruebas, todas correctas y sin omisiones**, ejecutadas después de los
cambios. Incluyen la interfaz mediante Streamlit AppTest, filtros, presupuestos,
guardados, transporte, fechas locales de hotel y decisiones controladas.

Dos ejecuciones anteriores tuvieron un tiempo de espera en una prueba de
interfaz mientras se ejecutaba la evaluación extensa de Ollama. Tras detener
esa carga, la suite terminó en 6,4 segundos sin ampliar los tiempos de espera
ni omitir la prueba.

## Evaluación extensa interrumpida

`resultado_equipo_2026-11-29.json` conserva el primer caso de la versión anterior
a la simplificación del especialista de transporte: Valencia, dos viajeros,
600 EUR; agente único 500 EUR, equipo 668 EUR. La tanda se detuvo durante el
segundo caso por la carga sobre el Mac. No es una evaluación completa de la
versión final ni una demostración de ventaja del equipo.

## Prueba de integración de la versión corregida

Qwen3 real completó un viaje simulado Valencia–Madrid del 2 al 5 de marzo de
2027, dos adultos, límite de 1400 EUR. Resultado: **288 EUR de transporte +
330 EUR de estancia = 618 EUR**, con 4 consultas de datos y 6 decisiones del
modelo. Se permitieron Madrid, Barcelona y Oporto; Qwen3 eligió Madrid. Es una
prueba acotada de integración, no una comparación ni una predicción de precios.

La traza y las huellas del código están en
`prueba_integracion_qwen_2026-11-29.json`. La reproducción se guarda también en
**Demostraciones → Búsquedas guardadas**, identificada como integración final
del 29 de noviembre. Se puede mostrar sin una nueva llamada a Ollama ni a APIs.

## Evaluación final completada

La segunda tanda terminó los tres casos definidos previamente, usando Qwen3
real y ofertas ficticias. Archivo: `resultado_equipo_2026-11-29_final.json`.

| Origen, dos adultos | Presupuesto del grupo | Agente único | Equipo | Dentro del presupuesto |
|---|---:|---:|---:|---|
| Valencia | 600 EUR | 500 EUR | 618 EUR | Solo agente único |
| León | 500 EUR | 488 EUR | 584 EUR | Solo agente único |
| Bilbao | 700 EUR | 478 EUR | 574 EUR | Ambos |

Cada método utilizó 12 consultas de datos por caso. El agente único necesitó
3 llamadas al modelo y el equipo 18. Las consultas compartidas pueden reutilizar
la caché; no son cargos de una API real. Los precios son del simulador.

Se verificaron las huellas del código evaluado, los límites y que cada total
coincidiera con transporte más estancia. Las tres comparaciones se guardaron
y se volvieron a leer en SQLite; están en **Evaluación → Comparaciones guardadas**,
con la etiqueta de evaluación final del 29/11/2026 en la traza.

**Conclusión:** el agente único consiguió mejor precio en los tres casos y
cumplió el presupuesto en tres, frente a uno del equipo. La simplificación de
Transporte mejoró el equipo en el caso de Valencia (668 a 618 EUR, 25 a 18
decisiones), pero no superó al agente único. Son ejecuciones individuales con
datos ficticios: no se demuestra una ventaja general ni frente a otros productos.

La aplicación queda comprobada funcionalmente. La hipótesis de que cuatro
agentes mejoran el resultado económico **no queda respaldada** por esta tanda.
Presentar este resultado y sus límites es parte de una evaluación correcta;
no sustituye la valoración académica del profesor.

## Cómo reproducir la comprobación

Desde la carpeta del proyecto:

```sh
.venv/bin/python -B -m unittest discover -s tests
.venv/bin/python -m streamlit run app.py
```

En **Demostraciones → Búsqueda simulada** se ejecuta el equipo con Qwen3 y datos
ficticios. Requiere Ollama, pero no una clave de API. En las búsquedas guardadas
se reproducen resultados anteriores: no son consultas nuevas ni precios actuales.

La comparación reproducible utiliza el mismo código que la pestaña Evaluación:

```sh
.venv/bin/python -B -m evals.evaluar_equipo --salida evals/mi_evaluacion.json
```

El archivo de salida debe ser nuevo. Se conservan los tres encargos definidos
antes de ejecutar, incluidos los desfavorables. Ambos métodos tienen un máximo
de 12 consultas de datos y tres combinaciones destino/fechas. El equipo añade
llamadas de coordinación: también se cuentan, no son gratuitas.

## Cómo defenderlo

Mostrar primero un resultado con el desglose de transporte y estancia. Abrir
después las decisiones y señalar un resultado observado, la decisión siguiente
y la nueva consulta. Por ejemplo, un alojamiento caro puede provocar revisar
el transporte o cambiar de destino. Las pruebas controladas comprueban estos
ciclos; la comparación con Qwen3 mide qué consigue realmente el modelo.

El objetivo evaluable es conseguir viajes válidos con restricciones y un coste
de búsqueda acotado. Un único agente también puede replantear. Tener cuatro
roles no garantiza mejores precios: solo se puede afirmar una mejora en los
casos donde los resultados la demuestren. No se promete superar a Google Flights,
Booking, ChatGPT o Gemini sin una evaluación específica de esos productos.

## Límites que deben explicarse

- Los gustos libres orientan al modelo; las herramientas de vuelos y hoteles
  no verifican por sí mismas que una ciudad tenga buena cerveza, playa o museos.
- Hay una cobertura de ciudades y proveedores definida; no es todo el mercado.
- Una tarifa provisional no se presenta como un total confirmado.
- Los precios reales requieren API y disponibilidad; la simulación no permite reservar.
- Las pruebas automáticas no sustituyen una prueba de disponibilidad de los proveedores.
