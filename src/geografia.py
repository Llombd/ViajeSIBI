"""Cobertura geográfica explícita; no se infiere el país a partir del texto del modelo."""
from src.transporte import CIUDADES_ESPANA, validar_medios

AMBITOS = {
    "cualquiera": "Sin preferencia",
    "nacional": "Nacional · mismo país de salida",
    "europa": "Europa",
    "internacional": "Internacional · otro país",
    "fuera_europa": "Fuera de Europa",
}
# Se conservan los dos ámbitos antiguos para interpretar criterios ya guardados.
AMBITOS_VISIBLES = ("cualquiera", "nacional", "internacional")
CONTINENTES = {"cualquiera": "Sin preferencia", "europa": "Europa", "asia": "Asia",
               "america": "América", "africa": "África", "oceania": "Oceanía"}
from src.destinos import PAISES, CONTINENTE_DESTINO
EUROPA = frozenset(c for c in PAISES if CONTINENTE_DESTINO[c] == "europa")


def destinos_del_ambito(origen, ambito="cualquiera", medios=("avion",), continente="cualquiera"):
    if origen not in PAISES or ambito not in AMBITOS or continente not in CONTINENTES:
        raise ValueError("Origen, ámbito o continente no disponible.")
    medios = validar_medios(medios)
    destinos = set(PAISES) - {origen}
    if ambito == "nacional":
        destinos = {c for c in destinos if PAISES[c] == PAISES[origen]}
    elif ambito == "internacional":
        destinos = {c for c in destinos if PAISES[c] != PAISES[origen]}
    elif ambito == "europa":
        destinos &= EUROPA
    elif ambito == "fuera_europa":
        destinos -= EUROPA
    if continente != "cualquiera":
        destinos = {c for c in destinos if CONTINENTE_DESTINO[c] == continente}
    if "avion" not in medios:
        # La integración terrestre actual solo cubre servicios nacionales españoles.
        destinos &= CIUDADES_ESPANA if origen in CIUDADES_ESPANA else set()
    return frozenset(destinos)
