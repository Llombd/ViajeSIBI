"""Comparación del equipo y el planificador con los mismos datos y límites."""
from datetime import date
import json
import unittest

from src.balance_comparacion import medir_resultado
from src.comparar_equipo import comparar_un_agente_y_equipo
from src.demo_ofertas import consultar_catalogo_ficticio
from test_equipo_viaje import modelo_equipo


class ClienteDePrueba:
    def consultar_json(self, mensajes, formato):
        if "busquedas" in formato["properties"]:
            return '{"busquedas":[{"aeropuerto":"MAD","fechas":0},{"aeropuerto":"LIS","fechas":0},{"aeropuerto":"OPO","fechas":0}]}'
        if "motivo" in formato["properties"]:
            return '{"accion":"seguir_lista","aeropuerto":"OPO","fechas":0,"motivo":"mantener_plan"}'
        return modelo_equipo(mensajes, formato)


class TestCompararEquipo(unittest.TestCase):
    def test_los_topes_de_gasto_se_aplican_a_ambos_metodos(self):
        fecha = [(date(2027, 3, 2), date(2027, 3, 5))]
        for topes, estado in (
            ({"max_transporte": 1}, "transporte_supera_tope"),
            ({"max_alojamiento": 1}, "alojamiento_supera_tope"),
        ):
            with self.subTest(topes=topes):
                resultados = comparar_un_agente_y_equipo(
                    ClienteDePrueba(), consultar_catalogo_ficticio, "VLC", fecha, "", 2, 2000, **topes,
                )
                for _, observaciones, planes, _ in resultados:
                    self.assertEqual(planes, [])
                    self.assertTrue(any(o.get("diagnostico", {}).get("estado") == estado for o in observaciones))

    def test_comparacion_respeta_medios_y_limite_de_consultas(self):
        from unittest.mock import Mock
        proveedor = Mock(side_effect=consultar_catalogo_ficticio)
        resultados = comparar_un_agente_y_equipo(
            ClienteDePrueba(), proveedor, "VLC",
            [(date(2027, 3, 2), date(2027, 3, 5))], "cultura", 2, 800,
            medios=("tren", "autobus"),
        )
        for resultado in resultados:
            self.assertLessEqual(medir_resultado(resultado, 800)["consultas"], 12)
            for plan in resultado[2]:
                self.assertIn(plan["medio_transporte"], ("tren", "autobus"))
        self.assertFalse(any(c.args[0]["engine"] == "google_flights" for c in proveedor.call_args_list))

    def test_compara_resultados_y_cuenta_decisiones_de_los_cuatro_roles(self):
        resultados = comparar_un_agente_y_equipo(
            ClienteDePrueba(), consultar_catalogo_ficticio, "VLC",
            [(date(2027, 3, 2), date(2027, 3, 5))], "cultura", 2, 800,
        )
        self.assertEqual([r[0] for r in resultados],
                         ["Un agente con herramientas", "Equipo de cuatro agentes"])
        for resultado in resultados:
            medicion = medir_resultado(resultado, 800)
            self.assertLessEqual(medicion["consultas"], 12)
            self.assertGreater(medicion["llamadas_modelo"], 0)
            for plan in resultado[2]:
                self.assertEqual(plan["total"], plan["vuelo"] + plan["alojamiento"])
        self.assertTrue(any("[Destinos]" in linea for linea in resultados[1][3]))
