"""Les pays : contours de la carte, codes et noms utilisés par le site du festival."""
import json
from pathlib import Path

import pandas as pd

RESSOURCES = Path(__file__).parent.parent / "ressources"

# Frontières : Natural Earth, échelle 1:110 m (domaine public), allégé
FRONTIERES = json.loads((RESSOURCES / "frontieres.geojson").read_text(encoding="utf-8"))

# Territoires trop petits pour cette carte : affichés comme des points
PETITS = {
    "AND": {"nom": "Andorre", "continent": "Europe", "lat": 42.5, "lng": 1.5},
    "HKG": {"nom": "Hong-Kong", "continent": "Asia", "lat": 22.3, "lng": 114.2},
    "MCO": {"nom": "Monaco", "continent": "Europe", "lat": 43.7, "lng": 7.4},
    "MLT": {"nom": "Malte", "continent": "Europe", "lat": 35.9, "lng": 14.4},
    "MYT": {"nom": "Mayotte", "continent": "Africa", "lat": -12.8, "lng": 45.2},
    "SGP": {"nom": "Singapour", "continent": "Asia", "lat": 1.35, "lng": 103.8},
}
PAYS = {f["properties"]["code"]: f["properties"] for f in FRONTIERES["features"]} | PETITS

# Noms du site de Cannes qui diffèrent de ceux de la carte
AUTRES_NOMS = {
    "Arabie Saoudite": "SAU",
    "Bélarus": "BLR",
    "Fédération de Russie": "RUS",
    "Iraq": "IRQ",
    "L'ex-République Yougoslave de Macédoine": "MKD",
    "Libéria": "LBR",
    "Myanmar": "MMR",
    "Nigéria": "NGA",
    "République Arabe Syrienne": "SYR",
    "République Centrafricaine": "CAF",
    "République Démocratique du Congo": "COD",
    "République Populaire Démocratique de Corée": "PRK",
    "République Tchèque": "CZE",
    "République de Moldova": "MDA",
    "Viet Nam": "VNM",
    "Émirats Arabes Unis": "ARE",
}
CODES = {p["nom"]: code for code, p in PAYS.items()} | AUTRES_NOMS


def code_pays(nom: str) -> str | None:
    """'Fédération de Russie' → 'RUS' ; nom absent de la carte → None."""
    return CODES.get(nom)


# Code à 3 lettres (carte) → code à 2 lettres (drapeaux flag-icons), pour les pays présents dans les données
_codes = """
AFG af AGO ao ALB al AND ad ARG ar ARM am AUS au AUT at AZE az BEL be BFA bf BGD bd BGR bg BIH ba BOL bo BRA br
CAN ca CHE ch CHL cl CHN cn CIV ci CMR cm COD cd COG cg COL co CRI cr CUB cu CYP cy CZE cz DEU de DNK dk DZA dz
ECU ec EGY eg ESP es EST ee ETH et FIN fi FRA fr GBR gb GEO ge GHA gh GNB gw GRC gr GTM gt HKG hk HRV hr HTI ht
HUN hu IDN id IND in IRL ie IRN ir IRQ iq ISL is ISR il ITA it JPN jp KAZ kz KEN ke KGZ kg KHM kh KOR kr KOS xk
LBN lb LKA lk LTU lt LUX lu LVA lv MAR ma MDA md MEX mx MKD mk MLI ml MNG mn MRT mr MYS my MYT yt NLD nl NOR no
NPL np NZL nz PAK pk PER pe PHL ph POL pl PRI pr PRT pt PRY py PSX ps ROU ro RUS ru RWA rw SAU sa SDN sd SEN sn
SGP sg SRB rs SVK sk SVN si SWE se SYR sy TCD td THA th TUN tn TUR tr TWN tw UKR ua URY uy USA us VEN ve VNM vn
YEM ye ZAF za ZMB zm
""".split()
ISO2 = dict(zip(_codes[::2], _codes[1::2]))


def liste_pays(texte: str | float) -> list[str]:
    """'France, Belgique' → ['France', 'Belgique'] ; vide → []."""
    return [p.strip() for p in str(texte).split(",") if p.strip()] if pd.notna(texte) else []
