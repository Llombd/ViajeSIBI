# Demostraciones del 16 de noviembre de 2026

Qwen3:4b ejecutado en Ollama local. Ofertas ficticias generadas por el proveedor de simulación. Sin consultas a SerpApi. Cada caso se ejecutó una vez; se conservan todos los resultados.

| Caso | Origen | Adultos | Presupuesto del grupo | Agente único | Equipo de cuatro |
|---|---|---:|---:|---:|---:|
| Presupuesto holgado | VLC | 2 | 1200 € | 470.00 € | 550.00 € |
| Presupuesto ajustado | VLC | 2 | 600 € | 470.00 € | 500.00 € |
| Presupuesto insuficiente | LEN | 2 | 100 € | Sin viaje confirmado | Sin viaje confirmado |
| Grupo de cuatro, cinco noches | BIO | 4 | 1800 € | 1300.00 € | 1672.00 € |

## Cómo enseñarlas

Abre **Demostraciones → Replanteamiento paso a paso** para reproducir el caso
de 600 € desde el informe del repositorio. Funciona sin claves, Ollama ni una
base de datos previa. Avanza **Último paso visible** para seguir los encargos,
las respuestas de cada especialista y las sumas del equipo. Madrid costó 668 €
en la primera ventana y 776 € en la segunda. Barcelona bajó el total a 500 €.
La tabla permite comparar los tres intentos con el mismo presupuesto.

Si generaste y guardaste los cuatro casos en la base local, en **Demostraciones →
Búsquedas guardadas** aparecen con el prefijo **Simulación**:
Valencia / 1200 €, Valencia / 600 €, León / 100 € y Bilbao / 1800 €.
Muestran las búsquedas del equipo ya ejecutadas en esta tanda, con vuelos,
alojamientos y decisiones originales. No son ejecuciones nuevas ni ofertas reales.
La de Valencia / 600 € es la más clara para enseñar el ciclo de revisión.

Para comparar ambos métodos:

1. Abre la aplicación y entra en **Evaluación → Comparaciones guardadas**.
2. Elige las cuatro comparaciones más recientes: Valencia / 1200 €, Valencia / 600 €, León / 100 € y Bilbao / 1800 €.
3. Abre las decisiones: la primera línea identifica el caso y sus condiciones. Observa los encargos de Coordinación a Destinos, Transporte y Alojamiento.
4. En el caso ajustado, muestra cómo Madrid supera el presupuesto y el equipo termina comprobando Barcelona dentro del límite.
5. En el caso insuficiente, muestra que no recomienda viajes inventados ni concluye que ha agotado todo el mercado.

Las comparaciones guardadas se pueden abrir sin Ollama y sin API. Para volver a ejecutarlas sí hace falta Ollama. El archivo JSON contiguo conserva ofertas completas, fechas, métricas y trazas; SQLite conserva la reproducción en la interfaz.

## Qué se puede afirmar

Las trazas muestran colaboración y revisión de decisiones a partir de herramientas. En esta tanda el equipo no mejoró el precio del agente único: los tres casos con viaje válido fueron más baratos con el agente único, y ambos fallaron con 100 €. No presentar estos resultados como prueba de superioridad del equipo. Las preferencias libres las interpreta Qwen3; esta simulación no verifica que una ciudad tenga realmente los gustos solicitados.

Informe completo: [demostraciones_20261116T003418Z-8cfcfb89.json](demostraciones_20261116T003418Z-8cfcfb89.json).

## Guion breve para el profesor

«Mi proyecto busca un viaje completo sin que el usuario tenga que elegir el
destino. El usuario indica origen, fechas, presupuesto y prioridades. Un
coordinador encarga decisiones a tres especialistas: Destinos, Transporte y
Alojamiento. Todos usan Qwen3, con instrucciones y estados separados.

Las herramientas devuelven ofertas y Python valida y suma vuelo y estancia.
El equipo recibe esos resultados y puede revisar el transporte, el alojamiento,
el destino o las fechas permitidas. Conserva los resultados comprobados y tiene
límites para no consultar indefinidamente.

Voy a mostrar el caso de 600 €: Madrid supera el presupuesto. El equipo revisa
opciones y termina comprobando Barcelona por 500 €. Aquí se ve qué especialista
actúa, qué devuelve y qué decisión toma después el coordinador. En esta
demostración los datos son ficticios; la búsqueda habitual usa SerpApi.»

Si pregunta por ChatGPT o Gemini: «También pueden usar herramientas y comportarse
como agentes. Lo que puedo demostrar en mi implementación es el ciclo ejecutado,
los datos que respaldan cada precio y el respeto de las condiciones. No afirmo
que cuatro agentes sean siempre mejores: lo estoy midiendo y esta tanda dio
mejores precios con el agente único.»

Si pregunta por aprendizaje: «Revisar una búsqueda no entrena al modelo. La versión
actual guarda prioridades confirmadas y puede proponer recordar la ciudad de origen
tras rechazos repetidos. El laboratorio anterior de aprendizaje se retiró y sus
experimentos están en el archivo histórico; no lo presento como una función actual.
No modifico los pesos de Qwen3.»
