# ViajeSIBI

Proyecto universitario de búsqueda de viajes con Python, Streamlit, Ollama y
`qwen3:4b`. El usuario indica origen, fechas o disponibilidad, viajeros,
presupuesto y preferencias. El equipo propone destinos y consulta transporte y
alojamiento para comparar el **coste conjunto del viaje**.

El objetivo es encontrar el viaje completo más económico entre las opciones
comprobadas que respeten las condiciones del grupo.

## Entrega del 22 de diciembre de 2026

| Material | Dónde encontrarlo |
| --- | --- |
| Memoria de 17 páginas | [Descargar el documento de Word](entrega-22-diciembre/Memoria%20ViajeSIBI%20-%2017%20p%C3%A1ginas.docx) |
| Presentación de 18 diapositivas | [Descargar el PowerPoint](entrega-22-diciembre/Presentaci%C3%B3n%20ViajeSIBI.pptx) |
| Vídeo de la defensa | Pendiente de grabación. Duración prevista de unos 30 minutos, con un máximo de 40. |

La memoria desarrolla la planificación, el control y la innovación en
ViajeSIBI. La defensa incluye una demostración que reproduce una búsqueda
archivada, con el cambio de Madrid a Barcelona para ajustar el viaje a 600 €
de presupuesto de grupo.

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

Los cuatro roles utilizan el mismo Qwen3. Cada llamada combina las instrucciones
del rol con los datos de la decisión actual y, cuando corresponde, incorpora
los resultados de los pasos anteriores.

| Agente | Responsabilidad |
| --- | --- |
| Coordinación | Encarga consultas y decide qué componente revisar, considerando el total del viaje. |
| Destinos | Propone ciudades y fechas entre las opciones permitidas. |
| Transporte | Decide qué medios autorizados y opciones consultar. |
| Alojamiento | Consulta estancias según los filtros y los costes observados. |

El coordinador recibe los resultados antes de elegir el siguiente encargo. Puede
volver a un especialista o pedir otra propuesta, sin una secuencia fija de
herramientas. Python ejecuta las consultas, valida los datos y combina los costes.
La sección **Actividad de los agentes** se actualiza durante la búsqueda y queda
visible al terminar. Muestra los datos que entran en la decisión, las acciones
disponibles, los encargos entre roles y los precios que devuelven las herramientas.
Activa **Revisar la actividad paso a paso** para seguir cómo esos resultados
llevan al siguiente encargo.

### Ejemplo de coordinación

Este diagrama resume la búsqueda simulada que se puede reproducir en
**Demostraciones → Replanteamiento paso a paso**. Los importes son para el grupo.

```mermaid
sequenceDiagram
    participant Web as Streamlit
    participant C as Coordinación
    participant D as Destinos
    participant T as Transporte
    participant A as Alojamiento
    participant P as Herramientas Python
    Web->>C: Solicitud con presupuesto de 600 €
    C->>D: Pedir ciudad y fechas
    D-->>C: Proponer Madrid
    C->>T: Comprobar ida y vuelta
    T->>P: Buscar vuelos por precio
    P-->>T: Devolver tarifas de ida y vuelta
    T-->>C: Informar del transporte desde 338 €
    C->>A: Buscar una estancia para completar el viaje
    A->>P: Buscar estancias por precio
    P-->>A: Devolver tarifas de alojamiento
    A-->>C: Informar de la estancia desde 330 €
    Note over C,P: Python combina las ofertas. Total de 668 €
    C->>D: Pedir otra combinación al superar los 600 €
    D-->>C: Proponer Madrid en otras fechas
    Note over C,P: Se comprueban transporte y estancia. Total de 776 €
    C->>D: Pedir otra combinación
    D-->>C: Proponer Barcelona
    Note over C,P: Se comprueban transporte y estancia. Total de 500 €
    C-->>Web: Mostrar los resultados y la traza
```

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
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[interfaz]'
```

Inicia Streamlit:

```bash
.venv/bin/python -B -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504
```

Abre <http://127.0.0.1:8504/>. Para ver la ejecución archivada, entra en
**Demostraciones → Replanteamiento paso a paso** y usa el deslizador **Último
paso visible**. Esta reproducción funciona sin Ollama ni claves.

Para ejecutar búsquedas nuevas, abre Ollama en el Mac o inicia `ollama serve`
en otra terminal. Si todavía necesitas descargar el modelo, ejecuta
`ollama pull qwen3:4b`. Las búsquedas reales requieren las claves y cuotas de
sus proveedores.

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
2. Introduce adultos, presupuesto por persona y margen que aceptarías. Puedes fijar topes para el transporte de ida y vuelta y para la estancia del grupo.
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

- **Replanteamiento paso a paso:** reproduce desde el repositorio una búsqueda
  grabada con Qwen3 y datos ficticios. Permite recorrer los pasos sin Ollama ni
  claves. El equipo cambia primero las fechas de Madrid y después prueba Barcelona.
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

En la [comparación del 11 de diciembre de 2026](evals/resultado_equipo_2026-12-11.json),
Qwen3 ejecutó ambos métodos con ofertas ficticias. Los importes son por grupo.

| Origen | Presupuesto | Agente único | Equipo |
| --- | ---: | ---: | ---: |
| Valencia | 600 € | 470 € | 618 € |
| León | 500 € | 488 € | 584 € |
| Bilbao | 700 € | 478 € | 574 € |

El agente único cumplió el presupuesto en los tres casos y el equipo, en uno.
Ambos hicieron 12 consultas lógicas de datos por caso. El agente único hizo
3 llamadas a Qwen3 y el equipo, 18. Estos resultados corresponden a los tres
encargos simulados de esa tanda. En los tres, el equipo dedicó cuatro consultas
a probar Madrid en otras fechas y obtuvo el mismo importe. El agente único
exploró otras ciudades tras obtener un total completo. El [README de evaluación](evals/README.md)
recoge el protocolo, las comprobaciones y la comparación anterior de noviembre.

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
- `entrega-22-diciembre/`: memoria y presentación de la defensa.
- `output/pdf/`: diarios históricos incorporados antes de separar las entregas académicas.

Los diarios semanales y el resumen posterior se entregan en OSF.

El prototipo de terminal con quince destinos ficticios se mantiene por compatibilidad
(`.venv/bin/python -B -m src.main`). Su código usa `agent.py`, `tools.py`,
`prompts.py`, `presentacion.py` y `data/`; no es el buscador real de la web.
La web reutiliza de `agent.py` el cliente local de Ollama.

Se han retirado el laboratorio de estrategias, la demo determinista de coordinación
y la pantalla de defensa del proyecto para centrar la aplicación en buscar,
revisar y evaluar viajes completos. Los informes y la base de datos existentes
no se borran y los resultados históricos no se atribuyen a la versión actual.

## Comprobación técnica de la entrega

El [registro del 11 de diciembre de 2026](evals/README.md#comprobación-de-entrega-11-de-diciembre-de-2026)
documenta 266 pruebas automáticas sin omisiones y una búsqueda simulada desde
la interfaz. La [revisión del 29 de noviembre](evals/cierre_proyecto_2026-11-29.md)
conserva los resultados de esa fecha.
