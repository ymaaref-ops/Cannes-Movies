"""Outils d'affichage partagés par les pages : nombres, gabarits HTML et CSS, messages."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

GABARITS = Path(__file__).parent / "gabarits"


def nombre(n: float, decimales: int = 0) -> str:
    """4544 → '4 544' ; 49.93 → '49,9'."""
    return f"{n:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def style(fichier: str) -> None:
    """Applique une feuille CSS du dossier gabarits/ à la page."""
    st.html(GABARITS / fichier)


def remplir(fichier: str, valeurs: dict) -> str:
    """Lit une page HTML du dossier gabarits/ et remplace ses repères /*NOM*/ par les données."""
    page = (GABARITS / fichier).read_text(encoding="utf-8")
    for repere, valeur in valeurs.items():
        page = page.replace(f"/*{repere}*/", json.dumps(valeur, ensure_ascii=False).replace("</", "<\\/"))
    return page


def chiffres(table: pd.DataFrame, noms_colonnes: dict[str, str]) -> None:
    """Les données du graphique en tableau, pour les lire ou les copier."""
    with st.expander("Voir les chiffres"):
        st.dataframe(table.rename(columns=noms_colonnes), hide_index=True,
                     column_config={"Part (%)": st.column_config.NumberColumn(format="%.1f")})


def arreter_si_vide(films: pd.DataFrame, conseil: str = "Élargis la période ou retire une section dans les filtres.") -> None:
    """Arrête la page avec une consigne claire si les filtres ne laissent aucun film."""
    if films.empty:
        st.info(f"Aucun film ne correspond à ces filtres. {conseil}")
        st.stop()
