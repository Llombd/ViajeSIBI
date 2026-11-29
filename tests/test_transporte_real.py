"""Contrato de API.SH con respuestas controladas, sin claves ni peticiones reales."""
from copy import deepcopy
from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from src.ofertas_reales import ErrorConsultaOfertas, ErrorOfertas
from src.transporte import consultar_terrestre
from src.transporte_real import ClienteTransporteReal

RUTA = dict(departure_id="LEN", arrival_id="MAD", outbound_date="2027-03-02",
            return_date="2027-03-05", adults=2)


def respuesta_busqueda(origen=1, destino=2, fecha="2027-03-02", precio=50):
    return {"from": {"id": origen}, "to": {"id": destino}, "date": fecha, "currency": "EUR",
            "passenger_ages": [30, 30], "url": "https://www.omio.com/app/search-frontend/results/prueba/train",
            "trips": [{"mode": "train", "currency": "EUR", "status": "available", "bookable": True,
                       "stops": 0, "price": precio, "tickets_left": 5,
                       "segments": [{"mode": "train", "operator": "Operador de prueba",
                                     "departure": fecha + "T09:00:00+01:00", "arrival": fecha + "T12:00:00+01:00",
                                     "from": {"name": "Estación de salida", "city_id": origen},
                                     "to": {"name": "Estación de llegada", "city_id": destino}}]}]}


class TestTransporteReal(TestCase):
    def cliente(self, transformacion=None, maximo=12):
        peticiones = []

        def abrir(peticion, timeout):
            peticiones.append(peticion)
            consulta = parse_qs(urlsplit(peticion.full_url).query)
            if "places?" in peticion.full_url:
                nombre = consulta["q"][0]
                datos = {"places": [{"id": 1 if nombre == "León" else 2,
                         "name": nombre, "country_code": "ES", "type": "location"}]}
            else:
                a, b = int(consulta["from"][0]), int(consulta["to"][0])
                datos = respuesta_busqueda(a, b, consulta["date"][0], 50 if a == 1 else 60)
                if transformacion:
                    datos = transformacion(datos)
            return BytesIO(json.dumps(datos).encode())

        parche = patch("src.transporte_real.urlopen", side_effect=abrir)
        parche.start()
        self.addCleanup(parche.stop)
        return ClienteTransporteReal("clave-solo-de-prueba", max_consultas=maximo), peticiones

    def test_consulta_ida_y_vuelta_del_grupo_sin_multiplicar_el_precio(self):
        cliente, peticiones = self.cliente()
        opciones = consultar_terrestre(cliente.consultar, RUTA, "tren")
        self.assertEqual(opciones[0][0], 110)
        self.assertEqual(opciones[0][1][0]["arrival_station"]["id"], "MAD")
        self.assertEqual(opciones[0][2][0]["arrival_station"]["id"], "LEN")
        self.assertEqual(len(peticiones), 4)  # Dos ciudades y dos trayectos.
        for peticion in peticiones:
            self.assertNotIn("clave-solo-de-prueba", peticion.full_url)
            self.assertEqual(peticion.get_header("X-api-key"), "clave-solo-de-prueba")
        consultar_terrestre(cliente.consultar, RUTA, "tren")
        self.assertEqual(len(peticiones), 4)

    def test_no_usa_respuestas_de_otra_fecha_moneda_grupo_o_ciudad(self):
        for campo, valor in (("date", "2027-03-03"), ("currency", "USD"),
                             ("passenger_ages", [30]), ("from", {"id": 99})):
            with self.subTest(campo=campo):
                cliente, _ = self.cliente(lambda d: {**d, campo: valor})
                with self.assertRaises(ErrorConsultaOfertas):
                    consultar_terrestre(cliente.consultar, RUTA, "tren")

    def test_rechaza_precios_invalidos_transbordos_o_falta_de_plazas(self):
        for campo, valor in (("price", -1), ("price", float("nan")), ("price", True),
                             ("stops", 1), ("tickets_left", 1), ("bookable", False),
                             ("mode", "flight"), ("nearby_departure", True)):
            with self.subTest(campo=campo):
                def cambiar(datos):
                    datos["trips"][0][campo] = valor
                    return datos
                cliente, _ = self.cliente(cambiar)
                self.assertEqual(consultar_terrestre(cliente.consultar, RUTA, "tren"), [])

    def test_sin_regreso_no_inventa_un_precio_de_ida_y_vuelta(self):
        def sin_vuelta(datos):
            if datos["date"] == RUTA["return_date"]:
                datos["trips"] = []
            return datos
        cliente, _ = self.cliente(sin_vuelta)
        self.assertEqual(consultar_terrestre(cliente.consultar, RUTA, "tren"), [])

    def test_no_acepta_llegada_en_otro_dia(self):
        def nocturno(datos):
            datos["trips"][0]["segments"][0]["arrival"] = "2027-03-03T05:00:00+01:00"
            return datos
        cliente, _ = self.cliente(nocturno)
        self.assertEqual(consultar_terrestre(cliente.consultar, RUTA, "tren"), [])

    def test_limite_de_peticiones_incluye_busqueda_de_ciudades(self):
        cliente, peticiones = self.cliente(maximo=3)
        with self.assertRaises(ErrorConsultaOfertas):
            consultar_terrestre(cliente.consultar, RUTA, "tren")
        self.assertEqual(len(peticiones), 3)

    def test_error_del_proveedor_no_expone_clave_ni_respuesta(self):
        for codigo in (401, 402, 429, 502):
            with self.subTest(codigo=codigo):
                error = HTTPError("https://api.api.sh/", codigo, "clave-solo-de-prueba", {}, BytesIO(b"clave-solo-de-prueba"))
                with patch("src.transporte_real.urlopen", side_effect=error):
                    with self.assertRaises(ErrorOfertas) as captura:
                        ClienteTransporteReal("clave-solo-de-prueba").pedir("places", {"q": "León"})
                    self.assertNotIn("clave-solo-de-prueba", str(captura.exception))

    def test_no_confunde_leon_con_ciudad_del_mismo_nombre_en_otro_pais(self):
        datos = {"places": [{"id": 999, "name": "León", "country_code": "MX", "type": "location"}]}
        with patch("src.transporte_real.urlopen", return_value=BytesIO(json.dumps(datos).encode())):
            with self.assertRaises(ErrorConsultaOfertas):
                ClienteTransporteReal("clave-solo-de-prueba").ciudad("LEN")
