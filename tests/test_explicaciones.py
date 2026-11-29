"""Las explicaciones no inventan precios, gustos verificados ni condiciones antiguas."""
from datetime import date
import unittest
from src.explicaciones import explicar_opcion


class TestExplicaciones(unittest.TestCase):
    def plan(self, **cambios):
        return dict(total=600, salida="LEN", ida_fecha=date(2027, 2, 1),
                    vuelta_fecha=date(2027, 2, 4), **cambios)

    def test_coste_y_margen_proceden_del_total_comprobado(self):
        texto = " ".join(explicar_opcion(self.plan(), "LEN", 800))
        self.assertIn("200.00 €", texto)
        self.assertIn("Mantiene la ciudad", texto)
        self.assertIn("no se garantiza", texto)

    def test_provisional_no_confirma_cumplimiento_del_presupuesto(self):
        texto = " ".join(explicar_opcion(self.plan(impuestos_confirmados=False), "LEN", 800))
        self.assertIn("tarifa provisional", texto)
        self.assertNotIn("Quedan", texto)
        self.assertIn("No se considera", texto)

    def test_intereses_son_orientativos_y_no_se_recuperan_de_otro_formulario(self):
        criterios = dict(gustos=["playa", "cerveza"], fechas_consultables=[["2027-02-01", "2027-02-04"]], tipos=None)
        plan = self.plan(criterios_busqueda=criterios, preferencias_omitidas=["cerveza"])
        texto = " ".join(explicar_opcion(plan, "LEN", 800))
        self.assertIn("orientar al agente: playa", texto)
        self.assertIn("no ha sido verificada", texto)
        self.assertIn("dejaron de guiar esta alternativa: cerveza", texto)
        self.assertIn("ventanas permitidas", texto)
        historico = " ".join(explicar_opcion(self.plan(), "LEN", 800))
        self.assertNotIn("playa", historico)
        self.assertNotIn("ventanas permitidas", historico)

    def test_alternativa_con_cambio_de_salida_no_se_presenta_como_original(self):
        plan = self.plan(); plan.update(total=850, salida="MAD")
        texto = " ".join(explicar_opcion(plan, "LEN", 800))
        self.assertIn("supera", texto)
        self.assertIn("50.00 €", texto)
        self.assertIn("Cambia la salida de León a Madrid", texto)
        self.assertIn("no está incluido", texto)
