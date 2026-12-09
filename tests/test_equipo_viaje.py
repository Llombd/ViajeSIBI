"""Colaboración con modelos y herramientas controlados, sin cuota de SerpApi."""
from datetime import date
import json
import unittest
from unittest.mock import Mock

from src.demo_ofertas import consultar_catalogo_ficticio
from src.equipo_viaje import EquipoViaje


def modelo_equipo(mensajes, formato):
    acciones = formato["properties"]["accion"]["enum"]
    rol = mensajes[0]["content"]
    if "agente de Destinos" in rol:
        accion = next((a for a in acciones if a.startswith("OPO:")), acciones[0])
    elif "agente de Coordinación" in rol:
        accion = next((a for a in ("transporte", "alojamiento", "destino") if a in acciones), "terminar")
    else:
        accion = "terminar" if "terminar" in acciones else acciones[0]
    return json.dumps({"accion": accion})


class TestEquipoViaje(unittest.TestCase):
    def test_fallo_del_modelo_conserva_viaje_ya_comprobado(self):
        from src.agent import ErrorOllama
        cliente = Mock()
        def modelo(mensajes, formato):
            if cliente.consultar_json.call_count > 6:
                raise ErrorOllama("El modelo no respondió.")
            return modelo_equipo(mensajes, formato)
        cliente.consultar_json.side_effect = modelo
        planes, traza, _ = EquipoViaje(cliente, consultar_catalogo_ficticio).planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 2000)
        self.assertTrue(planes)
        self.assertEqual(planes[0]["total"], planes[0]["vuelo"] + planes[0]["alojamiento"])
        self.assertTrue(any("resultados parciales" in paso for paso in traza))

    def test_json_no_objeto_o_accion_no_texto_cierra_sin_excepcion(self):
        for texto in ('null', '[]', '42', '{"accion": []}', '{"accion": {}}'):
            with self.subTest(texto=texto):
                cliente = Mock()
                cliente.consultar_json.return_value = texto
                proveedor = Mock()
                planes, traza, _ = EquipoViaje(cliente, proveedor).planificar(
                    "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800)
                self.assertEqual(planes, [])
                proveedor.assert_not_called()
                self.assertTrue(any("inválida" in paso for paso in traza))

    def test_reserva_ultima_consulta_para_completar_estancia(self):
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        planes, _, _ = EquipoViaje(cliente, proveedor, max_consultas=3).planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 2000)
        self.assertTrue(planes)
        self.assertEqual(proveedor.call_count, 3)
        self.assertEqual(proveedor.call_args_list[-1].args[0]["engine"], "google_hotels")

    def test_compara_dos_regresos_antes_de_elegir_el_menor_total(self):
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        planes, _, _ = EquipoViaje(cliente, proveedor, max_consultas=4).planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 2000)
        regresos = [c.args[0] for c in proveedor.call_args_list if "departure_token" in c.args[0]]
        self.assertEqual(len(regresos), 2)
        precios = [v["price"] for p in regresos for v in consultar_catalogo_ficticio(p)["best_flights"]]
        self.assertEqual(planes[0]["vuelo"], min(precios))

    def test_limite_turnos_explicita_busqueda_incompleta(self):
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        planes, traza, _ = EquipoViaje(cliente, consultar_catalogo_ficticio, max_turnos=1).planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800)
        self.assertEqual(planes, [])
        self.assertTrue(any("límite de turnos" in paso for paso in traza))

    def test_cuatro_roles_consultan_ofertas_y_comparten_costes(self):
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        equipo = EquipoViaje(cliente, consultar_catalogo_ficticio)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "cultura", 2, 2000, objetivo=1,
        )
        self.assertTrue(planes)
        self.assertEqual(planes[0]["total"], planes[0]["vuelo"] + planes[0]["alojamiento"])
        roles = {llamada.args[0][0]["content"].split(".")[0] for llamada in cliente.consultar_json.call_args_list}
        self.assertEqual(len(roles), 4)
        self.assertTrue(any("Alojamiento → Coordinación" in paso for paso in traza))
        self.assertLessEqual(equipo.consultas, 12)

    def test_recupera_viaje_al_cambiar_destino_por_alojamiento_caro(self):
        decisiones = iter([
            "destino", "OPO:0", "transporte", "2",
            "alojamiento", "3", "destino", "LIS:0",
            "transporte", "2", "alojamiento", "3", "terminar",
        ])
        cliente = Mock()

        def modelo(mensajes, formato):
            accion = next(decisiones)
            self.assertIn(accion, formato["properties"]["accion"]["enum"])
            if accion == "destino" and '"total": 900' in mensajes[-1]["content"]:
                self.assertNotIn("terminar", formato["properties"]["accion"]["enum"])
            return json.dumps({"accion": accion})

        cliente.consultar_json.side_effect = modelo

        def ofertas(parametros):
            datos = consultar_catalogo_ficticio(parametros)
            if parametros["engine"] == "google_hotels":
                coste = 700 if parametros["q"].startswith("Oporto") else 300
                return {"properties": [{"name": "Estancia", "total_rate": {"extracted_after_taxes_fees": coste}}]}
            if "departure_token" in parametros:
                coste = 200 if parametros["arrival_id"] == "OPO" else 350
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = coste
            return datos

        equipo = EquipoViaje(cliente, ofertas)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "cultura", 2, 800, objetivo=1,
        )
        self.assertEqual([p["total"] for p in planes], [650, 900])
        informe_hotel = next(i for i, paso in enumerate(traza) if paso.startswith("[Alojamiento → Coordinación]") and "700.00 €" in paso)
        exceso = next(i for i, paso in enumerate(traza) if "supera el máximo autorizado en 100.00 €" in paso)
        cambio = next(i for i, paso in enumerate(traza) if paso.startswith("[Destinos] Lisboa"))
        recuperacion = next(i for i, paso in enumerate(traza) if "estancia 300.00 € = 650.00 €" in paso)
        self.assertLess(informe_hotel, exceso)
        self.assertLess(exceso, cambio)
        self.assertLess(cambio, recuperacion)
        memoria_destinos = equipo.destinos.historial[-2]["content"]
        self.assertIn('"alojamiento_minimo": 700', memoria_destinos)
        self.assertIn('"total": 900', memoria_destinos)

    def test_tope_de_transporte_replantea_aunque_el_hotel_sea_barato(self):
        acciones = iter(("destino", "OPO:0", "alojamiento", "3", "transporte", "2",
                         "destino", "LIS:0", "transporte", "2", "alojamiento", "3", "terminar"))
        cliente = Mock()

        def decidir(mensajes, formato):
            accion = next(acciones)
            self.assertIn(accion, formato["properties"]["accion"]["enum"])
            if accion == "LIS:0":
                informe = json.loads(mensajes[-1]["content"])["informe"]["informes"][0]
                self.assertEqual(informe["alojamiento_minimo"], 100)
                self.assertEqual(informe["vuelo_minimo"], 500)
                self.assertEqual(informe["diagnostico"]["estado"], "transporte_supera_tope")
            return json.dumps({"accion": accion})

        def ofertas(parametros):
            datos = consultar_catalogo_ficticio(parametros)
            if parametros["engine"] == "google_hotels":
                precio = 100 if parametros["q"].startswith("Oporto") else 250
                return {"properties": [{"name": "Estancia", "total_rate": {"extracted_after_taxes_fees": precio}}]}
            if "departure_token" in parametros:
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = 500 if parametros["arrival_id"] == "OPO" else 300
            return datos

        cliente.consultar_json.side_effect = decidir
        equipo = EquipoViaje(cliente, ofertas)
        planes, _, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800,
            objetivo=1, max_transporte=300, max_alojamiento=250,
        )
        self.assertEqual([(p["aeropuerto"], p["total"]) for p in planes], [("LIS", 550)])

    def test_buscar_ahorro_sigue_comparando_despues_del_primer_viaje_valido(self):
        acciones = iter(("destino", "OPO:0", "transporte", "2", "alojamiento", "3",
                         "destino", "LIS:0", "transporte", "2", "alojamiento", "3"))
        cliente = Mock()

        def decidir(mensajes, formato):
            accion = next(acciones)
            self.assertIn(accion, formato["properties"]["accion"]["enum"])
            self.assertNotIn("terminar", formato["properties"]["accion"]["enum"])
            return json.dumps({"accion": accion})

        def ofertas(parametros):
            if parametros["engine"] == "google_hotels":
                precio = 300 if parametros["q"].startswith("Oporto") else 100
                return {"properties": [{"name": "Estancia", "total_rate": {"extracted_after_taxes_fees": precio}}]}
            datos = consultar_catalogo_ficticio(parametros)
            if "departure_token" in parametros:
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = 250 if parametros["arrival_id"] == "OPO" else 300
            return datos

        cliente.consultar_json.side_effect = decidir
        equipo = EquipoViaje(cliente, ofertas, max_consultas=8)
        planes, _, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800, objetivo=1,
            buscar_ahorro=True,
        )
        self.assertEqual([(p["aeropuerto"], p["total"]) for p in planes], [("LIS", 400), ("OPO", 550)])

    def test_accion_invalida_cierra_sin_ejecutar_herramientas(self):
        cliente = Mock()
        cliente.consultar_json.return_value = '{"accion":"inventada"}'
        proveedor = Mock()
        planes, traza, _ = EquipoViaje(cliente, proveedor).planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800,
        )
        self.assertEqual(planes, [])
        proveedor.assert_not_called()
        self.assertTrue(any("inválida" in p for p in traza))

    def test_tope_global_de_consultas_se_respeta_sin_inventar_precios(self):
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        equipo = EquipoViaje(cliente, proveedor, max_consultas=2)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800,
        )
        self.assertLessEqual(proveedor.call_count, 2)
        self.assertEqual(planes, [])
        self.assertTrue(any("consultas de datos" in paso for paso in traza))

    def test_revisa_estancia_del_mismo_destino_y_conserva_vuelo(self):
        decisiones = iter([
            "destino", "OPO:0", "transporte", "2",
            "alojamiento", "8", "alojamiento", "3", "terminar",
        ])
        cliente = Mock()
        cliente.consultar_json.side_effect = lambda mensajes, formato: json.dumps({"accion": next(decisiones)})
        consultas = []

        def proveedor(parametros):
            consultas.append(parametros)
            datos = consultar_catalogo_ficticio(parametros)
            if parametros["engine"] == "google_hotels":
                importe = 700 if parametros["sort_by"] == 8 else 300
                return {"properties": [{"name": "Hotel comprobado",
                                       "total_rate": {"extracted_after_taxes_fees": importe}}]}
            if "departure_token" in parametros:
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = 200
            return datos

        equipo = EquipoViaje(cliente, proveedor)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 800, objetivo=1,
        )
        self.assertEqual([p["total"] for p in planes], [500])
        self.assertEqual([p["sort_by"] for p in consultas if p["engine"] == "google_hotels"], [8, 3])
        self.assertEqual(sum(p["engine"] == "google_flights" for p in consultas), 3)
        self.assertTrue(any("Revisar otras estancias" in paso for paso in traza))

    def test_revisa_vuelos_del_mismo_destino_y_conserva_estancia(self):
        decisiones = iter([
            "destino", "OPO:0", "transporte", "5",
            "alojamiento", "3", "transporte", "2", "terminar",
        ])
        cliente = Mock()
        cliente.consultar_json.side_effect = lambda mensajes, formato: json.dumps({"accion": next(decisiones)})
        consultas = []

        def proveedor(parametros):
            consultas.append(parametros)
            datos = consultar_catalogo_ficticio(parametros)
            if parametros["engine"] == "google_hotels":
                return {"properties": [{"name": "Hotel comprobado",
                                       "total_rate": {"extracted_after_taxes_fees": 400}}]}
            if "departure_token" in parametros:
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = 400 if parametros["sort_by"] == 5 else 250
            return datos

        equipo = EquipoViaje(cliente, proveedor)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 750, objetivo=1,
        )
        self.assertEqual([p["total"] for p in planes], [650])
        self.assertEqual(sum(p["engine"] == "google_hotels" for p in consultas), 1)
        self.assertTrue(any("Revisar transporte" in paso for paso in traza))

    def test_repite_destino_en_otras_fechas_permitidas(self):
        decisiones = iter([
            "destino", "OPO:0", "transporte", "2",
            "alojamiento", "3", "destino", "OPO:1",
            "transporte", "2", "alojamiento", "3", "terminar",
        ])
        cliente = Mock()
        cliente.consultar_json.side_effect = lambda mensajes, formato: json.dumps({"accion": next(decisiones)})

        def proveedor(parametros):
            datos = consultar_catalogo_ficticio(parametros)
            if parametros["engine"] == "google_hotels":
                importe = 700 if parametros["check_in_date"] == "2027-02-01" else 300
                return {"properties": [{"name": "Hotel comprobado",
                                       "total_rate": {"extracted_after_taxes_fees": importe}}]}
            if "departure_token" in parametros:
                for vuelo in datos["best_flights"]:
                    vuelo["price"] = 200
            return datos

        equipo = EquipoViaje(cliente, proveedor)
        planes, _, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4)),
                    (date(2027, 2, 8), date(2027, 2, 11))], "", 2, 800, objetivo=1,
        )
        self.assertEqual([p["total"] for p in planes], [500, 900])
        self.assertEqual(planes[0]["ida_fecha"], date(2027, 2, 8))
        self.assertEqual({p["aeropuerto"] for p in planes}, {"OPO"})

    def test_coordinador_puede_pedir_alojamiento_antes_de_vuelos(self):
        decisiones = iter([
            "destino", "OPO:0", "alojamiento", "3",
            "transporte", "2", "terminar",
        ])
        cliente = Mock()
        cliente.consultar_json.side_effect = lambda mensajes, formato: json.dumps({"accion": next(decisiones)})
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        planes, _, _ = EquipoViaje(cliente, proveedor).planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "", 2, 2000, objetivo=1,
        )
        self.assertTrue(planes)
        self.assertEqual(proveedor.call_args_list[0].args[0]["engine"], "google_hotels")

    def test_especialista_devuelve_resultado_antes_de_gastar_otra_consulta(self):
        cliente = Mock()
        cliente.consultar_json.return_value = '{"accion":"3"}'
        proveedor = Mock(return_value={"properties": [
            {"name": "Hotel", "total_rate": {"extracted_after_taxes_fees": 250}},
        ]})
        equipo = EquipoViaje(cliente, proveedor)
        estado = {"alojamientos": [], "ordenes_estancias": {"3": "Precio", "8": "Valoración"}}
        ofertas = equipo.buscar_estancias({"engine": "google_hotels"}, {}, 300, estado)
        self.assertEqual(len(ofertas), 1)
        self.assertEqual(proveedor.call_count, 1)
        self.assertEqual(cliente.consultar_json.call_count, 1)
        self.assertEqual(estado["ordenes_estancias"], {"8": "Valoración"})

    def test_experiencia_validada_prioriza_candidatos_sin_usar_precios_antiguos(self):
        llamadas = []

        def modelo(mensajes, formato):
            acciones = formato["properties"]["accion"]["enum"]
            llamadas.append(mensajes)
            return json.dumps({"accion": acciones[0]})

        cliente = Mock()
        cliente.consultar_json.side_effect = modelo
        equipo = EquipoViaje(cliente, consultar_catalogo_ficticio)
        equipo.planificar(
            "VLC", [(date(2027, 3, 2), date(2027, 3, 5))], "cultura", 2, 800,
            experiencia=[{"aeropuerto": "BCN", "media_historica": 1}],
        )
        self.assertTrue(any("[Destinos] Barcelona" in paso for paso in equipo.registro))
        self.assertGreater(equipo.consultas, 0)
        self.assertTrue(all(" = 1.00 €" not in paso for paso in equipo.registro))

    def test_progreso_se_emite_durante_la_consulta_y_conserva_la_traza(self):
        eventos = []
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        def proveedor(parametros):
            self.assertTrue(eventos)
            self.assertTrue(any("[Transporte]" in e or "[Alojamiento]" in e for e in eventos))
            return consultar_catalogo_ficticio(parametros)
        equipo = EquipoViaje(cliente, proveedor, progreso=eventos.append)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027, 2, 1), date(2027, 2, 4))], "cultura", 2, 2000, objetivo=1)
        self.assertTrue(planes)
        self.assertTrue(all(paso in eventos for paso in traza))
        self.assertTrue(any("Coste comprobado" in e for e in eventos))
        self.assertTrue(any("Revisando los datos" in e for e in eventos))

    def test_presupuesto_de_decisiones_configurable_se_respeta_antes_de_consultar(self):
        cliente = Mock()
        cliente.consultar_json.side_effect = modelo_equipo
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        equipo = EquipoViaje(cliente, proveedor, max_decisiones=2)
        planes, traza, _ = equipo.planificar(
            "VLC", [(date(2027,3,2), date(2027,3,5))], "cultura", 2, 800)
        self.assertEqual(cliente.consultar_json.call_count, 2)
        proveedor.assert_not_called()
        self.assertEqual(planes, [])
        self.assertTrue(any("límite" in t for t in traza))

    def test_alternativas_comparten_decisiones_y_turnos_y_conservan_resultados(self):
        from unittest.mock import patch
        from src.seleccion_viaje import planificar_con_alternativas
        for decisiones, turnos in (([20,5],[2,2]), ([2,2],[10,4])):
            instancias = []
            def crear(*args, **kwargs):
                indice = len(instancias)
                e = Mock(consultas=1, llamadas_modelo=decisiones[indice], turnos=turnos[indice])
                e.planificar.return_value = ([dict(total=900, impuestos_confirmados=True)], [], 900)
                instancias.append(e)
                return e
            with patch("src.equipo_viaje.EquipoViaje", side_effect=crear) as fabrica:
                planes, traza, _ = planificar_con_alternativas(
                    Mock(), Mock(), "LEN", [(date(2027,3,2),date(2027,3,5))],
                    "cultura, playa", 2, 500, equipo=True)
            self.assertEqual(fabrica.call_count, 2)
            self.assertEqual(fabrica.call_args_list[1].kwargs["max_decisiones"], 25-decisiones[0])
            self.assertEqual(fabrica.call_args_list[1].kwargs["max_turnos"], 14-turnos[0])
            self.assertEqual(len(planes),2)
            self.assertTrue(any("límite global" in t for t in traza))
