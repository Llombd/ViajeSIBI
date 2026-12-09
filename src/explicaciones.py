"""Explicaciones deterministas basadas en ofertas y criterios de la consulta."""
from src.seleccion_viaje import CIUDADES
from src.geografia import AMBITOS, CONTINENTES


def explicar_opcion(plan, origen, presupuesto):
    """No atribuye características de una ciudad a partir de los gustos del usuario."""
    textos = []
    total = plan["total"]
    if not plan.get("impuestos_confirmados", True):
        textos.append("Es una tarifa provisional: faltan impuestos de la estancia por confirmar. "
                      "No se considera un viaje con precio total confirmado dentro del presupuesto.")
    elif total <= presupuesto:
        textos.append(f"El coste conjunto comprobado está dentro del presupuesto del grupo. "
                      f"Quedan {presupuesto - total:.2f} € respecto al límite de {presupuesto:.2f} €.")
    else:
        textos.append(f"El coste conjunto comprobado supera el presupuesto del grupo en "
                      f"{total - presupuesto:.2f} €. Se presenta como alternativa, no como una opción dentro del presupuesto base.")
    salida = plan.get("salida", origen)
    if salida == origen:
        textos.append(f"Mantiene la ciudad de salida: {CIUDADES[origen]}.")
    else:
        textos.append(f"Cambia la salida de {CIUDADES[origen]} a {CIUDADES[salida]}. "
                      "El traslado hasta esa salida no está incluido.")
    criterios = plan.get("criterios_busqueda")
    if criterios:
        if criterios.get("ambito") in AMBITOS:
            textos.append("Ámbito utilizado en esta búsqueda: " + AMBITOS[criterios["ambito"]] + ".")
        if criterios.get("continente") in CONTINENTES:
            textos.append("Continente utilizado en esta búsqueda: " + CONTINENTES[criterios["continente"]] + ".")
        fechas = [plan["ida_fecha"].isoformat(), plan["vuelta_fecha"].isoformat()]
        if fechas in criterios.get("fechas_consultables", []):
            textos.append("Las fechas de esta opción pertenecen a las ventanas permitidas en esa búsqueda.")
        omitidos = set(plan.get("preferencias_omitidas", ()))
        gustos = [g for g in criterios.get("gustos", []) if g not in omitidos]
        if gustos:
            textos.append("Gustos usados para orientar al agente: " + ", ".join(gustos)
                          + ". Su presencia en el destino no ha sido verificada por las herramientas de transporte y alojamiento.")
        elif not criterios.get("gustos"):
            textos.append("No se indicaron gustos para orientar esta búsqueda.")
        if criterios.get("tipos") is not None or criterios.get("nota_minima", 0) > 0:
            textos.append("Se aplicaron los filtros de tipo y/o valoración de alojamiento indicados en esa búsqueda.")
        for campo, componente in (("max_transporte", "transporte"), ("max_alojamiento", "alojamiento")):
            tope = criterios.get(campo)
            if tope is not None:
                textos.append(f"El tope de {componente} en esta búsqueda era de {tope:.2f} € para el grupo.")
    if plan.get("preferencias_omitidas"):
        textos.append("Gustos que dejaron de guiar esta alternativa: " + ", ".join(plan["preferencias_omitidas"]) + ".")
    textos.append("Se compara con las opciones consultadas; no se garantiza el precio más bajo de todo el mercado.")
    return textos
