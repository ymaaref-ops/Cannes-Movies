"""
Complément du site : affiche et titre français des 97 Palmes d'or.

Le scraping du projet est fait par scraping/cannes_scraper.py (Léo). Ce petit script ajoute seulement
les deux informations dont la page « Palmes d'or » a besoin, retirées du scraping principal car
elles ne servent à aucune analyse.

Lit les adresses des fiches dans donnees/cannes_films_clean.csv (films où palme_or est vrai),
ouvre chaque fiche du site du festival et écrit donnees/affiches_palmes.csv :
    url ; titre_fr ; affiche
`affiche` est l'adresse de l'image sur le site du festival : aucune image n'est copiée.
Une case vide veut dire que la fiche ne donne pas l'information.

Usage, depuis la racine du dépôt : python app/outils/affiches_palmes.py
"""
import base64
import csv
import html
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

DONNEES = Path(__file__).parents[2] / "donnees"


def lire_fiche(page: str) -> tuple[str, str]:
    """Renvoie (titre français, adresse de l'affiche) à partir du code HTML d'une fiche."""
    original = html.unescape(re.search(r'<h1[^>]*itemprop="name"[^>]*>(.*?)</h1>', page, re.S).group(1)).strip()
    onglet = html.unescape(re.search(r"<title>(.*?)</title>", page, re.S).group(1))
    # Le titre de l'onglet est « ORIGINAL (FRANÇAIS) - Festival de Cannes »
    reste = onglet.removesuffix(" - Festival de Cannes").strip().removeprefix(original).strip()
    titre_fr = reste[1:-1].strip() if reste.startswith("(") and reste.endswith(")") else ""
    image = re.search(r'<img[^>]*itemprop="image"[^>]*\ssrc="([^"]+)"', page)
    affiche = html.unescape(image.group(1)) if image else ""
    # Le nom du fichier est encodé (base64) à la fin de l'adresse ; « default-image » = pas d'affiche
    if b"default-image" in base64.b64decode(affiche.rsplit("/", 1)[-1] + "=="):
        affiche = ""
    return titre_fr, affiche


def scraper(url: str) -> tuple[str, str, str]:
    """Télécharge une fiche ; renvoie (url, titre français, adresse de l'affiche)."""
    reponse = requests.get(url, timeout=40, cookies={"wp-wpml_current_language": "fr"})
    reponse.raise_for_status()
    return url, *lire_fiche(reponse.text)


def main() -> None:
    """Relit les fiches des 97 Palmes d'or et écrit donnees/affiches_palmes.csv."""
    with open(DONNEES / "cannes_films_clean.csv", encoding="utf-8-sig", newline="") as f:
        urls = [film["url"] for film in csv.DictReader(f, delimiter=";") if film["palme_or"] == "True"]
    with ThreadPoolExecutor(4) as equipe:  # 4 pages à la fois, pour ménager le site
        lignes = list(equipe.map(scraper, urls))
    with open(DONNEES / "affiches_palmes.csv", "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter=";").writerows([("url", "titre_fr", "affiche"), *lignes])
    print(f"{len(lignes)} fiches, {sum(bool(l[2]) for l in lignes)} affiches, {sum(bool(l[1]) for l in lignes)} titres français")


if __name__ == "__main__":
    main()
