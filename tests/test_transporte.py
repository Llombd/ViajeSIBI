"""Transporte multimodal con ofertas controladas, sin Ollama ni API externa."""
from copy import deepcopy
from datetime import date
import json
from unittest import TestCase
from unittest.mock import Mock, patch

from src.demo_ofertas import consultar_catalogo_ficticio
from src.equipo_viaje import EquipoViaje
from src.ofertas_reales import ErrorOfertas, buscar_planes, consultar_serpapi
from src.transporte import consultar_terrestre, validar_medios


RUTA = dict(departure_id="LEN", arrival_id="MAD", outbound_date="2027-03-02",
            return_date="2027-03-05", adults=2, currency="EUR")


class TestTransporte(TestCase):
    def test_tren_y_autobus_tienen_ida_vuelta_y_coste_del_grupo(self):
        for medio in ("tren", "autobus"):
            with self.subTest(medio=medio):
                opciones = consultar_terrestre(consultar_catalogo_ficticio, RUTA, medio)
                self.assertTrue(opciones)
                coste, ida, vuelta, enlace = opciones[0]
                self.assertGreater(coste, 0)
                self.assertEqual(ida[0]["medio"], medio)
                self.assertEqual(vuelta[0]["arrival_station"]["id"], "LEN")
                self.assertIsNone(enlace)
                una_persona = consultar_terrestre(consultar_catalogo_ficticio, {**RUTA, "adults": 1}, medio)
                self.assertEqual(coste, 2 * una_persona[0][0])

    def test_simulacion_no_inventa_cobertura_internacional_o_ruta_al_mismo_origen(self):
        for destino in ("CDG", "LEN"):
            self.assertEqual(consultar_terrestre(consultar_catalogo_ficticio,
                             {**RUTA, "arrival_id": destino}, "tren"), [])

    def test_rechaza_importes_incompletos_o_de_otro_grupo_y_otro_medio(self):
        original = consultar_catalogo_ficticio({**RUTA, "engine": "transporte_terrestre", "medio": "tren"})
        for campo, valor in (("total_grupo", -1), ("total_grupo", float("nan")),
                             ("total_grupo", True), ("moneda", "USD"), ("viajeros", 1),
                             ("viajeros", True), ("medio", "autobus"), ("ida_vuelta", False)):
            with self.subTest(campo=campo, valor=valor):
                datos = deepcopy(original)
                datos["ofertas"][0][campo] = valor
                self.assertEqual(consultar_terrestre(lambda _: datos, RUTA, "tren"), [])

    def test_rechaza_ruta_fechas_o_horarios_distintos(self):
        original = consultar_catalogo_ficticio({**RUTA, "engine": "transporte_terrestre", "medio": "tren"})
        for tramo, estacion, campo, valor in (
            ("ida", "departure_station", "id", "BCN"),
            ("vuelta", "arrival_station", "id", "BCN"),
            ("ida", "arrival_station", "time", "2027-03-03T12:00"),
            ("ida", "arrival_station", "time", "2027-03-02T08:00"),
            ("vuelta", "departure_station", "time", "2027-03-06T09:00"),
        ):
            with self.subTest(tramo=tramo, campo=campo, valor=valor):
                datos = deepcopy(original)
                datos["ofertas"][0][tramo][0][estacion][campo] = valor
                self.assertEqual(consultar_terrestre(lambda _: datos, RUTA, "tren"), [])

    def test_rechaza_medios_vacios_o_desconocidos(self):
        for medios in ((), ("coche",)):
            with self.assertRaises(ValueError):
                validar_medios(medios)

    def test_no_envia_motor_ficticio_a_serpapi(self):
        with patch("src.ofertas_reales.urlopen") as abrir:
            with self.assertRaises(ErrorOfertas):
                consultar_serpapi("no-es-una-clave", {"engine": "transporte_terrestre"})
            abrir.assert_not_called()

    def test_compara_todos_los_medios_con_la_misma_estancia(self):
        consultas = []

        def proveedor(parametros):
            consultas.append(parametros)
            return consultar_catalogo_ficticio(parametros)

        planes, _ = buscar_planes(proveedor, "LEN", "MAD", "Madrid", date(2027, 3, 2),
                                  date(2027, 3, 5), 2, 1500, medios=("avion", "tren", "autobus"))
        self.assertTrue(planes)
        self.assertEqual(planes[0]["medio_transporte"], "autobus")
        self.assertEqual([p["total"] for p in planes], sorted(p["total"] for p in planes))
        self.assertEqual(sum(p["engine"] == "google_hotels" for p in consultas), 1)
        for plan in planes:
            self.assertEqual(plan["total"], plan["vuelo"] + plan["alojamiento"])

    def test_equipo_revisa_autobus_si_el_vuelo_supera_el_maximo(self):
        decisiones = iter(["destino", "MAD:0", "transporte", "2",
                           "transporte", "autobus", "alojamiento", "3", "terminar"])
        cliente = Mock()

        def modelo(mensajes, formato):
            accion = next(decisiones)
            self.assertIn(accion, formato["properties"]["accion"]["enum"])
            return json.dumps({"accion": accion})

        cliente.consultar_json.side_effect = modelo
        consultas = []

        def proveedor(parametros):
            consultas.append(parametros)
            datos = consultar_catalogo_ficticio(parametros)
            if "departure_token" in parametros:
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = 900
            elif parametros["engine"] == "transporte_terrestre":
                datos["ofertas"][0]["total_grupo"] = 100
            elif parametros["engine"] == "google_hotels":
                return {"properties": [{"name": "Hotel ficticio", "total_rate": {"extracted_after_taxes_fees": 200}}]}
            return datos

        equipo = EquipoViaje(cliente, proveedor, medios=("avion", "autobus"))
        planes, traza, _ = equipo.planificar("LEN", [(date(2027, 3, 2), date(2027, 3, 5))],
                                           "cultura", 2, 400, objetivo=1)
        self.assertEqual(planes[0]["total"], 300)
        self.assertEqual(planes[0]["medio_transporte"], "autobus")
        self.assertEqual(sum(p["engine"] == "google_hotels" for p in consultas), 1)
        self.assertTrue(any("Autobús" in paso for paso in traza))

    def test_equipo_solo_tren_no_consulta_avion_ni_autobus(self):
        decisiones = iter(["destino", "MAD:0", "transporte", "tren", "alojamiento", "3", "terminar"])
        cliente = Mock()
        cliente.consultar_json.side_effect = lambda *_: json.dumps({"accion": next(decisiones)})
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        equipo = EquipoViaje(cliente, proveedor, medios=("tren",))
        planes, _, _ = equipo.planificar("LEN", [(date(2027, 3, 2), date(2027, 3, 5))], "", 2, 2000, objetivo=1)
        self.assertTrue(planes)
        self.assertEqual(planes[0]["medio_transporte"], "tren")
        self.assertEqual([c.args[0]["engine"] for c in proveedor.call_args_list],
                         ["transporte_terrestre", "google_hotels"])

    def test_respuestas_parciales_por_trayecto_no_rompen_la_busqueda(self):
        for datos in ({"consulta_por_trayecto":True,"trayectos":[None,{},3]},
                      {"consulta_por_trayecto":True,"trayectos":"incorrecto"}):
            proveedor=Mock(return_value=datos)
            self.assertEqual(consultar_terrestre(proveedor,RUTA,"tren"),[])
            self.assertEqual(proveedor.call_count,1)

    def test_regreso_invalido_no_inventa_una_ida_y_vuelta(self):
        ida={"consulta_por_trayecto":True,"trayectos":[{"precio_consulta":20,"tramos":[{}]}]}
        for regreso in (None, [], {"trayectos":[None,{}, {"precio_consulta":20}]}):
            proveedor=Mock(side_effect=[ida,regreso])
            self.assertEqual(consultar_terrestre(proveedor,RUTA,"tren"),[])
