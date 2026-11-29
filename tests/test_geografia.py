"""Ámbito obligatorio durante la propuesta, revisión y consulta de herramientas."""
from datetime import date
import json
from unittest import TestCase
from unittest.mock import Mock
from src.geografia import PAISES, CONTINENTES, CONTINENTE_DESTINO, destinos_del_ambito
from src.seleccion_viaje import CIUDADES, proponer_busquedas, decidir_siguiente_busqueda, explorar_ofertas, DecisionBusqueda, planificar_con_alternativas
from src.equipo_viaje import EquipoViaje
from src.agent import ErrorOllama
from src.demo_ofertas import consultar_catalogo_ficticio

FECHAS = [(date(2027, 3, 2), date(2027, 3, 5))]


class TestGeografia(TestCase):
    def test_todas_las_ciudades_tienen_pais_y_nacional_es_relativo_al_origen(self):
        self.assertEqual(set(PAISES), set(CIUDADES))
        self.assertEqual(destinos_del_ambito("LIS", "nacional"), {"OPO"})
        nacionales = destinos_del_ambito("LEN", "nacional")
        self.assertIn("MAD", nacionales)
        self.assertNotIn("OPO", nacionales)
        self.assertNotIn("LEN", nacionales)

    def test_internacional_europa_y_cobertura_terrestre(self):
        self.assertTrue(all(PAISES[c] != "ES" for c in destinos_del_ambito("LEN", "internacional")))
        self.assertTrue(destinos_del_ambito("LEN", "europa") < destinos_del_ambito("LEN"))
        self.assertTrue(destinos_del_ambito("LEN", "fuera_europa"))
        self.assertFalse(destinos_del_ambito("LEN", "internacional", ("tren",)))
        self.assertFalse(destinos_del_ambito("LIS", "nacional", ("autobus",)))
        with self.assertRaises(ValueError):destinos_del_ambito("LEN", "inventado")

    def test_modelo_no_puede_inventar_un_destino_fuera_de_la_lista(self):
        modelo = Mock()
        modelo.consultar_json.return_value = '{"busquedas":[{"aeropuerto":"OPO","fechas":0}]}'
        with self.assertRaises(ErrorOllama):
            proponer_busquedas(modelo, "LEN", FECHAS, "cultura", 2, 800, destinos_autorizados={"MAD"})
        esquema = modelo.consultar_json.call_args.args[1]
        self.assertEqual(esquema["properties"]["busquedas"]["items"]["properties"]["aeropuerto"]["enum"], ["MAD"])

    def test_equipo_no_consulta_fuera_del_ambito_aunque_el_modelo_lo_pida(self):
        modelo = Mock()
        modelo.consultar_json.side_effect = ['{"accion":"destino"}', '{"accion":"OPO:0"}']
        proveedor = Mock()
        planes, traza, _ = EquipoViaje(modelo, proveedor, destinos_autorizados={"MAD"}).planificar(
            "LEN", FECHAS, "", 2, 800)
        self.assertFalse(planes)
        proveedor.assert_not_called()
        self.assertTrue(any("inválida" in p for p in traza))

    def test_revision_y_herramientas_respetan_la_lista_autorizada(self):
        modelo = Mock()
        modelo.consultar_json.return_value = '{"accion":"consultar","aeropuerto":"OPO","fechas":0,"motivo":"comparar_total"}'
        with self.assertRaises(ErrorOllama):
            decidir_siguiente_busqueda(modelo, "LEN", FECHAS, "", 2, 800, [], destinos_autorizados={"MAD"})
        proveedor = Mock(return_value={})
        explorar_ofertas(proveedor, "LEN", [("OPO", FECHAS[0]), ("MAD", FECHAS[0])], 2, 800,
                         replantear=lambda _: DecisionBusqueda(("LIS", FECHAS[0]), "otra"),
                         fechas=FECHAS, destinos_autorizados={"MAD"})
        self.assertTrue(proveedor.called)
        self.assertTrue(all(c.args[0]["arrival_id"] == "MAD" for c in proveedor.call_args_list))

    def test_ambito_sin_cobertura_se_detiene_antes_de_modelo_y_api(self):
        modelo, proveedor = Mock(), Mock()
        planes, _, _ = planificar_con_alternativas(modelo, proveedor, "LEN", FECHAS, "", 2, 800,
                                                  equipo=True, ambito="nacional", continente="asia")
        self.assertEqual(planes, [])
        modelo.consultar_json.assert_not_called()
        proveedor.assert_not_called()

    def test_busqueda_completa_nacional_no_relaja_el_pais(self):
        def decidir(mensajes, esquema):
            acciones = esquema["properties"]["accion"]["enum"]
            rol = mensajes[0]["content"]
            if "agente de Coordinación" in rol:
                accion = next((a for a in ("transporte", "alojamiento", "destino") if a in acciones), "terminar")
            else:
                accion = acciones[0]
            return json.dumps({"accion": accion})
        modelo = Mock(); modelo.consultar_json.side_effect = decidir
        consultas = []
        def proveedor(parametros):
            consultas.append(parametros)
            return consultar_catalogo_ficticio(parametros)
        planes, _, _ = planificar_con_alternativas(modelo, proveedor, "LIS", FECHAS,
                                                   "cultura", 2, 3000, equipo=True,
                                                   ambito="nacional", objetivo_opciones=1)
        self.assertTrue(planes)
        self.assertEqual({p["aeropuerto"] for p in planes}, {"OPO"})
        self.assertTrue(all(c.get("arrival_id", "OPO") == "OPO" for c in consultas))

    def test_cada_continente_filtra_destinos_y_respeta_el_pais(self):
        for continente in set(CONTINENTES) - {"cualquiera"}:
            with self.subTest(continente=continente):
                permitidos = destinos_del_ambito("MAD", "internacional", continente=continente)
                self.assertTrue(permitidos)
                self.assertTrue(all(CONTINENTE_DESTINO[c] == continente and PAISES[c] != "ES" for c in permitidos))
        self.assertFalse(destinos_del_ambito("MAD", "nacional", continente="asia"))
        self.assertNotIn("MAD", destinos_del_ambito("MAD", continente="europa"))

    def test_busqueda_completa_en_asia_no_elige_destinos_europeos(self):
        def decidir(mensajes, esquema):
            acciones = esquema["properties"]["accion"]["enum"]
            if "agente de Coordinación" in mensajes[0]["content"]:
                accion = next((a for a in ("transporte", "alojamiento", "destino") if a in acciones), "terminar")
            else:
                accion = acciones[0]
            return json.dumps({"accion": accion})
        modelo = Mock(); modelo.consultar_json.side_effect = decidir
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        planes, _, _ = planificar_con_alternativas(modelo, proveedor, "MAD", FECHAS, "", 2, 3000,
                                                  equipo=True, continente="asia", objetivo_opciones=1,
                                                  medios=("avion", "tren", "autobus"))
        self.assertTrue(planes)
        self.assertTrue(all(CONTINENTE_DESTINO[p["aeropuerto"]] == "asia" for p in planes))
        self.assertFalse(any(c.args[0]["engine"] == "transporte_terrestre" for c in proveedor.call_args_list))

    def test_terrestre_fuera_de_cobertura_no_hace_peticiones(self):
        from src.transporte import consultar_terrestre
        proveedor = Mock()
        ruta = dict(departure_id="MAD", arrival_id="NRT", outbound_date="2027-03-02", return_date="2027-03-05", adults=2)
        self.assertEqual(consultar_terrestre(proveedor, ruta, "tren"), [])
        proveedor.assert_not_called()
