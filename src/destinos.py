"""Ciudades y aeropuertos configurados. No contiene tarifas ni gustos atribuidos."""
# Código IATA: (ciudad mostrada, país ISO, continente).
DESTINOS = {
    "MAD": ("Madrid", "ES", "europa"), "VLC": ("Valencia", "ES", "europa"),
    "BCN": ("Barcelona", "ES", "europa"), "SVQ": ("Sevilla", "ES", "europa"),
    "AGP": ("Málaga", "ES", "europa"), "BIO": ("Bilbao", "ES", "europa"),
    "ALC": ("Alicante", "ES", "europa"), "LEI": ("Almería", "ES", "europa"),
    "SCQ": ("Santiago de Compostela", "ES", "europa"), "LEN": ("León", "ES", "europa"),
    "OVD": ("Asturias", "ES", "europa"), "VLL": ("Valladolid", "ES", "europa"),
    "OPO": ("Oporto, Portugal", "PT", "europa"), "LIS": ("Lisboa, Portugal", "PT", "europa"),
    "FCO": ("Roma, Italia", "IT", "europa"), "CDG": ("París, Francia", "FR", "europa"),
    "AMS": ("Ámsterdam, Países Bajos", "NL", "europa"), "BRU": ("Bruselas, Bélgica", "BE", "europa"),
    "BER": ("Berlín, Alemania", "DE", "europa"), "PRG": ("Praga, Chequia", "CZ", "europa"),
    "VIE": ("Viena, Austria", "AT", "europa"), "BUD": ("Budapest, Hungría", "HU", "europa"),
    "ATH": ("Atenas, Grecia", "GR", "europa"), "CPH": ("Copenhague, Dinamarca", "DK", "europa"),
    "DUB": ("Dublín, Irlanda", "IE", "europa"),
    "NRT": ("Tokio, Japón", "JP", "asia"), "BKK": ("Bangkok, Tailandia", "TH", "asia"),
    "SIN": ("Singapur", "SG", "asia"), "ICN": ("Seúl, Corea del Sur", "KR", "asia"),
    "DXB": ("Dubái, Emiratos Árabes Unidos", "AE", "asia"), "DEL": ("Nueva Delhi, India", "IN", "asia"),
    "JFK": ("Nueva York, Estados Unidos", "US", "america"), "MEX": ("Ciudad de México, México", "MX", "america"),
    "YYZ": ("Toronto, Canadá", "CA", "america"), "BOG": ("Bogotá, Colombia", "CO", "america"),
    "EZE": ("Buenos Aires, Argentina", "AR", "america"), "GIG": ("Río de Janeiro, Brasil", "BR", "america"),
    "RAK": ("Marrakech, Marruecos", "MA", "africa"), "CAI": ("El Cairo, Egipto", "EG", "africa"),
    "CPT": ("Ciudad del Cabo, Sudáfrica", "ZA", "africa"),
    "SYD": ("Sídney, Australia", "AU", "oceania"), "AKL": ("Auckland, Nueva Zelanda", "NZ", "oceania"),
}
CIUDADES = {c: d[0] for c, d in DESTINOS.items()}
PAISES = {c: d[1] for c, d in DESTINOS.items()}
CONTINENTE_DESTINO = {c: d[2] for c, d in DESTINOS.items()}
