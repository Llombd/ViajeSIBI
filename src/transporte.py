"""Medios permitidos y validación de ofertas terrestres de ida y vuelta."""
from datetime import datetime
from math import isfinite

MEDIOS_TRANSPORTE = {"avion": "Avión", "tren": "Tren", "autobus": "Autobús"}
CIUDADES_ESPANA = frozenset(("MAD", "VLC", "BCN", "SVQ", "AGP", "BIO", "ALC", "LEI",
                            "SCQ", "LEN", "OVD", "VLL"))


def validar_medios(medios):
    medios = tuple(dict.fromkeys(medios))
    if not medios or any(medio not in MEDIOS_TRANSPORTE for medio in medios):
        raise ValueError("Selecciona al menos un medio de transporte disponible.")
    return medios


def consultar_terrestre(consultar, ruta, medio):
    """No completa tarifas, horarios ni rutas ausentes o incompatibles.

    Devolvemos la misma tupla de coste y tramos que los vuelos, para combinar
    todos los transportes con las estancias mediante una única validación.
    """
    if medio not in ("tren", "autobus"):
        raise ValueError("Medio terrestre no válido.")
    if (ruta["departure_id"] not in CIUDADES_ESPANA or ruta["arrival_id"] not in CIUDADES_ESPANA
            or ruta["departure_id"] == ruta["arrival_id"]):
        return []  # No se consulta API.SH fuera de la cobertura terrestre.
    datos = consultar({**ruta, "engine": "transporte_terrestre", "medio": medio})
    opciones = []
    if isinstance(datos, dict) and datos.get("consulta_por_trayecto") is True:
        idas = trayectos_utilizables(datos)
        if not idas:
            return opciones
        regresos = consultar({**ruta, "engine": "transporte_terrestre", "medio": medio, "sentido": "vuelta"})
        datos = {"ofertas": [
            {"medio": medio, "moneda": "EUR", "viajeros": ruta["adults"], "ida_vuelta": True,
             "total_grupo": round(ida["precio_consulta"] + vuelta["precio_consulta"], 2),
             "ida": ida["tramos"], "vuelta": vuelta["tramos"]}
            for ida in idas for vuelta in trayectos_utilizables(regresos)
            if importe_terrestre_valido(ida.get("precio_consulta"))
            and importe_terrestre_valido(vuelta.get("precio_consulta"))
        ]}
    if not isinstance(datos, dict) or not isinstance(datos.get("ofertas"), list):
        return opciones
    for oferta in datos.get("ofertas", []):
        if not isinstance(oferta, dict):
            continue
        precio = oferta.get("total_grupo")
        if (type(precio) not in (int, float) or not isfinite(precio) or precio <= 0
                or oferta.get("moneda") != "EUR" or type(oferta.get("viajeros")) is not int
                or oferta.get("viajeros") != ruta["adults"]
                or oferta.get("medio") != medio or oferta.get("ida_vuelta") is not True):
            continue
        try:
            ida, vuelta = oferta["ida"], oferta["vuelta"]
            if not isinstance(ida, list) or not isinstance(vuelta, list) or len(ida) != 1 or len(vuelta) != 1:
                continue  # La primera versión terrestre solo admite servicios directos.
            for tramos, origen, destino, fecha in (
                (ida, ruta["departure_id"], ruta["arrival_id"], ruta["outbound_date"]),
                (vuelta, ruta["arrival_id"], ruta["departure_id"], ruta["return_date"]),
            ):
                tramo = tramos[0]
                salida, llegada = tramo["departure_station"], tramo["arrival_station"]
                inicio, fin = datetime.fromisoformat(salida["time"]), datetime.fromisoformat(llegada["time"])
                if (salida["id"] != origen or llegada["id"] != destino or tramo["medio"] != medio
                        or not tramo.get("operador") or inicio.date().isoformat() != fecha
                        or fin.date().isoformat() != fecha or inicio >= fin):
                    raise ValueError
            opciones.append((precio, ida, vuelta, None))
        except (KeyError, ValueError, TypeError, IndexError):
            continue
    return opciones


def importe_terrestre_valido(importe):
    return type(importe) in (int, float) and isfinite(importe) and importe > 0


def trayectos_utilizables(datos):
    """Filtra respuestas parciales antes de combinar; los horarios se validan después."""
    if not isinstance(datos, dict) or not isinstance(datos.get("trayectos"), list):
        return []
    return [t for t in datos["trayectos"] if isinstance(t, dict)
            and importe_terrestre_valido(t.get("precio_consulta"))
            and isinstance(t.get("tramos"), list) and len(t["tramos"]) == 1]
