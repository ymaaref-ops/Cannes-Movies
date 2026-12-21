"""Page Fiabilité : la part des informations connues, en bandes de pellicule plus ou moins claires."""
import pandas as pd
import streamlit as st

from affichage import arreter_si_vide, chiffres, nombre, style
from calculs.statistiques import couverture


def _pellicule(titre: str, table: pd.DataFrame, colonne: str) -> str:
    """Une bande de film : une image par période, d'autant plus sombre que l'information manque."""
    images = "".join(
        f'<span style="background:oklch({.16 + .8 * v / 100:.2f} 0 0);color:{"#000" if v > 55 else "#f2f2f2"}" '
        f'title="{d} : {nombre(v, 1)} %">{nombre(v)}</span>' for d, v in zip(table["decennie"], table[colonne]))
    periodes = "".join(f"<span>{d[:4]}<i style='font-style:normal'>{d[4:]}</i></span>" for d in table["decennie"])
    moyenne = (table[colonne] * table["films"]).sum() / table["films"].sum()
    faible = table.loc[table[colonne].idxmin()]
    return (f'<div class="pellicule"><p class="mesure"><span>{titre}</span><span>{nombre(moyenne)} films sur 100</span></p>'
            f'<p class="faible">Période la moins complète : {faible["decennie"]}, {nombre(faible[colonne])} films sur 100.</p>'
            f'<div class="bande"><div class="images">{images}</div></div><div class="periodes">{periodes}</div></div>')


def afficher(selection: pd.DataFrame, films: pd.DataFrame) -> None:
    """Affiche les deux pellicules (films filtrés) et les règles de calcul (tous les films)."""
    st.title("Peut-on se fier à ces chiffres ?")
    arreter_si_vide(selection)
    st.write("Les fiches anciennes du site du festival sont souvent incomplètes. Chaque image est une période : "
             "plus elle est claire, plus l'information est présente.")
    table = couverture(selection)
    style("fiabilite.css")
    st.html(_pellicule("Nationalité du réalisateur connue", table, "nationalite")
            + _pellicule("Synopsis présent", table, "synopsis"))
    chiffres(table, {"decennie": "Période", "films": "Films", "nationalite": "Nationalité connue (%)",
                     "synopsis": "Synopsis présent (%)"})
    st.subheader("Règles de calcul")
    st.markdown(f"""
- **Nationalité** : premier pays du premier réalisateur, ou du suivant s'il est inconnu.
- **Films anciens** : par défaut, chaque film compte une seule fois, l'année de sa première présentation ; les copies restaurées, hommages et autres ressorties sont retirés (filtre « Chaque film compté une seule fois »). Les {nombre(len(films))} passages correspondent à {nombre(films["cle_film"].nunique())} films différents.
- **Long ou court** : déduit de la section, car le site ne donne pas la durée de façon fiable.
- **Genres** : déduits du synopsis par l'IA JEV, depuis 1990.
""")
    st.caption("Source : rétrospective du site du Festival de Cannes, 1946-2026. Carte : Natural Earth. "
               "Drapeaux : flag-icons (licence MIT).")
