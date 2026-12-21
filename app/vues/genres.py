"""Page Genres : une salle de 100 fauteuils, répartis entre les genres attribués par l'IA de Noah."""
import pandas as pd
import streamlit as st

from affichage import arreter_si_vide, chiffres, nombre, remplir
from calculs.statistiques import couverture, genres_classes, parts_par_decennie, salle


def _note_couverture(films: pd.DataFrame, colonne: str, texte: str) -> None:
    """Petite note sous un graphique : part des films réellement couverts."""
    valeurs = couverture(films).set_index("decennie")[colonne]
    detail = ", ".join(f"{d} : {nombre(v)} %" for d, v in valeurs.items())
    st.caption(f"{texte} par période. {detail}.")


def afficher(selection: pd.DataFrame) -> None:
    """Affiche la salle de cinéma, à partir de 1990."""
    st.title("Quels genres dominent depuis 1990 ?")
    films = selection[selection["annee"] >= 1990]
    classes = genres_classes(films)
    arreter_si_vide(classes, "Les genres ne sont analysés qu'à partir de 1990 : choisis une période plus récente.")
    st.iframe(remplir("genres.html", {"SALLE": salle(classes)}), height="content")
    st.caption(f"Genre déduit du synopsis par une IA (JEV), pour {nombre(len(classes))} films. "
               f"{nombre((films['statut'] == 'doute').sum())} films ambigus sont laissés sans genre. "
               "Avant 1990, trop peu de films ont un synopsis. Une partie de la hausse des documentaires vient de "
               "Cannes Classics, qui présente des documentaires sur le cinéma depuis les années 2000.")
    # Victor a retrouvé des synopsis après l'analyse de Noah : on compte seulement ceux que l'IA a lus
    _note_couverture(films.assign(a_synopsis=films["statut"] != "sans_synopsis"), "synopsis", "Films dont l'IA a lu le synopsis,")
    chiffres(parts_par_decennie(classes, "genre_principal"),
             {"decennie": "Période", "genre_principal": "Genre", "films": "Films", "part": "Part (%)"})
