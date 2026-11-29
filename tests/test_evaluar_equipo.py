"""El piloto de Terminal usa el mismo comparador y mide la caché por separado."""
import unittest
from unittest.mock import Mock, patch
from evals.evaluar_equipo import medir_caso, FECHAS


class TestEvaluarEquipo(unittest.TestCase):
    def test_comparte_el_comparador_y_no_confunde_consultas_con_peticion_real(self):
        cliente = Mock()
        proveedor = Mock(return_value={"datos": "prueba"})
        def comparar(cliente_recibido, consultar, origen, fechas, gustos, adultos, presupuesto):
            self.assertIs(cliente_recibido, cliente)
            self.assertEqual((origen,fechas,gustos,adultos,presupuesto), ("VLC",FECHAS,"cultura",2,600))
            consultar({"engine":"prueba"})
            consultar({"engine":"prueba"})
            observaciones = [dict(consultas_proveedor=1, llamadas_revision=0)]
            return [(nombre, observaciones, [dict(total=500,impuestos_confirmados=True)], [])
                    for nombre in ("Un agente con herramientas", "Equipo de cuatro agentes")]
        with patch("evals.evaluar_equipo.comparar_un_agente_y_equipo", side_effect=comparar):
            r = medir_caso(cliente, proveedor, "VLC",600,"cultura")
        self.assertEqual(proveedor.call_count,1)
        self.assertEqual(r["consultas_proveedor_distintas"],1)
        self.assertEqual(r["un_agente"]["consultas"]+r["equipo"]["consultas"],2)
        self.assertTrue(r["equipo"]["viable"])
