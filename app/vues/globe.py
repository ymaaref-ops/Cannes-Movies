"""Page Globe : le globe plein écran. Toute la page est dans gabarits/globe.html, ici on lui donne ses données."""
import base64

import pandas as pd
import streamlit as st

from affichage import remplir, style
from calculs.pays import FRONTIERES, PETITS, RESSOURCES
from calculs.statistiques import donnees_accueil


@st.cache_data
def _page_remplie(_films: pd.DataFrame) -> str:
    """globe.html rempli avec ses données. Gardé en mémoire : le calcul prend environ 1 seconde.

    Le « _ » devant _films dit à Streamlit de ne pas comparer ce tableau à chaque visite : il ne change jamais.
    """
    drapeaux = base64.b64encode((RESSOURCES / "drapeaux.webp").read_bytes()).decode()
    return remplir("globe.html", {"DONNEES": donnees_accueil(_films), "FRONTIERES": FRONTIERES,
                                  "PETITS": PETITS, "DRAPEAUX": "data:image/webp;base64," + drapeaux})


def afficher(films: pd.DataFrame) -> None:
    """Affiche le globe et ses deux panneaux."""
    style("globe.css")
    st.iframe(_page_remplie(films), height="content")
