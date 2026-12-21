"""Page Nationalités : la course des 30 pays les plus sélectionnés, année par année."""
import pandas as pd
import streamlit as st

from affichage import arreter_si_vide, chiffres, nombre, remplir
from calculs.statistiques import SECTIONS_FRANCAISES, course, nationalite_connue


def afficher(selection: pd.DataFrame, periode: tuple[int, int]) -> None:
    """Affiche la course des pays pour les films et la période choisis dans les filtres."""
    st.title("Quels pays Cannes sélectionne-t-il ?")
    films = selection
    if st.toggle("Retirer les sections réservées au cinéma français", help=", ".join(SECTIONS_FRANCAISES)):
        films = films[~films["section"].isin(SECTIONS_FRANCAISES)]
    connus = nationalite_connue(films)
    arreter_si_vide(connus)
    compte = connus["nationalite"].value_counts()
    if len(compte) > 30:
        st.markdown(f"**Seuls les 30 pays les plus présents sont affichés, sur {len(compte)} au total.** Ils réunissent "
                    f"{nombre(100 * compte.head(30).sum() / len(connus))} % des films. Tous les pays sont dans "
                    "« Voir les chiffres », en bas.")
    st.iframe(remplir("nationalites.html", {"PAYS": course(connus), "BORNES": periode}), height="content")
    ressorties = bool((~films["premiere_presentation"] | films["ressortie"]).any())
    st.caption(f"Pays = nationalité du premier réalisateur, connue pour {nombre(len(connus))} films sur {nombre(len(films))}. "
               + ("Un film ancien reprogrammé compte l'année de son passage à Cannes." if ressorties else
                  "Chaque film compte l'année de sa première présentation : les ressorties sont retirées."))
    tous = compte.rename_axis("Pays").reset_index(name="Films")
    chiffres(tous.assign(part=100 * tous["Films"] / len(connus)), {"part": "Part (%)"})
