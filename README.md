# ViajeSIBI

Proyecto universitario de búsqueda de viajes con Python, Streamlit, Ollama y
`qwen3:4b`. El usuario indica origen, fechas o disponibilidad, viajeros,
presupuesto y preferencias. El equipo propone destinos y consulta transporte y
alojamiento para comparar el **coste conjunto del viaje**.

El objetivo es encontrar opciones económicas entre las consultadas que respeten
las condiciones. No garantiza el precio mínimo de todo el mercado ni que el
equipo consiga mejores resultados que un agente único.

## Qué hace la aplicación

- Elige destinos sin exigir que el usuario los indique.
- Permite fechas exactas, un mes, un intervalo flexible o un periodo por defecto.
- Consulta vuelos y alojamiento con SerpApi y trenes y autobuses con API.SH.
- Combina los precios recibidos y conserva las mejores opciones comprobadas.
- Puede revisar transporte, alojamiento, fechas permitidas o destino según los
  resultados, dentro de sus límites de consultas.
- Muestra precio por persona y del grupo, trayectos, alojamiento y decisiones.
- Guarda búsquedas, comparaciones y prioridades locales en SQLite.

## Cómo trabajan los agentes

Los cuatro roles utilizan el mismo Qwen3 con instrucciones e historiales propios:

| Agente | Responsabilidad |
| --- | --- |
| Coordinación | Encarga consultas y decide qué componente revisar, considerando el total del viaje. |
| Destinos | Propone ciudades y fechas entre las opciones permitidas. |
| Transporte | Decide qué medios autorizados y opciones consultar. |
| Alojamiento | Consulta estancias según los filtros y los costes observados. |

El coordinador recibe los resultados antes de elegir el siguiente encargo. Puede
volver a un especialista o pedir otra propuesta, sin una secuencia fija de
herramientas. Python ejecuta las consultas, valida los datos y combina los costes.
Las trazas muestran decisiones y resultados, no razonamiento interno del modelo.

Cada búsqueda del equipo tiene hasta 12 consultas de herramientas, 25 decisiones
del modelo y 14 turnos de coordinación en total, incluidas las alternativas de salida
o preferencias. La etapa inicial admite tres combinaciones de destino y fechas;
cada etapa alternativa admite una, siempre dentro de los límites globales restantes.
Encontrar una opción válida permite detenerse según el objetivo solicitado. Si se
agota un límite, se conservan las opciones obtenidas; pueden quedar otras sin
verificar. No se garantiza comprobar tres destinos ni todos los medios permitidos.

## Ejecutar la web

Desde la carpeta del proyecto, con Python 3.10 o superior:

```bash
cd /Users/lucia/Documents/viajeSIBI
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[interfaz]'
ollama pull qwen3:4b
```

Si el entorno y el modelo ya están preparados, no repitas la instalación.
Abre Ollama en el Mac o inicia `ollama serve` si no está activo. Después:

```bash
.venv/bin/python -B -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504
```

Abre <http://127.0.0.1:8504/>. Qwen3 utiliza Ollama local, sin una API de pago para
el modelo. Las búsquedas reales sí necesitan las claves y cuotas de sus proveedores.

## Conexiones reales

En **Planificar viaje**, introduce las claves en los campos protegidos:

- **SerpApi:** vuelos y alojamiento. Necesaria también si solo eliges tren o bus,
  porque la estancia se consulta con este proveedor.
- **API.SH:** trenes y autobuses, con datos de Omio. Proveedor independiente;
  consulta servicios nacionales directos con salida y llegada el mismo día.

Las claves solo duran la sesión. Para configurarlas antes de iniciar la app puedes
usar las variables de entorno `SERPAPI_API_KEY` y `APISH_KEY`. No las escribas en
archivos del repositorio, informes ni capturas. `.env.example` es una plantilla de
comentarios y no se carga automáticamente.

Las búsquedas se limitan a las ciudades configuradas, a las fechas muestreadas por
el formulario y a las ofertas devueltas por los proveedores. No se sustituye un
fallo de API por datos ficticios. API.SH tiene además un máximo de 12 peticiones
HTTP por búsqueda y 24 por comparación, incluidas búsquedas de ciudades. Se
reutilizan consultas idénticas durante la ejecución, sin contratar saldo al agotar
la cuota.

El [registro de la comprobación real](evals/verificacion_transporte_real_2026-11-16.md)
documenta una ida y vuelta de tren contrastada en Omio para dos viajeros: 38 + 38 =
76 euros del grupo. Es una verificación de ese caso, no una garantía de todos los
precios o cargos finales.

## Usar la aplicación

### Planificar viaje

El formulario utiliza filas de dos tarjetas alineadas, con el mismo ancho y altura
dentro de cada fila: salida y fechas, presupuesto y gustos, alojamiento y transporte.
En pantallas estrechas se apilan sin fijar alturas ni recortar contenido. Las conexiones se configuran al final y un
resumen permite revisar origen, viajeros, noches y presupuesto antes de buscar.
Los campos se conservan durante la sesión al cambiar de pestaña. Si modificas las
condiciones después de buscar, se avisa de que los resultados corresponden a la
búsqueda anterior hasta que vuelvas a ejecutar la consulta. Los resultados se
presentan ordenados por precio en tarjetas; los trayectos y las decisiones del
equipo se pueden desplegar sin ocupar toda la pantalla.

1. Indica ciudad de salida, ámbito y continente, disponibilidad y número de noches o fechas exactas.
2. Introduce adultos, presupuesto por persona y margen que aceptarías.
3. Añade gustos opcionales y marca los que quieres conservar al buscar alternativas.
4. Elige filtros de alojamiento y medios de transporte permitidos.
5. Pulsa **Encontrar opciones**. Un panel de actividad muestra las acciones y los
   resultados a medida que trabaja cada agente. Al terminar puedes desplegarlo.
6. Usa **Guardar esta búsqueda para la demo** para conservar esa ejecución.

El margen total está limitado a 100 euros por grupo. Las alternativas pueden
considerar ese margen, otra salida autorizada o gustos flexibles; no cambian por
sí solas las condiciones protegidas. Los traslados desde la ciudad original hasta
una salida alternativa no están incluidos en el importe.

Las prioridades pueden guardarse con tu consentimiento. Tras rechazar repetidamente
otra salida, la aplicación puede proponer recordar tu ciudad de origen. Es una
preferencia persistente; no entrena Qwen3 ni aprende automáticamente cualquier gusto.

### Demostraciones

Solo hay dos opciones:

- **Búsquedas guardadas:** reproduce resultados y decisiones sin Ollama ni APIs.
  Los precios corresponden a la consulta original. Las simulaciones se identifican.
- **Búsqueda simulada:** ejecuta el mismo equipo con Qwen3 y ofertas ficticias, sin
  claves ni consumo de las APIs. No muestra enlaces de reserva.

El catálogo sintético genera vuelos, estancias y rutas terrestres ficticias para
probar el proceso. No representa tarifas ni conexiones reservables. Hay cuatro
[casos guardados de referencia](evals/guia_demostraciones_2026-11-16.md) y dos
[demostraciones multimodales](evals/demostraciones_transporte_2026-11-16.json).
Los guardados locales están en SQLite y no se incluyen en Git; los informes JSON
conservan la evidencia. Para generar una nueva tanda con Ollama:

```bash
.venv/bin/python -B -m evals.generar_demostraciones
```

### Evaluación

Compara un agente con herramientas y el equipo de cuatro agentes, con el mismo
Qwen3, condiciones y límites de consultas. Puedes ejecutar una comparación real o
simulada y guardar su resultado. **Comparaciones guardadas** conserva también las
mediciones antiguas con sus nombres y trazas originales.

Se muestran coste conjunto, viajes dentro del presupuesto, consultas y decisiones.
Los resultados pueden favorecer a cualquiera de los métodos. En la evaluación
final del 29 de noviembre, con Qwen3 real y ofertas ficticias, el agente único
obtuvo mejor precio en los tres casos y cumplió el presupuesto en los tres;
el equipo lo cumplió en uno. No se presenta esa tanda como superioridad del equipo.

Más detalles y comandos en [evals/README.md](evals/README.md).

## Explicación de las propuestas

Cada tarjeta incluye **Por qué se muestra esta opción**, construido por Python a
partir del precio, la salida y los criterios de esa búsqueda. Explica si cabe en
el presupuesto, si cambia la salida y qué gustos dejaron de orientar una alternativa.
Los gustos se muestran como orientación al modelo, nunca como características
verificadas de una ciudad. Las tarifas provisionales no se presentan como viajes
con precio total confirmado dentro del presupuesto.

Los criterios se conservan con los nuevos guardados. Un resultado antiguo sin esos
criterios no se explica usando preferencias del formulario actual. El panel de
actividad muestra acciones y resultados observados, sin razonamiento interno del
modelo, claves ni peticiones completas. No añade consultas de API ni cambia los
límites o las decisiones de los agentes.

## Ámbito y continente del viaje

El formulario separa el ámbito del continente:

- **Ámbito:** sin preferencia, nacional (mismo país de salida) o internacional (otro país).
- **Continente:** sin preferencia, Europa, Asia, América, África u Oceanía.
  Al elegir nacional, queda fijado automáticamente por el país de salida y no se
  puede seleccionar uno incompatible. Se actualiza si cambias la ciudad de origen.

Se han configurado 42 ciudades con país, continente y aeropuerto en `src/destinos.py`.
Europa conserva 25 ciudades; Asia tiene Tokio, Bangkok, Singapur, Seúl, Dubái y Nueva
Delhi; América, Nueva York, Ciudad de México, Toronto, Bogotá, Buenos Aires y Río de
Janeiro; África, Marrakech, El Cairo y Ciudad del Cabo; Oceanía, Sídney y Auckland.
No representa todas las ciudades del mundo ni garantiza ofertas para cada ruta.

Los vuelos y hoteles se consultan con las mismas herramientas de SerpApi. No se han
consumido consultas reales para verificar todos los nuevos destinos. Los vuelos pueden llegar en una fecha local distinta a la salida. Cada estancia se
consulta desde la llegada al destino hasta la salida del transporte de vuelta. Las
tarifas se combinan únicamente con transportes que correspondan a esas fechas.
La llegada a casa al día siguiente no añade una noche de hotel. Se mantienen las
fechas de salida y regreso solicitadas (salidas del transporte), sin alargar el viaje.
El resultado muestra entrada, salida y noches reales de alojamiento; pueden diferir
del intervalo indicado en el formulario. Si faltan horarios o no queda al menos una
noche en destino, se descarta esa combinación sin inventar fechas ni costes.
Las consultas adicionales respetan los límites existentes del agente.

Python restringe propuestas, revisiones y herramientas a la intersección de ambos
filtros, manteniéndola en las alternativas y en ambos métodos de evaluación. Si no
hay candidatos compatibles (por ejemplo, nacional desde España y Asia), se avisa
antes de llamar al modelo o a las APIs. Tren y autobús siguen limitados a servicios
nacionales españoles; no se consulta API.SH para el resto de las rutas.

El ámbito y continente se conservan en los nuevos guardados. Las explicaciones de
resultados antiguos no incorporan condiciones del formulario actual.

## Límites de los resultados

- Se compara transporte de ida y vuelta y estancia; no comidas, actividades,
  equipaje adicional ni traslados que el proveedor no haya incluido.
- Los precios con impuestos pendientes se presentan como provisionales. No se
  cuentan como un total confirmado dentro del presupuesto.
- Los enlaces permiten comprobar la oferta o buscar sus datos; no realizan reservas
  ni garantizan que el precio siga disponible.
- Los gustos orientan al modelo. Las consultas de transporte y alojamiento no
  verifican por sí solas playa, gastronomía, ambiente u otros intereses del destino.
- Las opciones se ordenan entre las comprobadas. Un límite o una búsqueda vacía no
  demuestra que no existan viajes válidos en todo el mercado.

## Pruebas automáticas

```bash
.venv/bin/python -B -m unittest discover -s tests
```

No requieren Ollama ni claves. Las consultas y decisiones del modelo se sustituyen
por respuestas controladas. Para ejecutar las pruebas de interfaz instala la
opción `interfaz`; sin Streamlit esas pruebas se omiten. Una entrega completa debe
pasar la suite sin omisiones. La limpieza elimina pruebas de funciones retiradas,
pero conserva las comprobaciones de costes, presupuestos, filtros y guardados.

## Organización

- `app.py`: inicio de Streamlit.
- `src/interfaz_ofertas.py`: formulario, resultados, demos y evaluación.
- `src/equipo_viaje.py`: equipo y ciclo de coordinación.
- `src/destinos.py` y `src/geografia.py`: ciudades, países, continentes y filtros geográficos.
- `src/ofertas_reales.py`: SerpApi, validación de ofertas y combinación de costes.
- `src/transporte.py` y `src/transporte_real.py`: medios, validación terrestre y API.SH.
- `src/seleccion_viaje.py`: disponibilidad, alternativas y planificador de referencia.
- `src/comparar_equipo.py` y `src/balance_comparacion.py`: comparación y métricas.
- `src/demo_ofertas.py`: proveedor ficticio para demostraciones y pruebas.
- `src/datos_viaje.py`: SQLite, guardados y preferencias.
- `tests/`: pruebas automáticas de las funciones que se mantienen.
- `evals/`: evaluación actual, demostraciones e informes de referencia.
- `evals/historico/`: mediciones anteriores conservadas, incluidos fallos y regresiones.
- `output/pdf/`: diarios históricos incorporados antes de separar las entregas académicas.

Los diarios semanales nuevos se preparan fuera del repositorio para entregarlos
en OSF. GitHub conserva el código, las instrucciones y las evidencias técnicas de
evaluación. Los diarios históricos ya registrados no implican que deban añadirse
nuevas entregas aquí.

El prototipo de terminal con quince destinos ficticios se mantiene por compatibilidad
(`.venv/bin/python -B -m src.main`). Su código usa `agent.py`, `tools.py`,
`prompts.py`, `presentacion.py` y `data/`; no es el buscador real de la web.
La web reutiliza de `agent.py` el cliente local de Ollama.

Se han retirado el laboratorio de estrategias, la demo determinista de coordinación
y la pantalla de defensa del proyecto para centrar la aplicación en buscar,
revisar y evaluar viajes completos. Los informes y la base de datos existentes
no se borran y los resultados históricos no se atribuyen a la versión actual.

## Revisión semanal del 23 al 29 de noviembre

La versión final de la revisión pasa **259 pruebas sin omisiones**. Se ha reforzado
la lectura de respuestas incompletas de tren y autobús y el cierre al agotarse los
límites, sin añadir agentes, pantallas ni proveedores. Los informes anteriores se
conservan separados en `evals/historico`; no representan resultados actuales.
El especialista de transporte decide qué búsqueda realizar; la herramienta
compara hasta dos regresos y reserva una consulta para la estancia cuando falta.
También se controlan decisiones JSON inválidas y se conservan resultados ante
un fallo del modelo. Tras una primera tanda interrumpida, la evaluación final de
Ollama completó los tres casos: el agente único consiguió mejor precio en todos.
No hay evidencia de superioridad del equipo. El alcance, los resultados y el guion de defensa
están en [la revisión de entrega](evals/cierre_proyecto_2026-11-29.md).
