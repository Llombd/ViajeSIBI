"""Pruebas de la pantalla de ofertas sin consumir búsquedas de SerpApi."""

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from test_equipo_viaje import modelo_equipo

if importlib.util.find_spec("streamlit"):
    from streamlit.testing.v1 import AppTest


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Instala la dependencia opcional interfaz.")
class TestInterfaz(unittest.TestCase):
    def test_busqueda_real_ofrece_los_tres_medios_y_clave_protegida(self):
        app = self.abrir()
        medios = next(c for c in app.multiselect if c.label == "Medios de transporte permitidos")
        self.assertEqual(medios.options, ["Avión", "Tren", "Autobús"])
        campo = next(c for c in app.text_input if c.label == "Clave de API.SH")
        self.assertEqual(campo.proto.type, 1)  # PASSWORD en el protocolo de Streamlit.
        self.assertFalse(any(e.label == "Conexión de trenes y autobuses · API.SH" for e in app.expander))

    def test_sin_clave_terrestre_no_hace_consultas_reales_de_tren(self):
        app = self.abrir("clave-ficticia")
        next(c for c in app.multiselect if c.label == "Medios de transporte permitidos").set_value(["tren"])
        with (patch("src.interfaz_ofertas.ClienteOllama") as modelo,
              patch("src.interfaz_ofertas.ClienteTransporteReal") as proveedor):
            app.button[0].click().run()
            modelo.assert_not_called()
            proveedor.assert_not_called()
        self.assertTrue(any("Introduce tu clave de API.SH" in w.value for w in app.warning))

    def test_formulario_envia_topes_independientes_y_modo_ahorro(self):
        app = self.abrir("clave-ficticia")
        app.selectbox[0].set_value("VLC")
        next(c for c in app.number_input if c.label.startswith("Tope para transporte")).set_value(300)
        next(c for c in app.checkbox if c.label == "Seguir buscando un precio menor").check()
        with patch("src.interfaz_ofertas.planificar_con_alternativas", return_value=([], [], None)) as buscar:
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(buscar.call_args.kwargs["max_transporte"], 300)
        self.assertIsNone(buscar.call_args.kwargs["max_alojamiento"])
        self.assertTrue(buscar.call_args.kwargs["buscar_ahorro"])

    def test_busqueda_simulada_solo_tren_muestra_estaciones_y_respeta_exclusion(self):
        app = self.abrir()
        app.session_state["apartado_viajesibi"] = "Demostraciones"
        app.run()
        app.radio[0].set_value("Búsqueda simulada").run()
        app.selectbox[0].set_value("LEN")
        next(c for c in app.multiselect if c.label == "Medios de transporte permitidos").set_value(["tren"])
        next(c for c in app.number_input if c.label.startswith("Presupuesto por persona")).set_value(1000)

        def modelo(mensajes, formato):
            if "agente de Destinos" in mensajes[0]["content"]:
                acciones = formato["properties"]["accion"]["enum"]
                return '{"accion":"' + next((a for a in acciones if a.startswith("MAD:")), acciones[0]) + '"}'
            return modelo_equipo(mensajes, formato)

        with (patch("src.interfaz_ofertas.consultar_serpapi") as real,
              patch("src.agent.ClienteOllama.consultar_json", side_effect=modelo)):
            app.button[0].click().run()
            real.assert_not_called()
        self.assertFalse(app.exception)
        planes = app.session_state["resultado_simulado"][0]
        self.assertTrue(planes)
        self.assertTrue(all(p["medio_transporte"] == "tren" for p in planes))
        self.assertTrue(any("Operador de tren ficticio" in t.value for t in app.text))
        self.assertFalse(app.get("link_button"))

    def test_lista_de_transportes_vacia_no_ejecuta_busqueda(self):
        app = self.abrir()
        next(c for c in app.multiselect if c.label == "Medios de transporte permitidos").set_value([])
        with patch("src.interfaz_ofertas.ClienteOllama") as modelo:
            app.button[0].click().run()
            modelo.assert_not_called()
        self.assertTrue(any("Selecciona al menos un medio" in w.value for w in app.warning))

    def test_busqueda_simulada_guardada_muestra_aviso_y_no_ofertas_reales(self):
        self.abrir()
        from src.datos_viaje import DatosViaje
        DatosViaje().guardar_demostracion(([], ["DEMO FICTICIA · Presupuesto insuficiente"],
                                          None, 100, "LEN", 2, 0, "prueba-simulada"))
        app = AppTest.from_string(
            'from src.interfaz_ofertas import mostrar_demostraciones\n'
            'mostrar_demostraciones("Búsquedas guardadas")', default_timeout=10,
        ).run()
        self.assertFalse(app.exception)
        self.assertTrue(app.selectbox[0].options[0].startswith("Simulación ·"))
        self.assertTrue(any("No son ofertas reservables" in aviso.value for aviso in app.warning))
        self.assertFalse(any("Precios de la consulta" in texto.value for texto in app.caption))

    def test_busqueda_real_guardada_conserva_presentacion_real(self):
        self.abrir()
        from src.datos_viaje import DatosViaje
        DatosViaje().guardar_demostracion(([], ["Consulta real guardada"],
                                          None, 100, "LEN", 2, 0, "prueba-real"))
        app = AppTest.from_string(
            'from src.interfaz_ofertas import mostrar_demostraciones\n'
            'mostrar_demostraciones("Búsquedas guardadas")', default_timeout=10,
        ).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.selectbox[0].options[0].startswith("Simulación ·"))
        self.assertTrue(any("Precios de la consulta" in texto.value for texto in app.caption))

    def abrir(self, clave=""):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        entorno = patch.dict("os.environ", {"SERPAPI_API_KEY": clave,
                                          "APISH_KEY": "",
                                          "VIAJESIBI_DB": str(Path(temporal.name) / "perfil.sqlite3")})
        entorno.start()
        self.addCleanup(entorno.stop)
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=10).run()
        self.assertFalse(app.exception)
        return app

    def test_pantalla_unica_sin_destino_ni_fechas_obligatorias(self):
        app = self.abrir("clave-ficticia")
        self.assertIn("próximo viaje", app.title[0].value)
        self.assertEqual(app.radio[0].value, "Me da igual")
        self.assertFalse(app.date_input)
        self.assertFalse(app.sidebar.radio)
        self.assertEqual([campo.label for campo in app.selectbox], ["¿Desde dónde sales?", "Ámbito del viaje", "Continente", "Valoración mínima de huéspedes"])

    def test_modos_de_fechas_muestran_solo_sus_campos(self):
        app = self.abrir("clave-ficticia")
        app.radio[0].set_value("Tengo un mes aproximado").run()
        self.assertFalse(app.date_input)
        self.assertTrue(any(c.label == "Mes aproximado" for c in app.selectbox))
        for modo in ("Tengo un intervalo flexible", "Tengo fechas exactas"):
            app.radio[0].set_value(modo).run()
            self.assertEqual(len(app.date_input), 2)
        self.assertFalse(app.exception)

    def test_busqueda_sin_fechas_usa_destino_elegido_por_modelo(self):
        app = self.abrir()
        next(c for c in app.text_input if c.label == "Clave de SerpApi").set_value("clave-ficticia").run()
        app.selectbox[0].set_value("VLC")
        with (
            patch("src.agent.ClienteOllama.consultar_json",
                  side_effect=modelo_equipo),
            patch("src.interfaz_ofertas.consultar_serpapi", return_value={}) as consultar,
        ):
            app.button[0].click().run()
        clave, parametros = consultar.call_args_list[0].args
        self.assertEqual(clave, "clave-ficticia")
        self.assertEqual(parametros["departure_id"], "VLC")
        self.assertEqual(parametros["arrival_id"], "OPO")
        self.assertEqual(next(c for c in app.text_input if c.label == "Clave de SerpApi").value, "clave-ficticia")
        self.assertFalse(app.exception)

    def test_propone_fijar_aeropuerto_despues_de_dos_rechazos(self):
        from datetime import date

        app = self.abrir("clave-ficticia")
        plan = dict(ciudad="Oporto", salida="VLL", total=600, vuelo=200, alojamiento=400,
                    nombre="Hotel de prueba", ida_fecha=date(2027, 2, 10),
                    vuelta_fecha=date(2027, 2, 13), ida=[], vuelta=[])
        for identificador in ("primera", "segunda"):
            app.session_state["resultado_con_aprendizaje"] = (
                [plan], [], None, 800, "LEN", 2, 100, identificador,
            )
            app.run()
            next(boton for boton in app.button if boton.label.startswith("Para este viaje")).click().run()
            sugerencia = [boton for boton in app.button if boton.label.startswith("Recordar que prefiero")]
            self.assertEqual(len(sugerencia), int(identificador == "segunda"))
        sugerencia[0].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.session_state["perfil_ofertas"]["origen_fijo"])

    def test_limite_por_persona_descarta_ofertas_incluso_con_impuestos_pendientes(self):
        from datetime import date

        app = self.abrir("clave-ficticia")
        base = dict(ciudad="Barcelona", vuelo=400, alojamiento=650,
                    ida_fecha=date(2027, 2, 10), vuelta_fecha=date(2027, 2, 13),
                    ida=[], vuelta=[], impuestos_confirmados=False)
        app.session_state["resultado_con_aprendizaje"] = (
            [dict(base, total=1050, nombre="Dentro del margen"),
             dict(base, total=1389, nombre="Fuera provisional"),
             dict(base, total=2018, nombre="Fuera confirmado", impuestos_confirmados=True)],
            [], None, 1000, "LEN", 2, 100, "prueba",
        )
        app.run()
        self.assertFalse(app.exception)
        titulos = [elemento.value for elemento in app.subheader]
        self.assertIn("Barcelona · 1050.00 €", titulos)
        self.assertNotIn("Barcelona · 1389.00 €", titulos)
        self.assertNotIn("Barcelona · 2018.00 €", titulos)

    def test_demostracion_reproduce_oferta_sin_api_ni_modelo(self):
        from datetime import date

        app = self.abrir()
        plan = dict(ciudad="Oporto", total=600, vuelo=200, alojamiento=400,
                    nombre="Hotel guardado", ida_fecha=date(2027, 2, 10),
                    vuelta_fecha=date(2027, 2, 13), ida=[], vuelta=[])
        app.session_state["resultado_con_aprendizaje"] = (
            [plan], ["Traza guardada"], None, 800, "LEN", 2, 100, "ejemplo",
        )
        app.run()
        next(boton for boton in app.button if boton.label.startswith("Guardar esta búsqueda")).click().run()
        with (
            patch("src.interfaz_ofertas.consultar_serpapi") as consultar,
            patch("src.interfaz_ofertas.ClienteOllama") as modelo,
        ):
            app.session_state["apartado_viajesibi"] = "Demostraciones"
            app.run()
            app.radio[0].set_value("Búsquedas guardadas").run()
            consultar.assert_not_called()
            modelo.assert_not_called()
        self.assertFalse(app.exception)
        self.assertFalse(app.text_input)
        self.assertIn("Oporto · 600.00 €", [titulo.value for titulo in app.subheader])
        self.assertIn("1. Traza guardada", [elemento.value for elemento in app.markdown])

    def test_busqueda_simulada_usa_formulario_y_modelo_sin_serpapi(self):
        app = self.abrir()
        app.session_state["apartado_viajesibi"] = "Demostraciones"
        app.run()
        app.radio[0].set_value("Búsqueda simulada").run()
        app.selectbox[0].set_value("VLC")
        app.multiselect[1].set_value(["Hostales y albergues"])
        next(campo for campo in app.number_input if campo.label.startswith("Presupuesto por persona")).set_value(1000)
        with (
            patch("src.interfaz_ofertas.consultar_serpapi") as consultar,
            patch("src.agent.ClienteOllama.consultar_json",
                  side_effect=modelo_equipo) as modelo,
        ):
            app.button[0].click().run()
            consultar.assert_not_called()
            self.assertGreaterEqual(modelo.call_count, 4)
        self.assertFalse(app.exception)
        self.assertTrue(any("Hostales y albergues" in elemento.value for elemento in app.markdown))
        self.assertFalse(any(campo.label == "Clave de SerpApi" for campo in app.text_input))




    def test_comparacion_explica_resultado_economico_antes_del_detalle(self):
        app = self.abrir("clave-ficticia")
        app.session_state["apartado_viajesibi"] = "Evaluación"
        app.run()
        intento = dict(aeropuerto="OPO", ida="2027-02-01", vuelta="2027-02-04",
                       total=900, vuelo=500, alojamiento=400, consultas_proveedor=3)
        app.session_state["comparacion_real_equipo"] = (
            [("Lista fija", [intento], [{"total": 900}], []),
             ("Agente adaptativo", [dict(intento, total=850)], [{"total": 850}], [])], 800, "prueba-balance")
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("¿Qué consiguió cada método?", [h.value for h in app.subheader])
        self.assertIn("Ninguno consiguió un viaje con total confirmado dentro del presupuesto.",
                      [e.value for e in app.info])




    def test_comparacion_nueva_muestra_resultados_del_equipo(self):
        import json

        app = self.abrir()
        app.session_state["apartado_viajesibi"] = "Evaluación"
        app.run()
        app.radio[0].set_value("Comparación simulada").run()
        app.selectbox[0].set_value("VLC")

        def modelo(mensajes, formato):
            if "busquedas" in formato["properties"]:
                return '{"busquedas":[{"aeropuerto":"MAD","fechas":0},{"aeropuerto":"OPO","fechas":0}]}'
            if "motivo" in formato["properties"]:
                return '{"accion":"seguir_lista","aeropuerto":"LIS","fechas":0,"motivo":"mantener_plan"}'
            return modelo_equipo(mensajes, formato)

        with patch("src.agent.ClienteOllama.consultar_json", side_effect=modelo):
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn("comparacion_simulada_equipo", app.session_state)
        self.assertTrue(app.table)
        resultados = app.session_state["comparacion_simulada_equipo"][0]
        self.assertEqual(resultados[1][0], "Equipo de cuatro agentes")

    def test_navegacion_conserva_solo_busqueda_demos_y_evaluacion(self):
        app = self.abrir()
        self.assertEqual([tab.label for tab in app.tabs],
                         ["Planificar viaje", "Demostraciones", "Evaluación"])
        app.session_state["apartado_viajesibi"] = "Demostraciones"
        app.run()
        self.assertEqual(app.radio[0].options, [
            "Replanteamiento paso a paso", "Búsquedas guardadas", "Búsqueda simulada",
        ])

    def test_demostracion_grabada_avanza_por_las_decisiones_sin_ollama_ni_api(self):
        app = self.abrir()
        app.session_state["apartado_viajesibi"] = "Demostraciones"
        with (patch("src.interfaz_ofertas.ClienteOllama") as modelo,
              patch("src.interfaz_ofertas.consultar_serpapi") as proveedor):
            app.run()
            paso = next(s for s in app.slider if s.label == "Último paso visible")
            self.assertEqual(paso.value, 1)
            self.assertFalse(any("Transporte → Coordinación**" in m.value for m in app.markdown))
            paso.set_value(paso.max).run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Transporte → Coordinación**" in m.value for m in app.markdown))
            self.assertTrue(any("Alojamiento → Coordinación**" in m.value for m in app.markdown))
            self.assertTrue(any("estancia 210.00 € = 500.00 €" in m.value for m in app.markdown))
            modelo.assert_not_called()
            proveedor.assert_not_called()

    def test_comparacion_real_se_guarda_y_reabre_sin_llamar_a_apis(self):
        from src.datos_viaje import DatosViaje
        app = self.abrir("clave-ficticia")
        app.session_state["apartado_viajesibi"] = "Evaluación"
        app.run()
        app.selectbox[0].set_value("VLC")
        intento = dict(aeropuerto="OPO", ida="2027-02-01", vuelta="2027-02-04",
                       total=600, vuelo=200, alojamiento=400, consultas_proveedor=3)
        resultados = [("Agente único", [intento], [{"total": 600}], ["Consulta guardada"]),
                      ("Equipo de cuatro agentes", [intento], [{"total": 600}], ["Resultado del equipo"])]
        with patch("src.interfaz_ofertas.comparar_un_agente_y_equipo", return_value=resultados) as comparar:
            app.button[0].click().run()
        self.assertEqual(comparar.call_count, 1)
        self.assertFalse(app.exception)
        next(b for b in app.button if b.label == "Guardar esta comparación").click().run()
        self.assertEqual(len(DatosViaje().comparaciones_guardadas()), 1)
        with (patch("src.interfaz_ofertas.consultar_serpapi") as api,
              patch("src.interfaz_ofertas.ClienteOllama") as modelo):
            app.radio[0].set_value("Comparaciones guardadas").run()
            api.assert_not_called()
            modelo.assert_not_called()
        self.assertFalse(app.exception)
        self.assertTrue(app.table)
        self.assertTrue(any("Resultado del equipo" in e.value for e in app.markdown))

    def test_comparacion_comparte_consultas_identicas_y_respeta_filtros(self):
        app = self.abrir("clave-ficticia")
        app.session_state["apartado_viajesibi"] = "Evaluación"
        app.run()
        app.selectbox[0].set_value("VLC")
        peticion = dict(engine="google_flights", arrival_id="OPO")
        def comparar(cliente, consultar, *args, **kwargs):
            self.assertEqual(consultar(peticion), consultar(peticion))
            return [("Agente único", [], [], []), ("Equipo de cuatro agentes", [], [], [])]
        with (patch("src.interfaz_ofertas.comparar_un_agente_y_equipo", side_effect=comparar),
              patch("src.interfaz_ofertas.consultar_serpapi", return_value={}) as api):
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(api.call_count, 1)

    def test_resumen_y_conexiones_reflejan_el_formulario(self):
        app = self.abrir()
        app.selectbox[0].set_value("LEN")
        next(c for c in app.number_input if c.label == "Adultos").set_value(3)
        next(c for c in app.number_input if c.label.startswith("Presupuesto por persona")).set_value(200)
        app.run()
        resumen = {m.label: m.value for m in app.metric}
        self.assertEqual(resumen["Salida"], "León")
        self.assertEqual(resumen["Viajeros y estancia"], "3 adultos · 3 noches")
        self.assertEqual(resumen["Presupuesto del grupo"], "600 €")
        for nombre in ("Clave de SerpApi", "Clave de API.SH"):
            campo = next(c for c in app.text_input if c.label == nombre)
            self.assertEqual(campo.proto.type, 1)

    def test_tarjeta_provisional_no_se_presenta_como_viaje_confirmado(self):
        from datetime import date
        app = self.abrir("clave-ficticia")
        plan = dict(ciudad="Madrid", total=121, vuelo=76, alojamiento=45,
                    nombre="Alojamiento de prueba", ida_fecha=date(2027, 1, 12),
                    vuelta_fecha=date(2027, 1, 15), ida=[], vuelta=[], impuestos_confirmados=False)
        app.session_state["resultado_con_aprendizaje"] = (
            [plan], [], 121, 800, "LEN", 2, 100, "tarjeta-provisional")
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Total provisional" in c.value for c in app.caption))
        self.assertIn("No hay un viaje con total confirmado dentro del presupuesto entre las opciones consultadas.",
                      [m.value for m in app.markdown])
        self.assertEqual(next(m.value for m in app.metric if m.label == "Total por persona"), "60.50 €")

    def test_datos_del_formulario_persisten_al_volver_de_otra_pestana(self):
        app = self.abrir()
        app.selectbox[0].set_value("LEN")
        next(c for c in app.number_input if c.label == "Adultos").set_value(4)
        next(c for c in app.number_input if c.label.startswith("Presupuesto por persona")).set_value(250)
        next(c for c in app.text_input if c.label == "Gustos (opcional)").set_value("cultura, playa")
        app.run()
        app.session_state["apartado_viajesibi"] = "Demostraciones"
        app.run()
        app.session_state["apartado_viajesibi"] = "Planificar viaje"
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox[0].value, "LEN")
        self.assertEqual(next(c.value for c in app.number_input if c.label == "Adultos"), 4)
        self.assertEqual(next(c.value for c in app.text_input if c.label == "Gustos (opcional)"), "cultura, playa")
        self.assertEqual(next(m.value for m in app.metric if m.label == "Presupuesto del grupo"), "1000 €")

    def test_avisa_al_cambiar_condiciones_sin_repetir_la_busqueda(self):
        app = self.abrir("clave-ficticia")
        app.selectbox[0].set_value("LEN")
        with patch("src.interfaz_ofertas.planificar_con_alternativas", return_value=([], [], None)) as buscar:
            app.button[0].click().run()
            next(c for c in app.number_input if c.label.startswith("Presupuesto por persona")).set_value(100)
            app.run()
        self.assertFalse(app.exception)
        self.assertEqual(buscar.call_count, 1)
        self.assertTrue(any("pertenecen a la búsqueda anterior" in e.value for e in app.info))

    def test_guardados_se_presentan_por_coste_sin_alterar_los_datos(self):
        from datetime import date
        app = self.abrir("clave-ficticia")
        def plan(ciudad, total):
            return dict(ciudad=ciudad, total=total, vuelo=total-100, alojamiento=100,
                        nombre="Estancia de prueba", ida_fecha=date(2027, 2, 1),
                        vuelta_fecha=date(2027, 2, 4), ida=[], vuelta=[])
        originales = [plan("Lisboa", 700), plan("Oporto", 500), plan("Barcelona", 600)]
        app.session_state["resultado_con_aprendizaje"] = (
            originales, [], 700, 800, "LEN", 2, 100, "guardado-desordenado")
        app.run()
        self.assertFalse(app.exception)
        tarjetas = [s.value for s in app.subheader if " · " in s.value and "€" in s.value]
        self.assertEqual(tarjetas, ["Oporto · 500.00 €", "Barcelona · 600.00 €", "Lisboa · 700.00 €"])
        self.assertEqual([p["total"] for p in app.session_state["resultado_con_aprendizaje"][0]], [700, 500, 600])

    def test_busqueda_muestra_progreso_y_conserva_criterios_en_el_guardado(self):
        from datetime import date
        from src.datos_viaje import DatosViaje
        app = self.abrir("clave-ficticia")
        app.selectbox[0].set_value("LEN")
        next(c for c in app.text_input if c.label == "Gustos (opcional)").set_value("cultura")
        traza = [
            "[Coordinación] Pedir a Destinos otra ciudad o fecha",
            "[Destinos] Se consulta Madrid.",
            "[Transporte → Coordinación] Ida y vuelta desde 200 €.",
            "[Alojamiento → Coordinación] Estancia desde 400 €.",
            "[Coordinación] Coste comprobado: 600 €.",
        ]
        def buscar(*args, **kwargs):
            for paso in traza:
                kwargs["progreso"](paso)
            a, b = args[3][0]
            return [dict(ciudad="Madrid", total=600, vuelo=200, alojamiento=400,
                         nombre="Estancia de prueba", ida_fecha=a, vuelta_fecha=b,
                         ida=[], vuelta=[])], traza, 600
        with patch("src.interfaz_ofertas.planificar_con_alternativas", side_effect=buscar):
            app.button[0].click().run()
        self.assertFalse(app.exception)
        encabezados = [e.value for e in app.subheader]
        self.assertEqual(encabezados.count("Actividad de los agentes"), 1)
        self.assertLess(encabezados.index("Actividad de los agentes"), encabezados.index("Opciones desde León"))
        for texto in ("Se consulta Madrid.", "Ida y vuelta desde 200 €.", "Estancia desde 400 €.", "Coste comprobado: 600 €."):
            self.assertTrue(any(texto in e.value for e in app.markdown))
        self.assertTrue(any("Por qué se muestra esta opción" in e.value for e in app.markdown))
        self.assertTrue(any("no ha sido verificada" in e.value for e in app.markdown))
        next(b for b in app.button if b.label.startswith("Guardar esta búsqueda")).click().run()
        self.assertTrue(any("Coste comprobado: 600 €." in e.value for e in app.markdown))
        guardado = DatosViaje().demostraciones()[0][1][0][0]
        self.assertEqual(guardado["criterios_busqueda"]["gustos"], ["cultura"])
        self.assertTrue(guardado["criterios_busqueda"]["fechas_consultables"])

    def test_nacional_fija_continente_y_no_ofrece_combinaciones_imposibles(self):
        app = self.abrir("clave-ficticia")
        app.selectbox[0].set_value("LEN")
        next(c for c in app.selectbox if c.label == "Continente").set_value("asia")
        app.run()
        with (patch("src.interfaz_ofertas.ClienteOllama") as modelo,
              patch("src.interfaz_ofertas.consultar_serpapi") as api):
            next(c for c in app.selectbox if c.label == "Ámbito del viaje").set_value("nacional").run()
        self.assertFalse(app.exception)
        modelo.assert_not_called()
        api.assert_not_called()
        continente = next(c for c in app.selectbox if c.label == "Continente")
        self.assertEqual(continente.value, "europa")
        self.assertEqual(continente.options, ["Europa"])
        self.assertTrue(continente.disabled)

    def test_ambito_se_envia_al_planificador_y_se_conserva_en_los_criterios(self):
        app = self.abrir("clave-ficticia")
        app.selectbox[0].set_value("LEN")
        next(c for c in app.selectbox if c.label == "Ámbito del viaje").set_value("nacional")
        with patch("src.interfaz_ofertas.planificar_con_alternativas", return_value=([], [], None)) as planificar:
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(planificar.call_args.kwargs["ambito"], "nacional")
        self.assertEqual(app.session_state["resultado_con_aprendizaje_condiciones"]["ambito"], "nacional")

    def test_continentes_disponibles_y_filtro_se_envia_al_planificador(self):
        app = self.abrir("clave-ficticia")
        app.selectbox[0].set_value("LEN")
        selector = next(c for c in app.selectbox if c.label == "Continente")
        self.assertEqual(selector.options, ["Sin preferencia", "Europa", "Asia", "América", "África", "Oceanía"])
        selector.set_value("asia")
        with patch("src.interfaz_ofertas.planificar_con_alternativas", return_value=([], [], None)) as buscar:
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(buscar.call_args.kwargs["continente"], "asia")
        self.assertEqual(app.session_state["resultado_con_aprendizaje_condiciones"]["continente"], "asia")

    def test_continente_nacional_cambia_con_el_origen_y_se_desbloquea_al_salir(self):
        app = self.abrir()
        app.selectbox[0].set_value("NRT")
        next(c for c in app.selectbox if c.label == "Ámbito del viaje").set_value("nacional")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(next(c.value for c in app.selectbox if c.label == "Continente"), "asia")
        app.selectbox[0].set_value("LEN").run()
        self.assertEqual(next(c.value for c in app.selectbox if c.label == "Continente"), "europa")
        next(c for c in app.selectbox if c.label == "Ámbito del viaje").set_value("internacional").run()
        continente = next(c for c in app.selectbox if c.label == "Continente")
        self.assertFalse(continente.disabled)
        self.assertIn("Asia", continente.options)
