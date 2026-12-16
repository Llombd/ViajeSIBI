# Evaluación y demostraciones de ViajeSIBI

La aplicación busca viajes completos: destino y fechas, transporte y alojamiento.
La evaluación conserva resultados favorables y desfavorables; no presupone que
cuatro agentes consigan mejores precios que uno.

## Evaluación actual

En la pestaña **Evaluación** se puede comparar un agente con herramientas con el
equipo de cuatro agentes. Ambos usan Qwen3, las mismas condiciones y hasta doce
consultas de herramientas y tres combinaciones de destino y fechas. Se muestran
coste conjunto, cumplimiento del presupuesto, consultas y decisiones del modelo.
Las consultas idénticas reutilizan datos dentro de la comparación.

La comparación real consume las APIs. La simulada utiliza ofertas ficticias.
Puedes guardar ambas y abrirlas después en **Evaluación → Comparaciones guardadas**
sin consultar de nuevo al modelo ni a los proveedores. Son mediciones de los dos
sistemas completos; no aíslan el número de agentes como única causa.

Para ejecutar la batería de desarrollo con Qwen3 y datos ficticios:

```bash
.venv/bin/python -B -m evals.evaluar_equipo --salida /tmp/equipo-viajesibi.json
```

Para preparar cuatro búsquedas y comparaciones guardadas:

```bash
.venv/bin/python -B -m evals.generar_demostraciones
```

Ambos comandos requieren Ollama y tardan varios minutos. No consumen las APIs.

## Evidencia conservada

- [Evaluación del 11 de diciembre](resultado_equipo_2026-12-11.json): los tres
  casos se completaron con Qwen3 real y ofertas ficticias. Los resultados y el
  ensayo de la interfaz se resumen al final de esta página.
- [Cuatro casos del 16 de noviembre](guia_demostraciones_2026-11-16.md): presupuestos
  holgado, ajustado, insuficiente y un grupo de cuatro. En los tres casos con viaje
  válido el agente único obtuvo menor precio que el equipo.
- [Demostraciones multimodales](demostraciones_transporte_2026-11-16.json): búsquedas
  con trenes ficticios. Permitir varios medios no implica consultarlos todos.
- [Comprobación de transporte real](verificacion_transporte_real_2026-11-16.md): una
  ida y vuelta de tren para dos viajeros contrastada en Omio; alojamiento provisional.
- [Archivo histórico](historico/README.md): pilotos y versiones anteriores,
  conservados para no perder la evidencia ni presentar solo los casos favorables.

`comparar.py`, `casos.json` y `evaluar_replanteamiento.py` corresponden a los
protocolos anteriores (catálogo de terminal o lista fija). Se mantienen como
referencia técnica, fuera de los selectores de la aplicación actual.

## Pruebas automáticas

```bash
.venv/bin/python -B -m unittest discover -s tests
```

No necesitan Ollama ni claves y no hacen búsquedas reales. Las pruebas de interfaz
requieren Streamlit. El resultado de una ejecución anterior no garantiza que una
revisión posterior pase la suite.

## Revisión del 25 de noviembre de 2026

El evaluador de Terminal utiliza ahora `comparar_un_agente_y_equipo`, el mismo
procedimiento que la web. Conserva los tres encargos fijados previamente, comparte
respuestas de consultas idénticas y distingue las consultas lógicas por método de
las peticiones distintas al proveedor. El orden es agente único y luego equipo;
el tiempo total no se interpreta como una comparación independiente de velocidad.
Los informes incluyen huellas del código y conservan los errores de conexión.
Un archivo existente no se sobrescribe: utiliza otro nombre para cada ejecución.

Los límites de la planificación con alternativas son globales: 12 consultas de
herramientas, 25 decisiones y 14 turnos de coordinación. Cambiar de salida o relajar
una preferencia autorizada no reinicia esos contadores. Se conservan las opciones
comprobadas cuando se agotan los límites. La etapa inicial admite tres combinaciones;
las alternativas admiten una por etapa, si queda presupuesto de ejecución.

Verificación automática: 252 pruebas pasan, sin omisiones. No se han usado las APIs
reales de viajes en esta revisión. Los avisos de Streamlit durante AppTest no son
fallos de prueba; queda un aviso de inicialización duplicada del campo Noches.

## Cierre de revisión: semana del 23 al 29 de noviembre

- El 29 de noviembre pasan **254 pruebas**, sin omisiones. Se mantienen las pruebas
  de costes, límites, filtros, transporte, fechas y guardados. Las dos nuevas cubren
  respuestas terrestres incompletas; no requieren el modelo ni APIs.
- Las respuestas de tren y autobús se filtran antes de combinar trayectos. Una vuelta
  ausente o inválida no crea una oferta ni interrumpe la búsqueda con una excepción.
- Al agotarse los límites globales, el registro deja de anunciar alternativas que
  no se van a consultar.
- Datos y evaluaciones ocupan menos de 1 MB. Los informes históricos conservan
  resultados desfavorables y no se usan como datos actuales ni como ofertas reales.
- `resultado_equipo_2026-11-25.json` registra fallos de conexión con Ollama.
  `resultado_equipo_2026-11-25_con_ollama.json` solo contiene el caso de Valencia:
  agente único 500 EUR, equipo 668 EUR, presupuesto 600 EUR. Es una evaluación
  incompleta, no una batería de tres casos terminada ni evidencia de superioridad
  del equipo. No se ha repetido la batería ni consumido APIs reales en este cierre.

El guion de la revisión de noviembre está en `guia_demostraciones_2026-11-16.md`. El laboratorio de aprendizaje
retirado permanece únicamente en el archivo histórico. Los datos del catálogo de
Terminal y sus pruebas siguen siendo necesarios mientras se conserve ese modo.

### Revisión adicional de cierre, 29 de noviembre

La guía de entrega actual es [cierre_proyecto_2026-11-29.md](cierre_proyecto_2026-11-29.md).
Pasan 259 pruebas sin omisiones. Se comparan hasta dos regresos dentro de la
herramienta, se reserva una consulta para la estancia y se controlan respuestas
inválidas y cierres parciales del equipo. La guía del día 16 conserva su valor
histórico, pero sus cifras no corresponden a esta versión.

- `resultado_equipo_2026-11-29.json`: tanda interrumpida antes de la simplificación
  del especialista de transporte; solo contiene el caso de Valencia.
- `prueba_integracion_qwen_2026-11-29.json`: integración correcta con Qwen3 real y
  ofertas ficticias, 618 EUR, 4 consultas de datos y 6 decisiones del modelo.
  No es una comparación de métodos ni utiliza ofertas reservables.
- `resultado_equipo_2026-11-29_final.json`: **tres casos completados** con Qwen3
  y datos ficticios. El agente único obtuvo 500/488/478 EUR y el equipo
  618/584/574 EUR, respectivamente desde Valencia/León/Bilbao. Cada método
  utilizó 12 consultas de datos por caso; el agente único 3 decisiones y el
  equipo 18. Se conservan también en Evaluación → Comparaciones guardadas.
  El equipo no mejoró el precio en esta tanda. No hubo consultas a APIs reales.

## Comprobación de entrega, 11 de diciembre de 2026

Se verificó la instalación editable y pasaron 266 pruebas sin omisiones.
En un Mac con Ollama 0.40.21, una búsqueda simulada desde la interfaz, para
dos adultos desde Valencia del 2 al 5 de marzo de 2027, completó 12 consultas
de datos y 20 llamadas a Qwen3 en 13,4 segundos. El mejor resultado simulado
fue Madrid por 618 EUR (288 de transporte y 330 de estancia). La traza muestra
la revisión de alojamiento y las dos propuestas posteriores.

La [comparación actual](resultado_equipo_2026-12-11.json) repite los tres casos
del 29 de noviembre con el código de entrega y datos ficticios.

| Origen | Presupuesto del grupo | Agente único | Equipo |
| --- | ---: | ---: | ---: |
| Valencia | 600 EUR | 470 EUR | 618 EUR |
| León | 500 EUR | 488 EUR | 584 EUR |
| Bilbao | 700 EUR | 478 EUR | 574 EUR |

El agente único cumplió el presupuesto en los tres casos y el equipo en uno.
Por caso, ambos hicieron 12 consultas de datos. El agente único hizo 3 llamadas
al modelo y el equipo 18. Las huellas del informe coinciden con el código
evaluado y cada total coincide con transporte más estancia. Un fallo que
interrumpa un método queda identificado en el informe y el comando termina
con código distinto de cero. No se hicieron consultas a proveedores reales.
