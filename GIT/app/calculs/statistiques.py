"""Les chiffres affichés par chaque page. Aucun affichage ici : ces fonctions se testent sans ouvrir le site."""
import unicodedata

import pandas as pd

from calculs.donnees import INCONNUE
from calculs.pays import ISO2, code_pays, liste_pays

# Sections réservées au cinéma français : elles gonflent la part de la France de 1973 à 1998
SECTIONS_FRANCAISES = ["Perspectives cinéma français", "Cinémas en France"]

# ---------- Périmètres ----------

def premieres_presentations(films: pd.DataFrame) -> pd.DataFrame:
    """Chaque film compté une seule fois, l'année de sa première présentation.

    On retire les re-présentations repérées par Victor (premiere_presentation) et les ressorties repérées par Noah
    (copies restaurées, hommages, films présentés 3 ans ou plus après leur production).
    """
    return films[films["premiere_presentation"] & ~films["ressortie"]]


def filtrer(films: pd.DataFrame, periode: tuple[int, int], format_film: str | None, sections: list[str],
            premiere_seulement: bool = False) -> pd.DataFrame:
    """Films qui respectent les filtres ; format_film=None et sections=[] veulent dire « tout garder »."""
    if premiere_seulement:
        films = premieres_presentations(films)
    films = films[films["annee"].between(*periode)]
    if format_film:
        films = films[films["format"] == format_film]
    if sections:
        films = films[films["section"].isin(sections)]
    return films


def nationalite_connue(films: pd.DataFrame) -> pd.DataFrame:
    """Films dont on connaît la nationalité du réalisateur."""
    return films[films["nationalite"] != INCONNUE]


def genres_classes(films: pd.DataFrame) -> pd.DataFrame:
    """Films qui ont un genre attribué par JEV (présentés en 1990 ou après)."""
    return films[films["statut"] == "classe"]


# ---------- Statistiques ----------

def parts_par_decennie(films: pd.DataFrame, colonne: str) -> pd.DataFrame:
    """Part (en %) et nombre de films de chaque valeur de `colonne`, par décennie."""
    table = pd.crosstab(films["decennie"], films[colonne])
    parts = table.div(table.sum(axis=1), axis=0) * 100
    return table.stack().rename("films").to_frame().join(parts.stack().rename("part")).reset_index()


def _places(compte: pd.Series) -> pd.Series:
    """Répartit 100 fauteuils (ou un par film s'il y en a moins de 100) ; les derniers vont aux plus grands restes."""
    total = compte.sum()
    exact = compte * min(100, total) / total
    places = exact.astype(int)
    restes = (exact - places).sort_values(ascending=False, kind="stable")
    places[restes.index[:min(100, total) - places.sum()]] += 1
    return places


def salle(classes: pd.DataFrame) -> dict:
    """Pour la page Genres : films et fauteuils de chaque genre, sur toute la période puis par décennie."""
    genres = list(classes["genre_principal"].value_counts().index)
    groupes = [("Toute la période", classes), *classes.groupby("decennie")]
    periodes = []
    for nom, f in groupes:
        compte = f["genre_principal"].value_counts().reindex(genres, fill_value=0)
        periodes.append({"nom": nom, "total": len(f), "films": {g: int(n) for g, n in compte.items()},
                         "places": {g: int(n) for g, n in _places(compte).items()}})
    return {"genres": genres, "periodes": periodes}


def couverture(films: pd.DataFrame) -> pd.DataFrame:
    """Par décennie : nombre de films, % avec nationalité connue, % avec synopsis."""
    groupes = films.groupby("decennie")
    return pd.DataFrame({
        "films": groupes.size(),
        "nationalite": groupes["nationalite"].apply(lambda n: (n != INCONNUE).mean() * 100),
        "synopsis": groupes["a_synopsis"].mean() * 100,
    }).reset_index()


# La page Sections montre ces deux-là, et réunit toutes les autres dans une troisième catégorie
GRANDES_SECTIONS = ["En Compétition", "Un Certain Regard"]
AUTRES_SECTIONS = "Toutes les autres sections"
# Les 23 autres sections, rangées en familles ; celles qui ne sont pas citées sont « éphémères » (1 à 3 ans)
FAMILLES = {
    "Films anciens et restaurés": ["Cannes Classics", "Cinéma de la plage", "Rétrospective", "Hommage", "Copie restaurée"],
    "Hors Compétition et séances spéciales": ["Hors Compétition", "Séances spéciales", "Cannes Première"],
    "Cinéma français": SECTIONS_FRANCAISES,
    "Films d'école": ["Cinéfondation", "La Cinef"],
}


def categorie(films: pd.DataFrame) -> pd.Series:
    """Section de chaque film, ramenée à 3 catégories."""
    return films["section"].where(films["section"].isin(GRANDES_SECTIONS), AUTRES_SECTIONS)


def _familles(films: pd.DataFrame) -> dict[str, int]:
    """Nombre de films par famille de sections ; les sections éphémères ferment la liste."""
    compte = {nom: int(films["section"].isin(sections).sum()) for nom, sections in FAMILLES.items()}
    return compte | {"Sections éphémères": len(films) - sum(compte.values())}


def _cle_nom(nom: str) -> str:
    """'Norman McLaren' et 'Norman MCLAREN', 'Kaige CHEN' et 'Chen KAIGE' → même clé (sans accents, ni casse, ni ordre)."""
    sans_accents = unicodedata.normalize("NFD", nom).encode("ascii", "ignore").decode()
    return " ".join(sorted(sans_accents.lower().replace("-", " ").split()))


def films_par_realisateur(films: pd.DataFrame) -> pd.Series:
    """Nombre de films de chaque réalisateur, sous son écriture la plus fréquente."""
    noms = films["realisateurs"].dropna().str.split(" | ", regex=False).explode()
    groupes = noms.groupby(noms.map(_cle_nom))
    return groupes.agg(nom=lambda n: n.value_counts().index[0], films="size").set_index("nom")["films"]


def fiches_sections(films: pd.DataFrame) -> list[dict]:
    """Une fiche pour chacune des 3 catégories ; ensemble, elles contiennent tous les films."""
    fiches = []
    for nom in [*GRANDES_SECTIONS, AUTRES_SECTIONS]:
        f = films[categorie(films) == nom]
        genres = genres_classes(f)["genre_principal"].value_counts(normalize=True).head(3)
        fiches.append({"nom": nom, "films": len(f), "courts": int((f["format"] == "court").sum()),
                       "debut": int(f["annee"].min()), "fin": int(f["annee"].max()), "palmes": int(f["palme_or"].sum()),
                       "pays": nationalite_connue(f)["nationalite"].value_counts().head(3).to_dict(),
                       "genres": (100 * genres).to_dict(),
                       "realisateurs": films_par_realisateur(f).nlargest(3, keep="all").to_dict(),  # garde les ex-aequo
                       "familles": _familles(f) if nom == AUTRES_SECTIONS else {}, "annees": _par_annee(f)})
    return fiches


def _fiches_films(films: pd.DataFrame) -> list[dict]:
    """Année, titre et réalisateurs de chaque film, du plus récent au plus ancien."""
    return [{"annee": int(f.annee), "titre": f.titre,
             "realisateurs": f.realisateurs.replace(" | ", ", ") if pd.notna(f.realisateurs) else ""}
            for f in films.sort_values("annee", ascending=False).itertuples()]


def _par_annee(films: pd.DataFrame) -> dict[int, int]:
    """{1946: 112, 1947: 52, ...} : nombre de films par année."""
    return {int(a): int(n) for a, n in films["annee"].value_counts().sort_index().items()}


def course(films: pd.DataFrame) -> list[dict]:
    """Pour la course des pays : films par an et liste des films de chaque pays, du plus présent au moins présent."""
    pays = []
    for nom, f in nationalite_connue(films).groupby("nationalite"):
        f = f.sort_values(["annee", "titre"], ascending=[False, True])
        liste = f[["annee", "titre", "realisateurs", "section", "prix"]].fillna("")
        liste["realisateurs"] = liste["realisateurs"].str.replace(" | ", ", ")
        pays.append({"nom": nom, "iso2": ISO2[code_pays(nom)], "annees": _par_annee(f), "films": liste.values.tolist()})
    return sorted(pays, key=lambda p: -len(p["films"]))


def donnees_accueil(tous: pd.DataFrame) -> dict:
    """Tout ce qu'affiche la page d'accueil : tous les films et les Palmes d'or, au total et par pays."""
    connus = nationalite_connue(tous)
    palmes = tous[tous["palme_or"]]
    inconnues = palmes[palmes["nationalite"] == INCONNUE]
    pays = {}
    for nom, films in connus.groupby("nationalite"):
        pays[code_pays(nom)] = {
            "films": len(films), "annees": _par_annee(films),
            "palmes": _fiches_films(palmes[palmes["nationalite"] == nom]),
            # Palmes produites dans ce pays, mais dont la nationalité du réalisateur manque (ex. Parasite)
            "a_verifier": _fiches_films(inconnues[inconnues["pays"].map(lambda p: nom in liste_pays(p))]),
        }
    return {"chiffres": {"films": len(tous), "differents": int(tous["cle_film"].nunique()),
                         "courts": int((tous["format"] == "court").sum()), "connus": len(connus),
                         "pays": len(pays), "palmes": len(palmes)},
            "annees": _par_annee(tous), "pays": pays, "inconnues": _fiches_films(inconnues)}
