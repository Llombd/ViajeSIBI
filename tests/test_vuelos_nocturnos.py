"""Horarios controlados: no consume SerpApi ni necesita Ollama."""
from datetime import date
import json
import unittest
from unittest.mock import Mock

from src.equipo_viaje import EquipoViaje
from src.ofertas_reales import buscar_planes, combinar_ofertas


def tramo(salida, llegada):
    return {"departure_airport": {"time": salida}, "arrival_airport": {"time": llegada}}


def proveedor_nocturno(llegadas=("2027-02-02 08:00",), regreso="2027-02-05 08:00", casa="2027-02-06 07:00"):
    def consultar(p):
        if p["engine"] == "google_hotels":
            noches = (date.fromisoformat(p["check_out_date"]) - date.fromisoformat(p["check_in_date"])).days
            return {"properties": [{"name": "Hotel " + p["check_in_date"],
                                    "total_rate": {"extracted_after_taxes_fees": noches * 100}}]}
        if "departure_token" not in p:
            return {"best_flights": [
                {"departure_token": str(i), "flights": [tramo("2027-02-01 23:00", llegada)]}
                for i, llegada in enumerate(llegadas)
            ]}
        return {"best_flights": [{"price": 200, "flights": [tramo(regreso, casa)]}]}
    return Mock(side_effect=consultar)


class TestVuelosNocturnos(unittest.TestCase):
    def buscar(self, consultar):
        return buscar_planes(consultar, "MAD", "NRT", "Tokio", date(2027, 2, 1), date(2027, 2, 5), 2, 2000)[0]

    def test_llegada_dia_siguiente_ajusta_hotel_y_coste(self):
        proveedor = proveedor_nocturno()
        planes = self.buscar(proveedor)
        self.assertEqual(planes[0]["total"], 500)
        self.assertEqual(planes[0]["noches_alojamiento"], 3)
        hotel = proveedor.call_args.args[0]
        self.assertEqual((hotel["check_in_date"], hotel["check_out_date"]), ("2027-02-02", "2027-02-05"))
        self.assertEqual(planes[0]["vuelta"][-1]["arrival_airport"]["time"], "2027-02-06 07:00")

    def test_llegadas_distintas_no_mezclan_tarifas(self):
        proveedor = proveedor_nocturno(("2027-02-01 23:45", "2027-02-02 08:00"))
        planes = self.buscar(proveedor)
        self.assertEqual(len(planes), 2)
        self.assertEqual({(p["estancia_entrada"], p["total"]) for p in planes},
                         {("2027-02-01", 600), ("2027-02-02", 500)})
        self.assertEqual(sum(c.args[0]["engine"] == "google_hotels" for c in proveedor.call_args_list), 2)

    def test_misma_estancia_reutiliza_una_sola_consulta_hotel(self):
        proveedor = proveedor_nocturno(("2027-02-02 08:00", "2027-02-02 20:00"))
        self.assertEqual(len(self.buscar(proveedor)), 2)
        self.assertEqual(sum(c.args[0]["engine"] == "google_hotels" for c in proveedor.call_args_list), 1)

    def test_cambio_fecha_local_al_dia_anterior(self):
        planes = self.buscar(proveedor_nocturno(("2027-01-31 23:00",)))
        self.assertEqual(planes[0]["estancia_entrada"], "2027-01-31")
        self.assertEqual(planes[0]["noches_alojamiento"], 5)

    def test_sin_noches_o_llegada_posterior_a_vuelta_no_consulta_hotel(self):
        for llegada in ("2027-02-05 07:00", "2027-02-06 07:00"):
            with self.subTest(llegada=llegada):
                proveedor = proveedor_nocturno((llegada,))
                self.assertEqual(self.buscar(proveedor), [])
                self.assertFalse(any(c.args[0]["engine"] == "google_hotels" for c in proveedor.call_args_list))

    def test_horarios_ausentes_o_fecha_de_regreso_incorrecta_se_descartan(self):
        for regreso in ("sin fecha", "2027-02-04 08:00"):
            with self.subTest(regreso=regreso):
                proveedor = proveedor_nocturno(regreso=regreso)
                self.assertEqual(self.buscar(proveedor), [])
        self.assertEqual(self.buscar(proveedor_nocturno(("sin fecha",))), [])
        self.assertEqual(self.buscar(proveedor_nocturno(casa="sin fecha")), [])

    def test_tarifa_sin_fechas_o_de_otro_periodo_no_se_combina(self):
        transporte = (200, [tramo("2027-02-01 23:00", "2027-02-02 08:00")],
                      [tramo("2027-02-05 08:00", "2027-02-06 07:00")], None)
        self.assertEqual(combinar_ofertas([transporte], [
            (50, "Sin fechas", True, 4),
            (50, "Otro periodo", True, 4, ("2027-02-01", "2027-02-05")),
        ]), [])

    def equipo(self, decisiones, proveedor, limite=12, presupuesto=2000, **topes):
        cliente = Mock()
        acciones = iter(decisiones)
        def decidir(mensajes, formato):
            accion = next(acciones)
            self.assertIn(accion, formato["properties"]["accion"]["enum"])
            return json.dumps({"accion": accion})
        cliente.consultar_json.side_effect = decidir
        equipo = EquipoViaje(cliente, proveedor, max_consultas=limite)
        planes, _, _ = equipo.planificar(
            "MAD", [(date(2027, 2, 1), date(2027, 2, 5))], "", 2, presupuesto, objetivo=1, intentos=1, **topes,
        )
        self.assertLessEqual(equipo.consultas, limite)
        return planes

    def test_equipo_ajusta_hotel_despues_de_vuelo_nocturno(self):
        planes = self.equipo(["destino", "NRT:0", "transporte", "2", "alojamiento", "3", "terminar"], proveedor_nocturno())
        self.assertEqual(planes[0]["total"], 500)
        self.assertEqual(planes[0]["noches_alojamiento"], 3)
        self.assertEqual(planes[0]["ida_fecha"], date(2027, 2, 1))
        self.assertEqual(planes[0]["vuelta_fecha"], date(2027, 2, 5))

    def test_equipo_no_reutiliza_hotel_anterior_al_conocer_llegada(self):
        planes = self.equipo(["destino", "NRT:0", "alojamiento", "3", "transporte", "2", "alojamiento", "3", "terminar"], proveedor_nocturno())
        self.assertEqual(planes[0]["total"], 500)
        self.assertEqual(planes[0]["estancia_entrada"], "2027-02-02")

    def test_hotel_fuera_de_tope_no_bloquea_un_vuelo_que_acorta_la_estancia(self):
        base = proveedor_nocturno()

        def consultar(parametros):
            datos = base(parametros)
            if parametros["engine"] == "google_hotels" and parametros["check_in_date"] == "2027-02-01":
                datos["properties"][0]["total_rate"]["extracted_after_taxes_fees"] = 700
            return datos

        planes = self.equipo(
            ["destino", "NRT:0", "alojamiento", "3", "alojamiento", "8",
             "transporte", "2", "alojamiento", "3", "terminar"],
            consultar, presupuesto=600, max_alojamiento=300,
        )
        self.assertEqual([(p["estancia_entrada"], p["alojamiento"], p["total"]) for p in planes],
                         [("2027-02-02", 300, 500)])

    def test_limite_no_presenta_hotel_de_fechas_incompatibles(self):
        planes = self.equipo(["destino", "NRT:0", "alojamiento", "3", "transporte", "2"], proveedor_nocturno(), limite=3)
        self.assertEqual(planes, [])

    def test_revisar_transporte_reabre_estancia_si_cambia_llegada(self):
        base = proveedor_nocturno()
        def consultar(p):
            resultado = base(p)
            if p["engine"] == "google_flights" and "departure_token" not in p and p["sort_by"] == 5:
                resultado["best_flights"][0]["flights"][0]["arrival_airport"]["time"] = "2027-02-01 23:45"
            return resultado
        planes = self.equipo(["destino", "NRT:0", "transporte", "5", "alojamiento", "3", "transporte", "2", "alojamiento", "3", "terminar"], consultar)
        self.assertEqual(planes[0]["total"], 500)
        self.assertEqual(planes[0]["estancia_entrada"], "2027-02-02")
        hoteles = [c.args[0] for c in base.call_args_list if c.args[0]["engine"] == "google_hotels"]
        self.assertEqual([h["check_in_date"] for h in hoteles], ["2027-02-01", "2027-02-02"])

    def test_interfaz_muestra_estancia_real_y_enlace_con_fechas_correctas(self):
        from streamlit.testing.v1 import AppTest
        plan = self.buscar(proveedor_nocturno())[0]
        plan.update(ciudad="Tokio", aeropuerto="NRT")
        codigo = (
            "from datetime import date\n"
            "from src.interfaz_ofertas import mostrar_plan\n"
            f"plan = {plan!r}\n"
            "plan.update(ida_fecha=date(2027,2,1), vuelta_fecha=date(2027,2,5))\n"
            "mostrar_plan(plan, 'MAD', 2, 2000, False)\n"
        )
        app = AppTest.from_string(codigo).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("entrada 2027-02-02" in c.value and "3 noches" in c.value for c in app.caption))
        enlace = next(b.proto.url for b in app.get("link_button") if b.label == "Comprobar alojamiento")
        from urllib.parse import parse_qs, urlsplit
        consulta = parse_qs(urlsplit(enlace).query)["q"][0]
        self.assertIn("2027-02-02 a 2027-02-05", consulta)
