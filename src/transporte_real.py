"""Consulta trenes y autobuses en API.SH sin guardar ni registrar la clave.

Contrato público: https://api.sh/docs/omio-search (proveedor independiente).
La ida y la vuelta se consultan por separado, para los adultos del encargo.
"""
from datetime import datetime
import json
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from src.ofertas_reales import ErrorConsultaOfertas, ErrorOfertas, importe_valido
from src.transporte import CIUDADES_ESPANA


def texto_normalizado(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold())
                   if unicodedata.category(c) != "Mn").strip()


def enlace_omio(url):
    if not isinstance(url, str):
        return None
    partes = urlsplit(url)
    return url if partes.scheme == "https" and partes.netloc in ("www.omio.com", "omio.com") else None


class ClienteTransporteReal:
    def __init__(self, clave, max_consultas=12):
        self.clave = clave
        self.max_consultas = max_consultas
        self.consultas = 0
        self.cache = {}

    def pedir(self, recurso, parametros):
        consulta = recurso, tuple(sorted(parametros.items()))
        if consulta in self.cache:
            return self.cache[consulta]
        if not self.clave:
            raise ErrorOfertas("Introduce la clave de API.SH para consultar trenes o autobuses reales.")
        if self.consultas >= self.max_consultas:
            raise ErrorConsultaOfertas("Se alcanzó el límite de consultas de API.SH; quedan opciones sin verificar.")
        self.consultas += 1
        peticion = Request("https://api.api.sh/omio/v1/" + recurso + "?" + urlencode(parametros),
                           headers={"x-api-key": self.clave, "Accept": "application/json"})
        try:
            with urlopen(peticion, timeout=120) as respuesta:
                datos = json.load(respuesta)
        except HTTPError as error:
            if error.code in (401, 403):
                raise ErrorOfertas("API.SH rechazó la clave o los permisos del servicio.") from None
            if error.code in (402, 429):
                raise ErrorOfertas("API.SH ha alcanzado la cuota o el límite de la cuenta. No se reintenta ni se contrata saldo.") from None
            raise ErrorConsultaOfertas("API.SH no pudo comprobar esta ruta. No demuestra falta de transporte.") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise ErrorConsultaOfertas("No se pudo leer la consulta de API.SH. Inténtalo más tarde.") from None
        if not isinstance(datos, dict) or datos.get("success") is False:
            raise ErrorConsultaOfertas("API.SH devolvió una respuesta no utilizable.")
        self.cache[consulta] = datos
        return datos

    def ciudad(self, codigo):
        from src.seleccion_viaje import CIUDADES
        paises = {**dict.fromkeys(CIUDADES_ESPANA, "ES"), "OPO": "PT", "LIS": "PT",
                  "FCO": "IT", "CDG": "FR", "AMS": "NL", "BRU": "BE", "BER": "DE",
                  "PRG": "CZ", "VIE": "AT", "BUD": "HU", "ATH": "GR", "CPH": "DK", "DUB": "IE"}
        nombre = "Oviedo" if codigo == "OVD" else CIUDADES[codigo].split(",")[0]
        datos = self.pedir("places", {"q": nombre, "locale": "es", "type": "location"})
        for lugar in datos.get("places", []):
            if (isinstance(lugar, dict) and lugar.get("type") == "location"
                    and lugar.get("country_code") == paises[codigo]
                    and isinstance(lugar.get("name"), str)
                    and texto_normalizado(lugar.get("name", "")) == texto_normalizado(nombre)
                    and type(lugar.get("id")) is int):
                return lugar["id"]
        raise ErrorConsultaOfertas(f"API.SH no pudo identificar de forma inequívoca la ciudad {nombre}.")

    def consultar(self, parametros):
        medio = parametros["medio"]
        if medio not in ("tren", "autobus"):
            raise ErrorOfertas("El proveedor terrestre solo admite tren y autobús.")
        es_vuelta = parametros.get("sentido") == "vuelta"
        a, b = parametros["departure_id"], parametros["arrival_id"]
        if es_vuelta:
            a, b = b, a
        origen, destino = self.ciudad(a), self.ciudad(b)
        fecha = parametros["return_date" if es_vuelta else "outbound_date"]
        modo = "train" if medio == "tren" else "bus"
        datos = self.pedir("search", {"from": origen, "to": destino, "date": fecha,
                           "adults": parametros["adults"], "currency": "EUR", "modes": modo,
                           "max_stops": 0, "sort": "price", "limit": 20, "locale": "es", "fresh": 1})
        edades = datos.get("passenger_ages")
        ciudades = datos.get("from"), datos.get("to")
        if (datos.get("date") != fecha or datos.get("currency") != "EUR"
                or not isinstance(edades, list) or len(edades) != parametros["adults"]
                or not all(type(e) is int and e >= 18 for e in edades)
                or not all(isinstance(c, dict) for c in ciudades)
                or ciudades[0].get("id") != origen or ciudades[1].get("id") != destino
                or not isinstance(datos.get("trips"), list)):
            raise ErrorConsultaOfertas("API.SH no confirmó fechas, ciudades, moneda o adultos del encargo.")
        trayectos = []
        for viaje in datos.get("trips", []):
            try:
                segmentos = viaje["segments"]
                if (viaje.get("mode") != modo or viaje.get("currency") != "EUR"
                        or viaje.get("status") != "available" or viaje.get("bookable") is not True
                        or type(viaje.get("stops")) is not int or viaje["stops"] != 0
                        or not isinstance(segmentos, list) or len(segmentos) != 1
                        or any(viaje.get(c) for c in ("nearby_departure", "nearby_arrival", "airport_transfer"))
                        or not importe_valido(viaje.get("price"))):
                    continue
                plazas = viaje.get("tickets_left")
                if type(plazas) is int and plazas < parametros["adults"]:
                    continue
                segmento = segmentos[0]
                inicio, fin = datetime.fromisoformat(segmento["departure"]), datetime.fromisoformat(segmento["arrival"])
                if (segmento["mode"] != modo or inicio.date().isoformat() != fecha
                        or fin.date().isoformat() != fecha or inicio >= fin or not segmento.get("operator")
                        or not segmento["from"].get("name") or not segmento["to"].get("name")):
                    continue
                if (segmento["from"].get("city_id", origen) != origen
                        or segmento["to"].get("city_id", destino) != destino):
                    continue
                tramo = {"medio": medio, "operador": segmento["operator"],
                         "departure_station": {"id": a, "name": segmento["from"]["name"], "time": inicio.isoformat()},
                         "arrival_station": {"id": b, "name": segmento["to"]["name"], "time": fin.isoformat()},
                         "enlace_consulta": enlace_omio(datos.get("url")), "fuente": "API.SH / Omio"}
                # No multiplicamos una tarifa por los viajeros: se conserva el
                # precio devuelto para la consulta cuyos adultos se comprobaron.
                trayectos.append({"precio_consulta": viaje["price"], "tramos": [tramo]})
            except (KeyError, TypeError, ValueError, IndexError, AttributeError):
                continue
        return {"consulta_por_trayecto": True, "trayectos": trayectos}
