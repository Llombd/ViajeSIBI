"""Evalúa el mismo procedimiento que la web, con Qwen3 y ofertas ficticias."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
from time import monotonic

from src.agent import ClienteOllama, ErrorOllama
from src.balance_comparacion import medir_resultado
from src.comparar_equipo import comparar_un_agente_y_equipo
from src.demo_ofertas import consultar_catalogo_ficticio
from src.ofertas_reales import ErrorOfertas

# Se conservan los encargos anteriores: no se eligen casos después de ver el resultado.
CASOS = (("VLC", 600, "cultura"), ("LEN", 500, "gastronomía"), ("BIO", 700, "museos"))
FECHAS = [(date(2027, 3, 2), date(2027, 3, 5)), (date(2027, 3, 9), date(2027, 3, 12))]


def medir_caso(cliente, proveedor, origen, presupuesto, gustos):
    cache = {}
    def consultar(parametros):
        clave = json.dumps(parametros, sort_keys=True)
        if clave not in cache:
            cache[clave] = proveedor(parametros)
        return cache[clave]
    inicio = monotonic()
    resultados = comparar_un_agente_y_equipo(
        cliente, consultar, origen, FECHAS, gustos, 2, presupuesto)
    caso = dict(origen=origen, presupuesto=presupuesto, gustos=gustos,
                consultas_proveedor_distintas=len(cache), segundos=round(monotonic()-inicio, 2))
    for clave, fila in zip(("un_agente", "equipo"), resultados):
        medida = medir_resultado(fila, presupuesto)
        caso[clave] = dict(total=medida["total"], viable=medida["viable"], consultas=medida["consultas"],
                           llamadas_modelo=medida["llamadas_modelo"], planes=fila[2],
                           observaciones=fila[1], traza=fila[3])
    return caso


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", required=True)
    args = parser.parse_args()
    salida = Path(args.salida)
    if salida.exists():
        parser.error("El informe ya existe. Elige otro nombre para conservar la evidencia anterior.")
    informe = dict(fecha_utc=datetime.now(timezone.utc).isoformat(), modelo="qwen3:4b",
                   datos="ficticios", limites={"consultas_datos_por_metodo":12, "destinos_fechas":3},
                   protocolo="Mismo procedimiento que la web; primero agente único y después equipo; caché compartida.",
                   casos=[], codigo_sha256={n:hashlib.sha256(Path(n).read_bytes()).hexdigest()
                      for n in ("src/comparar_equipo.py", "src/equipo_viaje.py", "src/seleccion_viaje.py",
                                "src/demo_ofertas.py", "src/ofertas_reales.py", "evals/evaluar_equipo.py")})
    errores = 0
    for origen, presupuesto, gustos in CASOS:
        print(origen, "ejecutando comparación", flush=True)
        try:
            caso = medir_caso(ClienteOllama(), consultar_catalogo_ficticio, origen, presupuesto, gustos)
            for metodo in ("un_agente", "equipo"):
                r = caso[metodo]
                print(origen, metodo, r["total"], r["consultas"], r["llamadas_modelo"], flush=True)
        except (ErrorOllama, ErrorOfertas) as error:
            errores += 1
            caso = dict(origen=origen, presupuesto=presupuesto, gustos=gustos, error=str(error))
            print(origen, "comparación incompleta:", error, flush=True)
        informe["casos"].append(caso)
        salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2, default=str)+"\n")
    print("Informe", salida, flush=True)
    if errores:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
