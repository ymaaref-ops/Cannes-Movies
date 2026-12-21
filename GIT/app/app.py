"""Point d'entrée du site « Cannes 1946-2026 ». Lancer depuis la racine du dépôt : streamlit run app/app.py

Ce fichier ne gère que le menu et les filtres : chaque page est dans vues/, chaque calcul dans calculs/.
"""
import pandas as pd
import streamlit as st

from affichage import style
from calculs.donnees import DERNIERE_ANNEE, PREMIERE_ANNEE, charger
from calculs.statistiques import filtrer
from vues import fiabilite, genres, globe, nationalites, palmes, sections

FORMATS = {"Tous": None, "Longs métrages": "long", "Courts métrages": "court"}
PAGES_AVEC_FILTRES = ("Nationalités", "Genres", "Fiabilité")  # les autres pages ont leurs propres réglages


@st.cache_data
def films_du_festival() -> pd.DataFrame:
    """Le tableau des films, lu une seule fois puis gardé en mémoire."""
    return charger()


def barre_filtres(films: pd.DataFrame) -> tuple[pd.DataFrame, tuple[int, int]]:
    """Affiche les filtres à gauche ; renvoie les films retenus et la période choisie."""
    with st.sidebar:
        st.header("Filtres")
        periode = st.slider("Période", PREMIERE_ANNEE, DERNIERE_ANNEE, (PREMIERE_ANNEE, DERNIERE_ANNEE))
        # Choix du groupe : l'analyse principale porte sur les longs métrages, les courts restent en filtre
        format_film = FORMATS[st.radio("Format", list(FORMATS), index=1)]
        choix = st.multiselect("Sections", sorted(films["section"].unique()), placeholder="Toutes")
        premiere = st.toggle("Chaque film compté une seule fois", value=True, key="premiere",
                             help="Compte chaque film l'année de sa première présentation : les copies restaurées, "
                                  "hommages et autres ressorties sont retirés.")
    return filtrer(films, periode, format_film, choix, premiere), periode


def main() -> None:
    """Construit le menu, applique les filtres, puis affiche la page demandée."""
    st.set_page_config(page_title="Cannes 1946-2026", page_icon="🌴", layout="wide")
    style("commun.css")
    films = films_du_festival()
    selection, periode = films, (PREMIERE_ANNEE, DERNIERE_ANNEE)

    # lambda : la page ne s'exécute qu'à page.run(), une fois les filtres connus
    page = st.navigation([
        st.Page(lambda: globe.afficher(films), title="Globe", url_path="globe", default=True),
        st.Page(lambda: nationalites.afficher(selection, periode), title="Nationalités", url_path="nationalites"),
        st.Page(lambda: sections.afficher(films), title="Sections", url_path="sections"),
        st.Page(lambda: genres.afficher(selection), title="Genres", url_path="genres"),
        st.Page(lambda: palmes.afficher(films), title="Palmes d'or", url_path="palmes"),
        st.Page(lambda: fiabilite.afficher(selection, films), title="Fiabilité", url_path="fiabilite"),
    ], position="top")
    if page.title in PAGES_AVEC_FILTRES:
        selection, periode = barre_filtres(films)
    page.run()


if __name__ == "__main__":
    main()
