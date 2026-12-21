"""Page Sections : trois billets de cinéma, un par catégorie de sections."""
from html import escape

import pandas as pd
import streamlit as st

from affichage import nombre, style
from calculs.donnees import DERNIERE_ANNEE, PREMIERE_ANNEE
from calculs.statistiques import AUTRES_SECTIONS, categorie, fiches_sections

# Textes rédigés par nous : le site du festival n'explique pas ses sections dans les données récupérées
ROLES = {
    "En Compétition": ("La sélection principale du festival : ses films sont en lice pour la Palme d'or, mais aussi pour tous les "
                       "autres prix de la Compétition.",
                       "Palme d'or, Grand Prix, Prix du Jury, prix de la mise en scène, du scénario et "
                       "d'interprétation. Les courts métrages ont leur propre Palme d'or."),
    "Un Certain Regard": ("Une deuxième sélection, pour des films plus originaux et de nouveaux réalisateurs.",
                          "Prix Un Certain Regard, Prix du Jury et prix de la mise en scène de la section."),
    AUTRES_SECTIONS: ("Surtout des films montrés hors de la Compétition : films anciens, "
                        "avant-premières, films d'école.", "Surtout des prix réservés aux films d'école."),
}


@st.cache_data
def _fiches(_films: pd.DataFrame) -> list[dict]:
    """Les trois fiches, gardées en mémoire : le calcul prend environ 1,5 seconde (_films : voir vues/globe.py)."""
    return fiches_sections(_films)


def _billet(f: dict, rang: int, maximum: int) -> str:
    """Une section en billet de cinéma : le rôle et les plus présents à gauche, les chiffres sur le talon."""
    role, gain = ROLES[f["nom"]]
    barres = "".join(
        f'<span title="{a} : {n} film{"s" if n > 1 else ""}"><i style="height:{100 * n / maximum:.0f}%"></i></span>'
        for a in range(PREMIERE_ANNEE, DERNIERE_ANNEE + 1) for n in [f["annees"].get(a, 0)])

    def info(titre: str, valeurs: dict[str, float]) -> str:
        noms = "".join(f"<span>{escape(nom)} <b>{nombre(n)}</b></span>" for nom, n in valeurs.items())
        return f'<div class="info"><span>{titre}</span><div>{noms}</div></div>'

    familles = "".join(f'<span class="famille">{nom} <b>{nombre(n)}</b></span>' for nom, n in f["familles"].items())
    courts = f', {nombre(f["courts"])} courts' if f["courts"] else ""
    palmes = f'<p class="palmes">dont {f["palmes"]} Palmes d\'or</p>' if f["palmes"] else ""
    return (f'<div class="billet b{rang}"><div class="corps">'
            f'<div class="role"><p class="nom">{f["nom"]}</p><p>{role}</p></div>'
            f'<div class="info gain"><span>À gagner</span>{gain}</div>'
            + info("Pays les plus présents", f["pays"]) + info("Genres, sur 100 films depuis 1990", f["genres"])
            + info("Réalisateurs les plus sélectionnés", f["realisateurs"])
            + (f'<div class="info" style="grid-column:1/-1"><span>Ce qu\'on y trouve</span><div>{familles}</div></div>' if familles else "")
            + f'</div><div class="talon"><p class="total">{nombre(f["films"])} <small>films</small></p>{palmes}'
            f'<p class="note">{nombre(f["films"] - f["courts"])} longs{courts}, depuis {f["debut"]}</p>'
            f'<div class="barres">{barres}</div>'
            f'<div class="axe"><span>{PREMIERE_ANNEE}</span><span>{DERNIERE_ANNEE}</span></div></div></div>')


@st.dialog("Films de la section", width="large")
def _liste_films(films: pd.DataFrame, nom: str) -> None:
    """Fenêtre qui liste les films d'une catégorie."""
    films = films[categorie(films) == nom].sort_values(["annee", "titre"], ascending=[False, True])
    st.subheader(nom)
    st.dataframe(
        films[["annee", "titre", "realisateurs", "nationalite", "section", "format", "prix"]]
        .assign(realisateurs=films["realisateurs"].str.replace(" | ", ", ")).fillna(""),
        hide_index=True, height=520, column_config={
            "annee": st.column_config.NumberColumn("Année", format="%d", width=70), "titre": "Titre",
            "realisateurs": "Réalisateur", "nationalite": "Nationalité", "section": "Section", "format": "Format",
            "prix": "Prix"})
    st.caption("Clique sur un titre de colonne pour trier, ou sur la loupe pour chercher un film.")


def afficher(films: pd.DataFrame) -> None:
    """Affiche les trois billets ; chaque bouton ouvre la liste de ses films."""
    st.title("Les sections de Cannes")
    st.write(f"Chaque film présenté à Cannes est rangé dans une section. Voici les {nombre(len(films))} films, "
             "longs et courts métrages, en trois groupes.")
    style("sections.css")
    fiches = _fiches(films)
    maximum = max(max(f["annees"].values()) for f in fiches)
    for rang, f in enumerate(fiches):
        with st.container(key=f"billet-{rang}"):
            st.html(_billet(f, rang, maximum))
            if st.button("Voir les films", key=f"films {f['nom']}"):
                _liste_films(films, f["nom"])
    st.caption("À côté de chaque nom : son nombre de films. Barres : films par an, à la même échelle sur les trois billets. "
               "Les textes d'explication sont rédigés par nous, tous les chiffres viennent du scraping.")
