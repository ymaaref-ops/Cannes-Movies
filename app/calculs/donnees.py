"""Lecture des fichiers du groupe (dossier donnees/) et assemblage en un seul tableau."""
from pathlib import Path

import pandas as pd

from calculs.pays import PAYS, code_pays

DONNEES = Path(__file__).parents[2] / "donnees"
PREMIERE_ANNEE, DERNIERE_ANNEE = 1946, 2026
INCONNUE = "Inconnue"  # valeur écrite par Victor quand la nationalité manque


def decennie(annee: int) -> str:
    """1973 → '1970-1979' ; bornes réelles pour la première et la dernière période."""
    debut = annee // 10 * 10
    return f"{max(debut, PREMIERE_ANNEE)}-{min(debut + 9, DERNIERE_ANNEE)}"


def charger() -> pd.DataFrame:
    """Une ligne par film : fichier propre de Victor + genres de Noah, reliés par url."""
    films = pd.read_csv(DONNEES / "cannes_films_clean.csv", sep=";", encoding="utf-8-sig")
    genres = pd.read_csv(DONNEES / "genres_jev.csv", sep=";", encoding="utf-8-sig")
    films = films.merge(genres, on="url", how="left", validate="one_to_one")
    films["ressortie"] = films["ressortie"] == "oui"
    films["decennie"] = films["annee"].map(decennie)
    # Mêmes noms de pays que sur la carte : 'Fédération de Russie' → 'Russie'
    films["nationalite"] = films["nationalite"].map(lambda n: n if n == INCONNUE else PAYS[code_pays(n)]["nom"])
    return films


def palmes(films: pd.DataFrame) -> pd.DataFrame:
    """Les Palmes d'or, de la plus récente à la plus ancienne, avec titre français et affiche (outils/affiches_palmes.py)."""
    affiches = pd.read_csv(DONNEES / "affiches_palmes.csv", sep=";", encoding="utf-8-sig").fillna("")
    return (films[films["palme_or"]].merge(affiches, on="url", how="left", validate="one_to_one")
            .sort_values(["annee", "titre"], ascending=[False, True]))
