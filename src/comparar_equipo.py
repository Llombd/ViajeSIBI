"""Comparación del planificador de un agente con el equipo de cuatro."""
from time import monotonic

from src.equipo_viaje import EquipoViaje
from src.geografia import destinos_del_ambito
from src.seleccion_viaje import (
    proponer_busquedas, decidir_siguiente_busqueda, explorar_ofertas,
)


def comparar_un_agente_y_equipo(cliente, consultar, origen, fechas, gustos, adultos, presupuesto,
                               medios=("avion",), progreso=None, ambito="cualquiera", continente="cualquiera",
                               *, max_transporte=None, max_alojamiento=None):
    """Mismo encargo, ofertas y máximo de 12 consultas y tres destinos/fechas."""
    autorizados = destinos_del_ambito(origen, ambito, medios, continente)
    if not autorizados:
        return [("Un agente con herramientas", [], [], []), ("Equipo de cuatro agentes", [], [], [])]
    if progreso:
        progreso("[Agente único] Preparando y comprobando sus propuestas…")
    criterios = gustos if medios == ("avion",) else {
        "gustos": gustos, "medios_permitidos": medios, "cobertura_terrestre": "Solo ciudades españolas del catálogo",
    }
    if max_transporte is not None or max_alojamiento is not None:
        criterios = {"preferencias": criterios, "tope_transporte_grupo": max_transporte,
                     "tope_alojamiento_grupo": max_alojamiento}
    propuestas = proponer_busquedas(cliente, origen, fechas, criterios, adultos, presupuesto, destinos_autorizados=autorizados)
    observaciones = []
    inicio = monotonic()
    planes, traza, _ = explorar_ofertas(
        consultar, origen, propuestas, adultos, presupuesto,
        replantear=lambda datos: decidir_siguiente_busqueda(
            cliente, origen, fechas, criterios, adultos, presupuesto, datos, propuestas, destinos_autorizados=autorizados,
        ),
        fechas=fechas, observaciones=observaciones, limite_intentos=3,
        conservar_pendientes=True, limite_total=presupuesto, medios=medios, destinos_autorizados=autorizados,
        max_transporte=max_transporte, max_alojamiento=max_alojamiento,
    )
    traza.append(f"Tiempo del agente único tras la propuesta inicial: {monotonic() - inicio:.1f} s.")
    equipo = EquipoViaje(cliente, consultar, max_consultas=12, medios=medios, progreso=progreso, destinos_autorizados=autorizados)
    planes_equipo, pasos_equipo, _ = equipo.planificar(
        origen, fechas, gustos, adultos, presupuesto, intentos=3, objetivo=3,
        max_transporte=max_transporte, max_alojamiento=max_alojamiento,
    )
    return [
        ("Un agente con herramientas", observaciones, planes, traza),
        ("Equipo de cuatro agentes", equipo.informes, planes_equipo, pasos_equipo),
    ]
