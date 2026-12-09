"""Vista local para buscar y comparar ofertas reales."""

from collections import Counter
from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from uuid import uuid4

import streamlit as st

from src.agent import ClienteOllama, ErrorOllama
from src.comparar_equipo import comparar_un_agente_y_equipo
from src.balance_comparacion import balance_comparacion
from src.datos_viaje import DatosViaje
from src.explicaciones import explicar_opcion
from src.geografia import AMBITOS, AMBITOS_VISIBLES, CONTINENTES, destinos_del_ambito
from src.destinos import CONTINENTE_DESTINO
from src.demo_ofertas import consultar_catalogo_ficticio
from src.transporte import MEDIOS_TRANSPORTE
from src.transporte_real import ClienteTransporteReal
from src.ofertas_reales import ErrorOfertas, TIPOS_ALOJAMIENTO, consultar_con_filtros, consultar_serpapi
from src.seleccion_viaje import diagnosticar, CIUDADES, evaluar_comparacion, intervalos, planificar_con_alternativas


def guardar_clave_sesion():
    st.session_state.clave_serpapi = st.session_state.campo_serpapi


def guardar_clave_terrestre():
    st.session_state.clave_apish = st.session_state.campo_apish


def aplicar_estilo():
    """Estilo visual; los controles siguen siendo los nativos y accesibles de Streamlit."""
    st.markdown("""<style>
    .stApp {background-color: #f4f7f9;}
    [data-testid="stMainBlockContainer"] {max-width: 1180px; padding-top: 4.5rem;}
    h1, h2, h3 {letter-spacing: -.025em;}
    .stApp h3 {font-size: 1.2rem; line-height: 1.4;}
    .stApp h1 {color: #173b43 !important;}
    [class*="st-key-viajesibi_card"],
    [data-testid="stColumn"]:has([class*="st-key-viajesibi_panel_"]) {background: white; border-radius: 16px;
        border-color: #dde7eb; box-shadow: 0 3px 16px rgba(23,59,67,.035);}
    .stTabs [role="tab"][aria-selected="true"] {color: #087f72 !important;}
    [data-baseweb="tab-highlight"] {background-color: #087f72 !important;}
    [data-testid="stMetricValue"] {font-size: 1.55rem !important;}
    [data-testid="stCaptionContainer"] {line-height: 1.5;}
    [data-baseweb="tab-list"] {gap: 1.6rem; margin-bottom: 1rem;}
    button[kind="primary"] {background: #087f72; border-color: #087f72; min-height: 3rem;}
    button[kind="primary"]:hover {background: #06675d; border-color: #06675d;}
    .viajesibi-marca {color: #087f72; font-size: .75rem; font-weight: 700;
        letter-spacing: .15em; margin-bottom: .4rem;}
    @media (max-width: 640px) {
        [data-testid="stMainBlockContainer"] {padding: 4.5rem 1rem 1.3rem;}
        [data-baseweb="tab-list"] {gap: .7rem;}
    }
    </style>""", unsafe_allow_html=True)


def mostrar_conexiones(simulada):
    if simulada:
        return "", ""
    clave = os.getenv("SERPAPI_API_KEY", "")
    terrestre = os.getenv("APISH_KEY", "")
    with st.container(border=True, key="viajesibi_card_conexion"):
        st.subheader("Conexión para ofertas reales")
        st.caption("Las claves se conservan solo durante esta sesión. No se guardan con tus búsquedas.")
        vuelos, trenes = st.columns(2)
        with vuelos:
            if clave:
                st.success("SerpApi · clave disponible")
            else:
                st.session_state.setdefault("campo_serpapi", st.session_state.get("clave_serpapi", ""))
                clave = st.text_input("Clave de SerpApi", type="password", key="campo_serpapi",
                                      on_change=guardar_clave_sesion)
            st.caption("Para consultar vuelos y alojamiento.")
        with trenes:
            if terrestre:
                st.success("API.SH · clave disponible")
            else:
                st.session_state.setdefault("campo_apish", st.session_state.get("clave_apish", ""))
                terrestre = st.text_input("Clave de API.SH", type="password", key="campo_apish",
                                          on_change=guardar_clave_terrestre)
            st.caption("Necesaria si eliges tren o autobús. Proveedor independiente con datos de Omio.")
    return clave, terrestre


def mostrar_ofertas():
    # Streamlit elimina el estado de widgets que no se dibujan al cambiar de
    # pestaña. Se conservan explícitamente los campos de esta sesión, sin SQLite.
    for clave in list(st.session_state):
        if clave.startswith("viajesibi_form_") or clave == "fijar_salida":
            st.session_state[clave] = st.session_state[clave]
    aplicar_estilo()
    st.markdown('<div class="viajesibi-marca">VIAJESIBI · TU VIAJE COMPLETO</div>', unsafe_allow_html=True)
    st.title("¿Dónde será tu próximo viaje?")
    st.write("Tú eliges las condiciones. El equipo busca destino, transporte y alojamiento y compara el precio total.")
    with st.expander("Cómo trabaja el equipo"):
        st.write("Coordinación reparte el trabajo. Destinos propone ciudades y fechas. "
                 "Transporte consulta los medios permitidos y disponibles en el modo elegido. "
                 "Alojamiento compara estancias con los transportes observados. "
                 "Cada rol usa Qwen3 con instrucciones e historial propios. "
                 "El coordinador puede volver a transportes o estancias del mismo destino, cambiar fechas permitidas o pedir otra ciudad. Se compara siempre el total y las decisiones aparecen en la traza.")
    planificar, demos, evaluacion = st.tabs(
        ("Planificar viaje", "Demostraciones", "Evaluación"),
        key="apartado_viajesibi", on_change="rerun",
    )
    if planificar.open:
        with planificar:
            mostrar_formulario()
    elif demos.open:
        with demos:
            modo = st.radio("Qué quieres mostrar", (
                "Replanteamiento paso a paso", "Búsquedas guardadas", "Búsqueda simulada",
            ), horizontal=True)
            if modo == "Búsqueda simulada":
                st.warning("Qwen3 planifica con transporte, alojamientos y precios ficticios, sin usar las APIs.")
                mostrar_formulario(simulada=True)
            elif modo == "Replanteamiento paso a paso":
                mostrar_demo_replanteamiento()
            else:
                mostrar_demostraciones(modo)
    elif evaluacion.open:
        with evaluacion:
            st.info("Compara un agente con herramientas frente al equipo de cuatro agentes, usando el mismo Qwen3 y condiciones.")
            st.caption("Se miden coste, cumplimiento del presupuesto, consultas y decisiones. El resultado puede favorecer a cualquiera de los métodos.")
            modo = st.radio("Qué quieres evaluar", (
                "Comparación real", "Comparación simulada", "Comparaciones guardadas",
            ), horizontal=True)
            if modo == "Comparaciones guardadas":
                mostrar_demostraciones(modo)
            else:
                simulada = modo == "Comparación simulada"
                if simulada:
                    st.warning("La comparación usa ofertas ficticias. No consume las APIs.")
                mostrar_formulario(simulada=simulada, comparar=True)


def mostrar_formulario(simulada=False, comparar=False):
    # Formularios real, simulado y de evaluación mantienen sus propios datos.
    def campo(nombre):
        return f"viajesibi_form_{simulada}_{comparar}_{nombre}"

    if "perfil_ofertas" not in st.session_state:
        st.session_state.perfil_ofertas = DatosViaje().prioridades_ofertas()
    perfil = st.session_state.perfil_ofertas
    st.session_state.setdefault("fijar_salida", perfil.get("origen_fijo", False))
    izquierda, derecha = st.columns(2, gap="small", border=True)
    with izquierda:
        with st.container(key="viajesibi_panel_salida"):
            st.caption("01 · PUNTO DE PARTIDA")
            st.subheader("Ciudad de salida")
            origen = st.selectbox("¿Desde dónde sales?", list(CIUDADES), index=list(CIUDADES).index(perfil["origen"]) if perfil.get("origen") in CIUDADES else None,
                                  format_func=CIUDADES.__getitem__, key=campo("origen"))
            if campo("ambito") in st.session_state and st.session_state[campo("ambito")] not in AMBITOS_VISIBLES:
                st.session_state[campo("ambito")] = "cualquiera"
            ambito = st.selectbox("Ámbito del viaje", list(AMBITOS_VISIBLES),
                                  format_func=AMBITOS.__getitem__, key=campo("ambito"))
            if ambito == "nacional":
                # En un viaje nacional el destino permanece en el país de origen:
                # su continente no es una preferencia que se pueda contradecir.
                continente_fijo = CONTINENTE_DESTINO[origen] if origen else "cualquiera"
                st.session_state[campo("continente")] = continente_fijo
                continente = st.selectbox("Continente", [continente_fijo],
                                          format_func=CONTINENTES.__getitem__, key=campo("continente"), disabled=True)
                st.caption("Viaje nacional: el continente queda fijado por tu país de salida."
                           if origen else "Elige la ciudad de salida para fijar el continente del viaje nacional.")
            else:
                continente = st.selectbox("Continente", list(CONTINENTES),
                                          format_func=CONTINENTES.__getitem__, key=campo("continente"))
            st.caption("Nacional significa el mismo país de salida; internacional, otro país. "
                       "El continente filtra los destinos. Hay 42 ciudades configuradas, no todas las ciudades del mundo.")
            st.caption("El hotel se consulta desde la llegada al destino hasta la salida de vuelta. Un vuelo nocturno puede cambiar el número de noches de alojamiento.")
            origen_fijo = st.checkbox("Solo quiero salir desde esta ciudad",
                                      key="fijar_salida", disabled=comparar)
            st.caption("En la comparación, ambos métodos mantienen esta ciudad de salida." if comparar else
                       "Si dejas esta opción desmarcada, se pueden probar ciudades con aeropuertos alternativos cuando estén disponibles. El traslado no está incluido.")

    with derecha:
        with st.container(key="viajesibi_panel_fechas"):
            st.caption("02 · CUÁNDO Y CUÁNTO TIEMPO")
            st.subheader("Fechas del viaje")
            hoy = date.today()
            modo = st.radio("¿Cuándo quieres viajar?", (
                "Me da igual", "Tengo un mes aproximado", "Tengo un intervalo flexible", "Tengo fechas exactas",
            ), horizontal=True, key=campo("modo_fechas"))
            st.caption("Con fechas exactas, las alternativas mantienen esos días. Con un mes o intervalo flexible, "
                       "el agente puede probar otros días dentro del periodo indicado.")
            primera, segunda = st.columns(2)
            ida, vuelta = hoy + timedelta(days=7), hoy + timedelta(days=60)
            if modo == "Tengo fechas exactas":
                ida = primera.date_input("Ida", value=hoy + timedelta(days=30), min_value=hoy, key=campo("ida_exacta"))
                vuelta = segunda.date_input("Vuelta", value=hoy + timedelta(days=33), min_value=hoy, key=campo("vuelta_exacta"))
            elif modo == "Tengo un intervalo flexible":
                ida = primera.date_input("Primera salida posible", value=ida, min_value=hoy, key=campo("ida_flexible"))
                vuelta = segunda.date_input("Último día para volver", value=vuelta, min_value=hoy, key=campo("vuelta_flexible"))
            elif modo == "Tengo un mes aproximado":
                indice_mes = hoy.year * 12 + hoy.month - 1
                meses = [
                    date(indice // 12, indice % 12 + 1, 1)
                    for indice in range(indice_mes, indice_mes + 12)
                ]
                mes = st.selectbox("Mes aproximado", meses, format_func=lambda fecha: fecha.strftime("%m/%Y"), key=campo("mes"))
                ida = max(hoy, mes)
                vuelta = (mes.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            else:
                st.caption("Buscaremos viajes entre la semana que viene y los próximos 60 días.")
            noches = (vuelta - ida).days if modo == "Tengo fechas exactas" else st.number_input(
                "Noches", min_value=1, max_value=30, value=3, key=campo("noches"),
            )


    izquierda, derecha = st.columns(2, gap="small", border=True)
    with izquierda:
        with st.container(key="viajesibi_panel_presupuesto"):
            st.caption("03 · VIAJEROS Y PRESUPUESTO")
            st.subheader("Viajeros y presupuesto")
            grupo, dinero = st.columns([1, 2], vertical_alignment="bottom")
            adultos = grupo.number_input("Adultos", min_value=1, max_value=9, value=2, key=campo("adultos"))
            presupuesto_persona = dinero.number_input("Presupuesto por persona para transporte y alojamiento (€)",
                                                      min_value=1, value=400, key=campo("presupuesto"))
            presupuesto = presupuesto_persona * adultos
            tope_transporte, tope_alojamiento = st.columns(2)
            max_transporte = tope_transporte.number_input(
                "Tope para transporte del grupo (€)", min_value=0, value=0, key=campo("max_transporte"),
                help="Máximo para la ida y vuelta de todo el grupo. Usa 0 si no quieres un tope propio.",
            ) or None
            max_alojamiento = tope_alojamiento.number_input(
                "Tope para alojamiento del grupo (€)", min_value=0, value=0, key=campo("max_alojamiento"),
                help="Máximo para toda la estancia del grupo. Usa 0 si no quieres un tope propio.",
            ) or None
            margen_persona = st.number_input("¿Cuánto más considerarías pagar por persona? (€)", min_value=0, max_value=100,
                                             value=perfil.get("margen_persona", 50), disabled=comparar, key=campo("margen"))
            margen = 0 if comparar else min(margen_persona * adultos, 100)
            if comparar:
                st.caption(f"Límite de ambos métodos: {presupuesto} € de grupo. En esta comparación no se añade margen.")
            else:
                st.caption(f"Presupuesto del grupo: {presupuesto} €. Máximo con el margen: {presupuesto + margen} € "
                           f"({(presupuesto + margen) / adultos:.2f} € por persona). El margen total se limita a 100 €.")

    with derecha:
        with st.container(key="viajesibi_panel_gustos"):
            st.caption("04 · LO QUE TE IMPORTA")
            st.subheader("Gustos y prioridades")
            guardados = ", ".join(filter(None, (perfil.get("imprescindibles"), perfil.get("gustos"))))
            texto_gustos = st.text_input("Gustos (opcional)", value=guardados, max_chars=500,
                                        placeholder="Escribe tus gustos separados por comas", key=campo("gustos"))
            gustos = list(dict.fromkeys(parte.strip() for parte in re.split(r"[,;]", texto_gustos) if parte.strip()))
            protegidos = {parte.strip() for parte in perfil.get("imprescindibles", "").split(",")}
            if campo("conservar") in st.session_state:
                st.session_state[campo("conservar")] = [
                    gusto for gusto in st.session_state[campo("conservar")] if gusto in gustos]
            conservar = st.multiselect("¿Cuáles quieres conservar?", gustos,
                                       default=[gusto for gusto in gustos if gusto in protegidos], key=campo("conservar"))
            st.caption("Separa los gustos con comas. Los que marques se conservan al buscar alternativas. Si no hay un plan viable, el agente puede dejar de tener en cuenta los que dejes sin marcar, empezando por el último.")
            st.caption("Los gustos orientan a Qwen3. La API comprueba vuelos y alojamientos; no verifica que una ciudad tenga buena comida, playa u otros gustos. Revisa esa adecuación antes de elegir.")
            imprescindibles = ", ".join(conservar)
            preferencias = ", ".join(gusto for gusto in gustos if gusto not in conservar)
            guardar = not (simulada or comparar) and st.checkbox("Recordar mi ciudad de salida y prioridades para próximos viajes", key=campo("recordar"))

    izquierda, derecha = st.columns(2, gap="small", border=True)
    with izquierda:
        with st.container(key="viajesibi_panel_alojamiento"):
            st.caption("05 · DÓNDE DORMIR")
            st.subheader("Alojamiento")
            modo_tipos = st.radio("Cómo filtrar los tipos", ("Incluir", "Excluir"), horizontal=True, key=campo("modo_alojamiento"))
            seleccion = st.multiselect("Tipos de alojamiento", list(TIPOS_ALOJAMIENTO),
                                       help="Deja la lista vacía para buscar sin filtrar por tipo.", key=campo("tipos"))
            nota_minima = st.selectbox("Valoración mínima de huéspedes", [0, 3, 3.5, 4, 4.5, 5],
                                       format_func=lambda nota: f"{nota:g} de 5" if nota else "Sin mínimo", key=campo("nota"))
    with derecha:
        with st.container(key="viajesibi_panel_transporte"):
            st.caption("06 · CÓMO LLEGAR")
            st.subheader("Transporte")
            medios = tuple(st.multiselect(
                "Medios de transporte permitidos", list(MEDIOS_TRANSPORTE),
                default=["avion"], format_func=MEDIOS_TRANSPORTE.__getitem__,
                help="Puedes seleccionar varios. Solo se consultarán los que permitas.", key=campo("medios"),
            ))
            if simulada:
                st.caption("Avión, tren y autobús utilizan tarifas ficticias. Tren y autobús solo tienen rutas "
                           "nacionales directas en esta simulación. Se compara ida y vuelta más alojamiento; "
                           "no se incluyen traslados a estaciones o aeropuertos.")
            else:
                st.caption("Vuelos y alojamiento: SerpApi. Trenes y autobuses: API.SH con datos de Omio. "
                           "La primera versión terrestre consulta rutas nacionales directas y llegada en el día. "
                           "No se incluyen traslados a estaciones o aeropuertos.")

    tipos = None
    if seleccion:
        tipos = [codigo for nombre, codigo in TIPOS_ALOJAMIENTO.items()
                 if (nombre in seleccion) == (modo_tipos == "Incluir")]
    if comparar:
        st.caption("Ambos métodos respetan origen, fechas, presupuesto base y filtros. "
                   "Cada uno dispone de hasta 12 consultas de datos y tres combinaciones de destino y fechas. "
                   "El equipo añade decisiones de coordinación; se cuentan todas.")
    clave, clave_terrestre = mostrar_conexiones(simulada)
    with st.container(border=True, key="viajesibi_card_resumen"):
        st.subheader("Tu búsqueda")
        resumen_origen, resumen_grupo, resumen_presupuesto = st.columns(3)
        resumen_origen.metric("Salida", CIUDADES[origen] if origen else "Por elegir")
        resumen_grupo.metric("Viajeros y estancia", f"{adultos} adultos · {noches} noches")
        st.caption("Las noches indicadas corresponden al intervalo de viaje. Si hay vuelos que cambian de día, cada resultado muestra las noches reales de hotel; no se alarga el viaje automáticamente.")
        resumen_presupuesto.metric("Presupuesto del grupo", f"{presupuesto:.0f} €")
        buscar_ahorro = not comparar and st.checkbox(
            "Seguir buscando un precio menor", key=campo("buscar_ahorro"),
            help="Sigue comparando opciones hasta agotar las revisiones disponibles o alcanzar el límite de búsqueda.",
        )
        objetivo_opciones = 3 if comparar else st.number_input(
            "Opciones válidas que quieres comprobar", min_value=1, max_value=3, value=3,
            help="Al alcanzar esta cantidad, el equipo puede cerrar la búsqueda.", key=campo("objetivo"),
            disabled=buscar_ahorro)
        st.caption("Ámbito: " + AMBITOS[ambito] + " · Continente: " + CONTINENTES[continente])
        st.caption(f"{'Fechas exactas' if modo == 'Tengo fechas exactas' else 'Periodo de búsqueda'}: "
                   f"{ida:%d/%m/%Y} a {vuelta:%d/%m/%Y}.")
        if not comparar:
            st.caption(f"Máximo autorizado con margen: {presupuesto + margen:.0f} € para el grupo. "
                       "Los precios cubren transporte de ida y vuelta y alojamiento.")
        buscar = st.button("Comparar estrategias" if comparar else "Encontrar opciones", type="primary", width="stretch")
    resultado_clave = (
        ("comparacion_simulada" if simulada else "comparacion_real")
        if comparar else ("resultado_simulado" if simulada else "resultado_con_aprendizaje")
    )
    if comparar:
        resultado_clave += "_equipo"
    topes = dict(max_transporte=max_transporte, max_alojamiento=max_alojamiento)
    condiciones = dict(origen=origen, ida=ida, vuelta=vuelta, noches=noches,
                       adultos=adultos, presupuesto=presupuesto, margen=margen,
                       preferencias=preferencias, imprescindibles=imprescindibles,
                       origen_fijo=origen_fijo, tipos=tipos, nota=nota_minima,
                       medios=medios, objetivo=objetivo_opciones, ambito=ambito, continente=continente,
                       buscar_ahorro=buscar_ahorro, **topes)
    panel_actividad = st.empty() if not comparar else None
    resumen_terrestre = ""
    if buscar:
        st.session_state.pop(resultado_clave, None)
        if not medios:
            st.warning("Selecciona al menos un medio de transporte para buscar.")
            return
        if tipos == []:
            st.warning("Has excluido todos los tipos de alojamiento. Quita alguna exclusión para buscar.")
            return
        if origen and not destinos_del_ambito(origen, ambito, medios, continente):
            st.warning("Todavía no hay destinos con cobertura para ese ámbito, continente y esos medios. "
                       "No se han consultado las APIs. Revisa el continente, el ámbito o los transportes permitidos.")
            return
        if not simulada and not clave.strip():
            st.warning("Introduce tu clave de SerpApi para empezar.")
            return
        if not simulada and any(m != "avion" for m in medios) and not clave_terrestre.strip():
            st.warning("Introduce tu clave de API.SH en «Conexión para ofertas reales» para usar esos medios.")
            return
        fechas = intervalos(ida, vuelta, noches) if noches > 0 else []
        if not origen or not fechas:
            st.warning("Indica desde dónde sales y elige fechas que permitan las noches del viaje.")
            return
        if guardar:
            perfil_actualizado = dict(origen=origen, gustos=preferencias, origen_fijo=origen_fijo,
                                     imprescindibles=imprescindibles, margen_persona=margen_persona)
            DatosViaje().guardar_prioridades_ofertas(perfil_actualizado)
            st.session_state.perfil_ofertas = perfil_actualizado
        try:
            with (st.status("Comparando métodos…", expanded=True) if comparar
                  else panel_actividad.container(border=True)) as estado:
                if not comparar:
                    st.subheader("Actividad de los agentes")
                    fase = st.empty()
                    fase.caption("Preparando la búsqueda…")
                with st.container(height=280):
                    actividad = st.empty()
                pasos_en_vivo = []

                def mostrar_progreso(texto):
                    # Solo acciones y resultados del sistema; nunca razonamiento
                    # interno, peticiones completas ni credenciales.
                    pasos_en_vivo.append(texto)
                    if comparar:
                        actividad.text("\n".join(pasos_en_vivo))
                        estado.update(label=texto)
                    else:
                        fase.caption(texto)
                        actividad.markdown("\n\n".join(
                            formatear_paso(numero, paso) for numero, paso in enumerate(pasos_en_vivo, 1)
                        ))

                terrestre = ClienteTransporteReal(clave_terrestre.strip(), max_consultas=24 if comparar else 12)

                def consultar(parametros):
                    if simulada:
                        return consultar_catalogo_ficticio(parametros)
                    if parametros["engine"] == "transporte_terrestre":
                        return terrestre.consultar(parametros)
                    return consultar_serpapi(clave.strip(), parametros)
                consultas = {}

                def consultar_filtrado(parametros):
                    if not comparar:
                        return consultar_con_filtros(consultar, parametros, tipos, nota_minima)
                    clave_consulta = tuple(sorted(parametros.items()))
                    if clave_consulta not in consultas:
                        consultas[clave_consulta] = consultar_con_filtros(
                            consultar, parametros, tipos, nota_minima,
                        )
                    return consultas[clave_consulta]

                if comparar:
                    gustos = f"Conservar: {imprescindibles}. Flexibles: {preferencias}"
                    resultados = comparar_un_agente_y_equipo(
                        ClienteOllama(), consultar_filtrado, origen, fechas, gustos, adultos, presupuesto,
                        **({"medios": medios} if medios != ("avion",) else {}),
                        progreso=mostrar_progreso, ambito=ambito, continente=continente,
                        **topes,
                    )
                    resultado = resultados, presupuesto, uuid4().hex
                else:
                    planes, registro, primer_total = planificar_con_alternativas(
                        ClienteOllama(), consultar_filtrado, origen, fechas, preferencias, adultos, presupuesto,
                        margen=margen, origen_fijo=origen_fijo, imprescindibles=imprescindibles,
                        equipo=True, objetivo_opciones=objetivo_opciones,
                        medios=medios, progreso=mostrar_progreso, ambito=ambito, continente=continente,
                        buscar_ahorro=buscar_ahorro, **topes,
                    )
                    criterios_oferta = dict(
                        gustos=list(dict.fromkeys(gustos)), tipos=tipos, nota_minima=nota_minima, ambito=ambito, continente=continente,
                        fechas_consultables=[[a.isoformat(), b.isoformat()] for a, b in fechas],
                        **topes,
                    )
                    planes = [dict(plan, criterios_busqueda=criterios_oferta) for plan in planes]
                    resultado = planes, registro, primer_total, presupuesto, origen, adultos, margen, uuid4().hex
                if not simulada and terrestre.consultas:
                    resumen_terrestre = (f"API.SH: {terrestre.consultas} peticiones en esta ejecución, incluidas las búsquedas de ciudades. "
                                         "Cada ida y cada vuelta se consultan por separado.")
                if comparar:
                    if resumen_terrestre:
                        st.caption(resumen_terrestre)
                    estado.update(label="Consultas finalizadas. Revisa los resultados y sus avisos.",
                                  state="complete", expanded=False)
        except (ErrorOfertas, ErrorOllama) as error:
            if comparar:
                estado.update(label="No se pudo completar la búsqueda.", state="error", expanded=True)
            else:
                fase.caption("Búsqueda interrumpida. Puedes revisar los pasos realizados.")
            st.error(str(error))
            return
        st.session_state[resultado_clave] = resultado
        st.session_state[resultado_clave + "_condiciones"] = condiciones
    if resultado_clave not in st.session_state:
        return
    resultado = st.session_state[resultado_clave]
    anteriores = st.session_state.get(resultado_clave + "_condiciones")
    if anteriores is not None and anteriores != condiciones:
        st.info("Has cambiado las condiciones del formulario. Los resultados de abajo pertenecen a la búsqueda anterior. "
                "Pulsa el botón de búsqueda para actualizarlos.")
    if comparar:
        if len(resultado) == 2:
            resultado = (*resultado, uuid4().hex)
            st.session_state[resultado_clave] = resultado
        resultados, limite, identificador = resultado
        mostrar_comparacion(resultados, limite, simulada)
        if st.button("Guardar esta comparación"):
            DatosViaje().guardar_comparacion(identificador, resultados, limite, simulada)
            st.success("Comparación guardada. Puedes abrirla en Evaluación → Comparaciones guardadas.")
        return
    if buscar:
        panel_actividad.empty()
    with panel_actividad.container(border=True):
        st.subheader("Actividad de los agentes")
        st.caption("Búsqueda finalizada · encargos, decisiones y resultados en el orden en que ocurrieron.")
        if resultado[1]:
            mostrar_traza(resultado[1])
        else:
            st.info("Esta búsqueda no registró decisiones de los agentes.")
        if resumen_terrestre:
            st.caption(resumen_terrestre)
    mostrar_resultado(resultado, demostracion=simulada, ficticia=simulada, mostrar_registro=False)
    if not simulada and st.button("Guardar esta búsqueda para la demo"):
        DatosViaje().guardar_demostracion(resultado)
        st.success("Búsqueda guardada. Puedes abrirla en el modo demostración.")


def mostrar_comparacion(resultados, presupuesto, simulada=True):
    st.subheader("Comparación con datos ficticios" if simulada else "Comparación con ofertas reales")
    if not simulada:
        st.caption("La tabla separa los precios confirmados de las tarifas con impuestos pendientes. Los precios corresponden a la consulta.")
    balance = balance_comparacion(resultados, presupuesto)
    st.subheader("¿Qué consiguió cada método?")
    st.info(balance["titulo"])
    st.table([{
        "Método": "IA con plan inicial" if m["metodo"] == "Lista fija" else m["metodo"],
        "Viaje dentro del presupuesto": "Sí" if m["viable"] else "No confirmado",
        "Mejor total comprobado": f"{m['total']:.2f} €" if m["total"] is not None else "Sin total",
        "Consultas de datos": str(m["consultas"]) if m["consultas"] is not None else "No registradas",
        "Llamadas a Qwen3": str(m["llamadas_modelo"]) if m["llamadas_modelo"] is not None else "No registradas",
        "Revisiones inválidas": str(m["revisiones_invalidas"]) if m["revisiones_invalidas"] is not None else "No registradas",
    } for m in balance["metodos"]])
    st.caption("Se cuentan las decisiones del modelo. En el equipo se suman las de los cuatro roles.")
    es_equipo = resultados[1][0] == "Equipo de cuatro agentes"
    st.caption(
        "Un agente con herramientas y el equipo pueden revisar sus decisiones. El equipo reparte "
        "la búsqueda entre cuatro roles. Estas cifras describen esta ejecución."
        if es_equipo else
        "La lista fija mantiene sus propuestas; el planificador anterior puede revisarlas al conocer resultados."
    )
    evitadas = [m["hoteles_evitados"] for m in balance["metodos"]]
    if any(evitadas):
        st.write(f"Consultas de hotel evitadas porque el transporte ya superaba el máximo: "
                 f"plan inicial {evitadas[0]} · agente {evitadas[1]}.")
        st.caption("Esta comprobación la hace Python en ambos métodos. Ahorra trabajo, pero no es una ventaja exclusiva del agente.")
    st.caption("Las consultas incluyen las reutilizadas desde caché: no equivalen a cargos de SerpApi. "
               "El agente añade llamadas al modelo para revisar. No medimos aquí horas de trabajo humano ni dinero ahorrado en la API.")
    filas = []
    for nombre, intentos, planes, _ in resultados:
        provisional = min((plan["total"] for plan in planes if not plan.get("impuestos_confirmados", True)),
                          default=None)
        total = min((plan["total"] for plan in planes if plan.get("impuestos_confirmados", True)), default=None)
        filas.append({
            "Método": nombre,
            "Destinos y fechas consultados": ", ".join(
                f"{CIUDADES[intento['aeropuerto']]} ({intento['ida']} a {intento['vuelta']})"
                for intento in intentos
            ),
            "Intentos": len(intentos),
            "Consultas al proveedor (incluye caché)": (
                sum(i.get("consultas_proveedor", 0) for i in intentos)
                if all("consultas_proveedor" in i for i in intentos) else "No registrado"
            ),
            "Mejor coste del grupo": f"{total:.2f} €" if total is not None else "Sin precio completo",
            "Mejor tarifa con impuestos pendientes": f"{provisional:.2f} €" if provisional is not None else "—",
            f"¿Dentro de {presupuesto} €?": (
                "Sí" if total is not None and total <= presupuesto
                else "Por confirmar" if provisional is not None and provisional <= presupuesto else "No"
            ),
        })
    with st.expander("Ver precios, rutas y consultas en detalle"):
        st.table(filas)
        st.caption(f"Comparación del menor precio, independientemente del presupuesto: {evaluar_comparacion(resultados)}.")
    st.caption("Mismo máximo de intentos por método. Un intento puede necesitar varias consultas de vuelo y hotel. Las consultas idénticas reutilizan datos; el agente añade llamadas a Qwen3 para revisar.")
    fija, adaptativa = resultados
    rutas = lambda fila: [(i["aeropuerto"], i["ida"], i["vuelta"]) for i in fila[1]]
    if rutas(fija) == rutas(adaptativa):
        st.info("Ambos métodos consultaron las mismas opciones. Esta ejecución no demuestra una ventaja del replanteamiento.")
    elif all(fila["Mejor coste del grupo"] == "Sin precio completo" for fila in filas):
        st.info("Los métodos probaron opciones distintas. Ninguno obtuvo un total con impuestos confirmados.")
    elif filas[0]["Mejor coste del grupo"] == filas[1]["Mejor coste del grupo"]:
        st.info("Los métodos consultaron opciones distintas y obtuvieron el mismo mejor coste.")
    st.subheader("Cómo cambió la búsqueda del agente")
    resumen = []
    for numero, intento in enumerate(adaptativa[1], 1):
        resumen.append({
            "Paso": numero,
            "Consulta": f"{CIUDADES[intento['aeropuerto']]} · {intento['ida']}",
            "Resultado observado": diagnosticar(intento, presupuesto),
            "Siguiente decisión": intento.get("siguiente_decision", "Fin de los intentos disponibles"),
        })
    st.table(resumen)
    if len(resultados[0][1]) < 2:
        st.info("Qwen3 solo propuso una búsqueda. En este caso no hubo un segundo intento que replantear.")
    for nombre, _, _, traza in resultados:
        with st.expander(f"Ver decisiones · {nombre}"):
            mostrar_traza(traza)


def formatear_paso(numero, paso):
    rol, separador, mensaje = paso.partition("] ")
    if rol.startswith("[") and separador:
        return f"**{numero}. {rol[1:]}**  \n{mensaje}"
    return f"{numero}. {paso}"


def mostrar_traza(registro, paso_a_paso=False):
    """Reproduce la traza original en orden, incluidos los guardados anteriores."""
    hasta = len(registro)
    if paso_a_paso and hasta > 1:
        hasta = st.slider("Último paso visible", 1, hasta, 1, help="Avanza para ver qué recibió cada agente y qué hizo después.")
        st.info(registro[hasta - 1])
    with st.container(height=320 if hasta > 5 else "content"):
        for numero, paso in enumerate(registro[:hasta], 1):
            st.markdown(formatear_paso(numero, paso))


def mostrar_demo_replanteamiento():
    ruta = Path(__file__).resolve().parents[1] / "evals" / "demostraciones_20261116T003418Z-8cfcfb89.json"
    with ruta.open(encoding="utf-8") as archivo:
        informe = json.load(archivo)
    caso = next(c for c in informe["casos"] if c["id"] == "demo-20261116T003418Z-8cfcfb89-2")
    _, observaciones, planes, registro = caso["resultados"][1]
    st.info("Ejecución grabada de Qwen3:4b del 16 de noviembre de 2026 con tarifas simuladas. "
            "Puedes recorrer las decisiones sin iniciar Ollama ni consultar las APIs.")
    st.write("El equipo revisó primero las fechas de Madrid y después cambió a Barcelona. "
             "El total bajó de 668 € a 500 €, dentro del presupuesto de 600 €.")
    st.table([
        {
            "Destino": CIUDADES[intento["aeropuerto"]],
            "Fechas": f"{intento['ida']} a {intento['vuelta']}",
            "Transporte": f"{intento['vuelo']:.0f} €",
            "Alojamiento": f"{intento['alojamiento']:.0f} €",
            "Total": f"{intento['total']:.0f} €",
            "Respecto a 600 €": f"{intento['total'] - caso['presupuesto']:+.0f} €",
        }
        for intento in observaciones
    ])
    for plan in planes:
        for campo in ("ida_fecha", "vuelta_fecha"):
            plan[campo] = date.fromisoformat(plan[campo])
    resultado = planes, registro, observaciones[0]["total"], caso["presupuesto"], caso["origen"], caso["adultos"], 0, caso["id"]
    mostrar_resultado(resultado, demostracion=True, ficticia=True, paso_a_paso=True)


def mostrar_demostraciones(origen_demo):
    if origen_demo == "Comparaciones guardadas":
        comparaciones = DatosViaje().comparaciones_guardadas()
        if not comparaciones:
            st.info("Aún no hay comparaciones guardadas.")
            return

        reales = [datos for _, datos in comparaciones if len(datos) > 2 and not datos[2]]
        if reales:
            st.subheader("Balance de las comparaciones reales guardadas")
            balance = Counter(balance_comparacion(datos[0], datos[1])["categoria"] for datos in reales)
            st.table([{"Resultado": etiqueta, "Comparaciones": cantidad} for etiqueta, cantidad in balance.items()])
            st.caption("Primero se comprueba si se consiguió un viaje dentro del presupuesto. "
                       "El balance solo resume los casos que decidiste guardar, no una muestra representativa de todos los viajes.")

        def etiqueta_comparacion(indice):
            fecha, resultado = comparaciones[indice]
            limite = resultado[1]
            return f"Comparación {len(comparaciones) - indice} · {limite} € de grupo · {fecha} UTC"

        indice = st.selectbox("Comparación guardada", range(len(comparaciones)), format_func=etiqueta_comparacion)
        mostrar_comparacion(*comparaciones[indice][1])
        return
    st.info("Estás viendo resultados guardados. Los precios y la disponibilidad corresponden a la consulta original.")
    demostraciones = DatosViaje().demostraciones()
    if not demostraciones:
        st.write("Aún no hay búsquedas guardadas. Haz una búsqueda real y pulsa «Guardar esta búsqueda para la demo».")
        return

    def etiqueta(indice):
        fecha, resultado = demostraciones[indice]
        simulada = any(paso.startswith("DEMO FICTICIA ·") for paso in resultado[1])
        prefijo = "Simulación · " if simulada else ""
        return f"{prefijo}{CIUDADES[resultado[4]]} · {resultado[5]} adultos · {resultado[3]} € de grupo · {fecha} UTC"

    indice = st.selectbox("Búsqueda guardada", range(len(demostraciones)), format_func=etiqueta)
    resultado = demostraciones[indice][1]
    simulada = any(paso.startswith("DEMO FICTICIA ·") for paso in resultado[1])
    if simulada:
        st.warning("Búsqueda simulada con Qwen3 local: vuelos, alojamientos y precios ficticios. No son ofertas reservables.")
    mostrar_resultado(resultado, demostracion=True, ficticia=simulada)


def mostrar_resultado(resultado, demostracion=False, ficticia=False, paso_a_paso=False, mostrar_registro=True):
    planes, registro, primer_total, limite, salida, personas, margen, busqueda = resultado
    if registro and mostrar_registro:
        st.subheader("Trabajo del equipo de agentes")
        st.caption("Sigue los encargos de Coordinación, las decisiones de los especialistas y los datos que devuelven.")
        mostrar_traza(registro, paso_a_paso=paso_a_paso)
    planes = sorted(planes, key=lambda plan: plan["total"])
    st.subheader(f"Opciones desde {CIUDADES[salida]}")
    maximo = limite + margen
    st.caption(f"{personas} adultos · presupuesto del grupo: {limite} € · máximo con margen: {maximo} €")
    descartados = [plan for plan in planes if plan["total"] > maximo]
    planes = [plan for plan in planes if plan["total"] <= maximo]
    provisionales = [plan for plan in planes if not plan.get("impuestos_confirmados", True)]
    planes = [plan for plan in planes if plan.get("impuestos_confirmados", True)]
    validos = [plan for plan in planes if plan["total"] <= limite]
    if validos and not any(plan.get("salida", salida) == salida and not plan.get("preferencias_omitidas")
                           for plan in validos):
        st.info("No encontramos un plan viable con las condiciones iniciales. Estas alternativas indican qué se cambió.")
    if not validos and planes:
        coste = planes[0]["total"]
        if coste <= limite + margen:
            st.info("Encontramos una alternativa dentro del margen que indicaste. Puedes decidir si aceptas el aumento.")
        st.warning(f"La opción comprobada más barata cuesta {coste:.2f} €, "
                   f"{coste - limite:.2f} € por encima del presupuesto. "
                   "¿Quieres cambiar el presupuesto o probar otras fechas? Puedes hacerlo en el formulario.")
        st.markdown("**Alternativas comprobadas fuera de presupuesto**")
    elif not validos and descartados and not provisionales:
        st.info("No encontramos un viaje dentro de tu máximo. Las ofertas que lo superan se descartaron.")
    elif not validos and not provisionales:
        st.info("No encontramos un viaje con total confirmado dentro del máximo en las consultas realizadas. "
                "En el detalle puedes ver si faltan ofertas o si los vuelos comprobados ya superaban el límite.")
        if salida == "LEN":
            st.caption("¿Te serviría salir desde Valladolid o Madrid? Puedes elegir otro aeropuerto en el formulario. "
                       "El precio mostrado no incluye el traslado desde León.")
        else:
            st.caption("¿Puedes ampliar las fechas o salir desde otro aeropuerto? Puedes ajustar el formulario.")
    for indice, plan in enumerate((validos or planes)[:3]):
        with st.container(key=f"viajesibi_card_resultado_{indice}"):
            mostrar_plan(plan, salida, personas, limite, ficticia)
    if not validos and provisionales:
        st.markdown("**Alternativas con impuestos pendientes de confirmar**")
        for indice, plan in enumerate(provisionales[:3]):
            with st.container(key=f"viajesibi_card_provisional_{indice}"):
                mostrar_plan(plan, salida, personas, limite, ficticia)
    mostrados = (validos or planes)[:3] + (provisionales[:3] if not validos else [])
    if not demostracion and any(plan.get("salida", salida) != salida for plan in mostrados):
        aprender_salida(salida, busqueda)
    if not ficticia:
        st.caption("Precios de la consulta. Comprueba la disponibilidad y el importe final antes de reservar. "
                   "El presupuesto comparado cubre solo transporte y alojamiento.")
    with st.expander("Qué aportó revisar alternativas"):
        st.caption("Este resumen compara con detenerse en la primera propuesta. En Evaluación puedes comparar un agente con el equipo.")
        if not validos:
            st.write("No hay un viaje con total confirmado dentro del presupuesto entre las opciones consultadas.")
        elif primer_total is None or primer_total > limite:
            st.write(f"La primera propuesta no dio un plan válido. Al seguir buscando, "
                     f"encontramos {len(validos)} opciones dentro del presupuesto.")
        elif primer_total > planes[0]["total"]:
            ahorro = primer_total - planes[0]["total"]
            st.write(f"La mejor alternativa comprobada cuesta {ahorro:.2f} € menos que "
                     f"la primera propuesta ({primer_total:.2f} €).")
        else:
            st.write("La primera propuesta ya era la más económica entre las consultadas.")



def mostrar_plan(plan, salida, personas, limite, ficticia):
    with st.container(border=True):
        ida, vuelta = plan["ida_fecha"], plan["vuelta_fecha"]
        salida_real = plan.get("salida", salida)
        impuestos = plan.get("impuestos_confirmados", True)
        st.subheader(f"{plan['ciudad']} · {plan['total']:.2f} €")
        if salida_real != salida:
            st.info(f"Salida alternativa: {CIUDADES[salida_real]}. El traslado desde {CIUDADES[salida]} queda fuera del precio.")
        if plan.get("preferencias_omitidas"):
            st.caption("Preferencias flexibilizadas: " + ", ".join(plan["preferencias_omitidas"]))
        st.write(f"{ida:%d/%m/%Y} a {vuelta:%d/%m/%Y} · {plan['nombre']}")
        if plan.get("estancia_entrada") and plan.get("estancia_salida"):
            st.caption(f"Alojamiento: entrada {plan['estancia_entrada']} · salida {plan['estancia_salida']} "
                       f"· {plan['noches_alojamiento']} noches. Fechas locales del destino.")
        if not impuestos:
            st.caption("Total provisional. Confirma los impuestos de la estancia y el importe final antes de decidir.")
        elif plan["total"] > limite:
            st.caption(f"{plan['total'] - limite:.2f} € por encima de tu límite.")
        medio = plan.get("medio_transporte", "avion")
        st.caption("Transporte y alojamiento: importes para todo el grupo.")
        transporte, hotel, persona = st.columns(3)
        transporte.metric(f"Transporte · {MEDIOS_TRANSPORTE[medio]}", f"{plan['vuelo']:.2f} €")
        hotel.metric("Alojamiento", f"{plan['alojamiento']:.2f} €")
        persona.metric("Total por persona", f"{plan['total'] / personas:.2f} €")
        nota = plan.get("nota_alojamiento")
        if isinstance(nota, (int, float)) and 0 < nota <= 5:
            st.caption(f"Valoración de huéspedes: {nota:g} de 5.")
        st.markdown("**Por qué se muestra esta opción**")
        explicaciones = explicar_opcion(plan, salida, limite)
        st.write(explicaciones[0])
        with st.expander("Ver preferencias y condiciones de esta opción"):
            for explicacion in explicaciones[1:]:
                st.write(explicacion)
        numeros = []
        with st.expander("Ver trayectos de ida y vuelta"):
            for etiqueta, tramos in (("Ida", plan["ida"]), ("Vuelta", plan["vuelta"])):
                st.markdown(f"**{etiqueta}**")
                for tramo in tramos:
                    partida = tramo.get("departure_station", tramo.get("departure_airport", {}))
                    llegada = tramo.get("arrival_station", tramo.get("arrival_airport", {}))
                    numero = tramo.get("flight_number", "")
                    numeros.append(numero)
                    st.text(f"{tramo.get('operador', tramo.get('airline', ''))} {numero} · "
                            f"{partida.get('name', partida.get('id', ''))} {partida.get('time', '')}"
                            f" → {llegada.get('name', llegada.get('id', ''))} {llegada.get('time', '')}")
        if ficticia:
            return
        vuelo, estancia = st.columns(2)
        fechas = f"{ida.isoformat()} a {vuelta.isoformat()}"
        consulta_vuelo = f"vuelos {salida_real} {plan['ciudad']} {fechas} {personas} adultos {' '.join(numeros)}"
        fechas_hotel = f"{plan.get('estancia_entrada', ida.isoformat())} a {plan.get('estancia_salida', vuelta.isoformat())}"
        consulta_hotel = f"{plan['nombre']} {plan['ciudad']} {fechas_hotel} {personas} adultos"
        enlace = plan.get("enlace_vuelos")
        if medio == "avion":
            if enlace:
                vuelo.link_button("Abrir ruta y fechas en Google Flights", enlace)
            else:
                vuelo.link_button("Buscar los datos del vuelo", "https://www.google.com/search?" + urlencode({"q": consulta_vuelo}))
        else:
            for etiqueta, tramos in (("ida", plan["ida"]), ("vuelta", plan["vuelta"])):
                enlace = tramos[0].get("enlace_consulta")
                if enlace:
                    vuelo.link_button(f"Comprobar {etiqueta} en Omio", enlace)
            st.caption("Tarifas publicadas por API.SH / Omio. Confirma cargos y total final antes de reservar.")
        estancia.link_button("Comprobar alojamiento", "https://www.google.com/travel/hotels?" + urlencode({"q": consulta_hotel}))
        st.caption("Los enlaces abren una búsqueda con los datos del plan. El precio puede cambiar.")


def aprender_salida(origen, busqueda):
    if st.button("Para este viaje prefiero mantener mi aeropuerto"):
        total = DatosViaje().registrar_rechazo_salida(origen, busqueda)
        st.session_state.rechazo_salida = (busqueda, total)
    rechazo = st.session_state.get("rechazo_salida")
    if not rechazo or rechazo[0] != busqueda:
        return
    total = rechazo[1]
    st.caption(f"Has descartado un cambio de aeropuerto desde {CIUDADES[origen]} en {total} búsquedas.")
    if total >= 2 and not st.session_state.get("fijar_salida"):
        def confirmar():
            perfil = {**st.session_state.perfil_ofertas, "origen": origen, "origen_fijo": True}
            DatosViaje().guardar_prioridades_ofertas(perfil)
            st.session_state.perfil_ofertas = perfil
            st.session_state.fijar_salida = True

        st.button(f"Recordar que prefiero salir desde {CIUDADES[origen]}", on_click=confirmar)
