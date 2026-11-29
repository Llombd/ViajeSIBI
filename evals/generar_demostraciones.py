"""Ejecuta casos con Qwen3 local y los guarda para mostrarlos sin usar SerpApi.

Ejecutar desde la raíz: .venv/bin/python -B -m evals.generar_demostraciones
No seleccionamos solo los casos favorables al equipo.
"""
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
from time import monotonic
from uuid import uuid4

from src.agent import ClienteOllama
from src.comparar_equipo import comparar_un_agente_y_equipo
from src.datos_viaje import DatosViaje
from src.demo_ofertas import consultar_catalogo_ficticio
from src.balance_comparacion import balance_comparacion


# Condiciones fijadas antes de ejecutar. Las fechas incluyen días distintos
# de la semana para que el proveedor simulado pueda devolver precios distintos.
CASOS = [
    ("Presupuesto holgado", "VLC", 2, 1200, "cultura", [("2027-03-02", "2027-03-05"), ("2027-03-12", "2027-03-15")]),
    ("Presupuesto ajustado", "VLC", 2, 600, "cultura", [("2027-03-02", "2027-03-05"), ("2027-03-12", "2027-03-15")]),
    ("Presupuesto insuficiente", "LEN", 2, 100, "gastronomía", [("2027-04-06", "2027-04-09"), ("2027-04-16", "2027-04-19")]),
    ("Grupo de cuatro, cinco noches", "BIO", 4, 1800, "museos", [("2027-05-04", "2027-05-09"), ("2027-05-14", "2027-05-19")]),
]


def main():
    identificador = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    ruta = Path("evals") / f"demostraciones_{identificador}.json"
    informe = dict(modelo="qwen3:4b", datos="ficticios", fecha_utc=datetime.now(timezone.utc).isoformat(),
                   codigo_sha256={p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (
                       "src/equipo_viaje.py", "src/comparar_equipo.py", "src/demo_ofertas.py")}, casos=[])
    datos = DatosViaje()
    for numero, (titulo, origen, adultos, presupuesto, gustos, periodos) in enumerate(CASOS, 1):
        print(f"Caso {numero}/{len(CASOS)}: {titulo}. Ejecutando ambos métodos...", flush=True)
        fechas = [(date.fromisoformat(a), date.fromisoformat(b)) for a, b in periodos]
        inicio = monotonic()
        resultados = comparar_un_agente_y_equipo(
            ClienteOllama(), consultar_catalogo_ficticio, origen, fechas, gustos, adultos, presupuesto,
        )
        # El título y las condiciones viajan con la traza, también en SQLite.
        for _, _, _, traza in resultados:
            traza.insert(0, f"DEMO FICTICIA · {titulo} · {adultos} adultos · gustos: {gustos} · fechas: {periodos}")
        clave = f"demo-{identificador}-{numero}"
        datos.guardar_comparacion(clave, resultados, presupuesto, simulada=True)
        # Conservamos también la búsqueda completa del equipo (vuelos y hotel),
        # para enseñarla sin entrar en una comparación entre métodos.
        _, intentos, planes, traza = resultados[1]
        primero = next((i.get("total") for i in intentos if i.get("total") is not None), None)
        datos.guardar_demostracion((planes, traza, primero, presupuesto, origen, adultos, 0, clave + "-busqueda"))
        balance = balance_comparacion(resultados, presupuesto)
        informe["casos"].append(dict(id=clave, titulo=titulo, origen=origen, adultos=adultos,
            presupuesto=presupuesto, gustos=gustos, fechas=periodos, resultados=resultados,
            balance=balance, segundos=round(monotonic()-inicio, 2)))
        ruta.write_text(json.dumps(informe, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        print(balance["titulo"], flush=True)
        print(f"Guardado: {ruta}", flush=True)
    print("Disponibles en Demostraciones: búsquedas y comparaciones guardadas. No se ha usado SerpApi.", flush=True)


if __name__ == "__main__":
    main()
