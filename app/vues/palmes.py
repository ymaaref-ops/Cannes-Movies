"""Page Palmes d'or : le mur des affiches."""
from html import escape
from typing import NamedTuple

import pandas as pd
import streamlit as st

from affichage import arreter_si_vide, style
from calculs import donnees
from calculs.donnees import INCONNUE


def _carte(film: NamedTuple) -> str:
    """Une affiche et sa légende ; le clic ouvre la fiche du film sur le site du festival."""
    titre = escape(film.titre_fr or film.titre)
    image = (f'<img class="affiche" src="{escape(film.affiche)}" alt="Affiche de {titre}" loading="lazy">'
             if film.affiche else '<div class="affiche absente">Affiche absente</div>')
    original = f'<p class="original">{escape(film.titre)}</p>' if film.titre_fr else ""
    real = escape(film.realisateurs.replace(" | ", ", ")) if isinstance(film.realisateurs, str) else "Réalisateur non indiqué"
    pays = "Nationalité non indiquée" if film.nationalite == INCONNUE else escape(film.nationalite)
    return (f'<a href="{escape(film.url)}" target="_blank" rel="noopener">{image}<p class="annee">{film.annee}</p>'
            f'<p class="titre">{titre}</p>{original}<p class="real">{real}</p><p class="pays">{pays}</p></a>')


def afficher(films: pd.DataFrame) -> None:
    """Affiche les affiches, filtrées par période et par nationalité."""
    palmes = donnees.palmes(films)
    st.title(f"Les {len(palmes)} Palmes d'or")
    periode = st.pills("Période", ["Toutes", *sorted(palmes["decennie"].unique(), reverse=True)], default="Toutes")
    compte = palmes["nationalite"].value_counts()
    choix = st.selectbox("Nationalité du réalisateur", ["Toutes", *compte.index], width=320,
                         format_func=lambda n: n if n == "Toutes" else f"{n} ({compte[n]})")
    if periode not in ("Toutes", None):
        palmes = palmes[palmes["decennie"] == periode]
    if choix != "Toutes":
        palmes = palmes[palmes["nationalite"] == choix]
    arreter_si_vide(palmes, "Choisis une autre période ou une autre nationalité.")
    style("palmes.css")
    st.html('<div class="mur">' + "".join(_carte(f) for f in palmes.itertuples()) + "</div>")
    st.caption("Avant 1955 et de 1964 à 1974, la récompense suprême s'appelait « Grand Prix » : elle est comptée ici. "
               "Plusieurs films peuvent être primés la même année (11 en 1946). "
               "Pas de Palme d'or en 1947 (prix par catégorie), 1948 et 1950 (pas de festival), "
               "1968 (festival interrompu) et 2020 (festival annulé). "
               "Affiches : site du Festival de Cannes, droits réservés à leurs auteurs.")
