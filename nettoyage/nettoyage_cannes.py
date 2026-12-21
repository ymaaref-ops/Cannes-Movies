import re
import unicodedata
from pathlib import Path

import pandas as pd

# Le script est dans nettoyage/, les données dans donnees/ (dossier voisin)
DOSSIER_DONNEES = Path(__file__).parent.parent / "donnees"
FICHIER_BRUT = DOSSIER_DONNEES / "cannes_films.json"
FICHIER_PROPRE = DOSSIER_DONNEES / "cannes_films_clean.json"
FICHIER_PROPRE_CSV = DOSSIER_DONNEES / "cannes_films_clean.csv"
FICHIER_BILAN = Path(__file__).parent / "choix_nettoyage.md"

# Variantes d'écriture → nom retenu
CORRECTIONS = {
    "Longs Métrages": "Longs métrages",
    "Perspectives Cinéma français": "Perspectives cinéma français",
    "Les Yeux Fertiles": "Les yeux fertiles",
    "Cinéma de la Plage": "Cinéma de la plage",
}

# Sections qui ne contiennent que des courts métrages
SECTIONS_COURTS = ["Cinéfondation", "La Cinef"]


# ---------- Chargement ----------

def charger(chemin):
    """Charge le JSON de Léo dans un DataFrame."""
    df = pd.read_json(chemin, encoding="utf-8", dtype={"annee_production": str})
    # Année de production : texte "2024" ou "" → nombre entier ou vide
    df["annee_production"] = pd.to_numeric(df["annee_production"], errors="coerce").astype("Int64")
    # Année du festival : chaque fiche n'en a qu'une → on la sort de la liste
    df["annee"] = df["annees_festival"].str[0].astype("Int64")
    return df


# ---------- Étape 1 : nationalité ----------

def premier_pays(origine):
    """'Royaume-Uni, Canada' → 'Royaume-Uni' ; ', Serbie' → 'Serbie' ; '?' ou '' → None."""
    for morceau in str(origine).split(","):
        morceau = morceau.strip()
        if morceau and morceau != "?":
            return morceau
    return None


def extraire_nationalite(origines):
    """Premier pays du premier réalisateur dont l'origine est connue.
    Renvoie (nationalite, source) : source = 'premier réalisateur', 'réalisateur suivant' ou 'aucune'."""
    if not isinstance(origines, list):
        return "Inconnue", "aucune"

    for position, origine in enumerate(origines):     # 1er réalisateur, puis 2e, puis 3e...
        pays = premier_pays(origine)
        if pays:
            source = "premier réalisateur" if position == 0 else "réalisateur suivant"
            return pays, source
    return "Inconnue", "aucune"


def nettoyer_nationalite(df):
    """Ajoute les colonnes 'nationalite' et 'nationalite_source'."""
    resultats = df["origine_realisateurs"].apply(extraire_nationalite)
    df["nationalite"] = resultats.str[0]
    df["nationalite_source"] = resultats.str[1]
    return df


# ---------- Étape 2 : sélections et format ----------

def uniformiser_selections(selections):
    """Corrige les variantes d'écriture dans la liste des sélections."""
    return [CORRECTIONS.get(s.strip(), s.strip()) for s in selections]


def extraire_format(selections):
    """'court' ou 'long', d'après la section (le JSON de Léo n'a pas la durée)."""
    if "Courts métrages" in selections or selections[0] in SECTIONS_COURTS:
        return "court"
    return "long"


def nettoyer_selections(df):
    """Ajoute les colonnes 'selections' (uniformisée), 'section', 'format' et 'premier_film'."""
    df["selections"] = df["selections"].apply(uniformiser_selections)
    df["section"] = df["selections"].str[0]
    df["format"] = df["selections"].apply(extraire_format)
    df["premier_film"] = df["selections"].apply(lambda s: "1er Film" in s)
    return df


# ---------- Étape 3 : doublons (films restaurés présentés plusieurs fois) ----------

def normaliser_texte(texte):
    """'Cléo de 5 à 7' → 'cleo de 5 a 7' : sans accents, minuscules, sans ponctuation."""
    texte = unicodedata.normalize("NFKD", str(texte))      # sépare les lettres de leurs accents
    texte = texte.encode("ascii", "ignore").decode()       # supprime les accents
    texte = texte.lower()
    texte = re.sub(r"[^a-z0-9]+", " ", texte)              # ponctuation → espace
    return texte.strip()


def cle_film(ligne):
    """Identifiant d'un film : titre + premier réalisateur, normalisés."""
    if not ligne["realisateurs"]:
        return ligne["url"]          # sans réalisateur, on ne peut pas comparer : film unique
    return normaliser_texte(ligne["titre"]) + " | " + normaliser_texte(ligne["realisateurs"][0])


def marquer_doublons(df):
    """Ajoute 'cle_film', 'premiere_presentation' (True/False) et 'nb_presentations'."""
    df["cle_film"] = df.apply(cle_film, axis=1)

    # On trie par année pour que la 1re présentation soit la plus ancienne, puis on remet l'ordre d'origine
    ordre = df.sort_values("annee", kind="stable")
    df["premiere_presentation"] = ~ordre.duplicated("cle_film", keep="first")

    df["nb_presentations"] = df.groupby("cle_film")["url"].transform("count")
    return df


# ---------- Étape 4 : synopsis ----------

def completer_synopsis(df):
    """Récupère le synopsis d'une autre présentation du même film quand il manque.
    Ajoute 'a_synopsis' (True/False) et 'synopsis_source' (original / autre présentation / aucun)."""
    df["synopsis"] = df["synopsis"].fillna("").str.strip()
    vide = df["synopsis"] == ""

    # Pour chaque film (cle_film), le premier synopsis non vide trouvé parmi ses présentations
    synopsis_par_film = df[~vide].groupby("cle_film")["synopsis"].first()
    recupere = df["cle_film"].map(synopsis_par_film)

    df["synopsis_source"] = "original"
    df.loc[vide & recupere.notna(), "synopsis_source"] = "autre présentation"
    df.loc[vide & recupere.isna(), "synopsis_source"] = "aucun"

    df.loc[vide, "synopsis"] = recupere[vide].fillna("")
    df["a_synopsis"] = df["synopsis"] != ""
    return df


# ---------- Étape 5 : Palme d'or ----------

# "Palme d'or", éventuellement suivie de "(Ex-aequo)" et/ou "(Unanimité)", et RIEN d'autre :
# exclut donc "Palme d'or du court métrage" et "Palme d'or spéciale"
MOTIF_PALME = re.compile(r"^Palme d'or( \((Ex-aequo|Unanimité)\))*$")

# Avant 1955 et de 1964 à 1974, la récompense suprême s'appelait "Grand Prix"
MOTIF_GRAND_PRIX = re.compile(
    r"^(Grand Prix|Grand Prix International du Festival"
    r"|Grand Prix du XXème Anniversaire du Festival International du Film)"
    r"( \((Ex-aequo|Unanimité)\))*$"
)


def decouper_prix(prix):
    """["Palme d'or 1977, Prix FIPRESCI 1977"] → ["Palme d'or", "Prix FIPRESCI"]"""
    resultat = []
    for element in prix:
        for un_prix in re.split(r"(?<=\d{4}),\s*", element):   # coupe après chaque année
            resultat.append(re.sub(r"\s*\d{4}$", "", un_prix).strip())  # enlève l'année
    return resultat


def est_palme_or(ligne):
    """Palme d'or, ou Grand Prix les années où la récompense suprême s'appelait ainsi :
    c'est le même prix, seul le nom a changé."""
    prix = decouper_prix(ligne["prix"])
    if any(MOTIF_PALME.match(p) for p in prix):
        return True
    annee_grand_prix = ligne["annee"] <= 1954 or 1964 <= ligne["annee"] <= 1974
    return annee_grand_prix and any(MOTIF_GRAND_PRIX.match(p) for p in prix)


def reperer_palmes(df):
    """Ajoute la colonne 'palme_or' (True/False)."""
    df["palme_or"] = df.apply(est_palme_or, axis=1)
    return df


# ---------- Étape 6 : vérifications et bilan ----------

def verifier(df, nb_films_brut):
    """Contrôles avant livraison. Affiche OK ou PROBLÈME pour chaque point."""
    controles = {
        "Aucun film perdu": len(df) == nb_films_brut,
        "Chaque film a une url": df["url"].notna().all(),
        "Les url sont uniques": df["url"].is_unique,
        "Chaque film a une nationalité": df["nationalite"].notna().all(),
        "Format toujours 'long' ou 'court'": df["format"].isin(["long", "court"]).all(),
        "Une 1re présentation par film": df.groupby("cle_film")["premiere_presentation"].sum().eq(1).all(),
        "Les Palmes sont des longs métrages": (df[df["palme_or"]]["format"] == "long").all(),
    }
    print("\n--- Vérifications ---")
    for nom, ok in controles.items():
        print("OK      " if ok else "PROBLÈME", nom)
    return all(controles.values())


def pourcentage(partie, total):
    return round(partie / total * 100)


def generer_bilan(df, brut):
    """Texte des choix de nettoyage, avec les chiffres calculés (pour la partie 3 du rapport)."""
    n = len(df)
    origines = brut["origine_realisateurs"]
    double_nat = origines.apply(lambda o: bool(o) and "," in o[0]).sum()
    point_interrogation = origines.apply(lambda o: bool(o) and o[0].strip() == "?").sum()
    sans_real = (brut["realisateurs"].str.len() == 0).sum()
    inconnue = (df["nationalite"] == "Inconnue").sum()
    via_suivant = (df["nationalite_source"] == "réalisateur suivant").sum()

    variantes = brut["selections"].apply(lambda s: any(x.strip() in CORRECTIONS for x in s)).sum()
    courts = (df["format"] == "court").sum()

    groupes = df[df["nb_presentations"] > 1]
    nb_films_doublons = groupes["cle_film"].nunique()
    re_presentations = (~df["premiere_presentation"]).sum()
    uniques = df["premiere_presentation"].sum()

    syn_original = (df["synopsis_source"] == "original").sum()
    syn_recupere = (df["synopsis_source"] == "autre présentation").sum()
    syn_aucun = (df["synopsis_source"] == "aucun").sum()
    avant_1990 = df[df["annee"] < 1990]

    analyse = df[(df["format"] == "long") & df["premiere_presentation"]]

    return f"""# Choix de nettoyage — données Festival de Cannes

Fichier brut : {n} films (1946-{int(df["annee"].max())}). Fichier propre : {n} films, toutes les lignes conservées.
Périmètre de l'analyse principale (longs métrages, première présentation) : {len(analyse)} films.

## 1. Nationalité
- Constat : la nationalité du réalisateur n'est pas toujours renseignée, et certains réalisateurs ont plusieurs pays.
- Chiffres : {double_nat} films dont le premier réalisateur a plusieurs pays ; {point_interrogation} premiers réalisateurs d'origine inconnue (« ? ») ; {sans_real} films sans réalisateur.
- Décision : on retient le premier pays du premier réalisateur crédité ; si son origine est inconnue, celle du réalisateur suivant ({via_suivant} films). {inconnue} films ({pourcentage(inconnue, n)} %) restent « Inconnue ». La colonne `nationalite_source` indique d'où vient la nationalité.

## 2. Sélections et format
- Constat : certains noms de sélection sont écrits de deux façons (« Longs Métrages » / « Longs métrages »…).
- Chiffres : {len(CORRECTIONS)} variantes corrigées, sur {variantes} films ; {df["section"].nunique()} sections après uniformisation.
- Décision : le site ne donne pas la durée de façon fiable, le format est déduit de la section. {courts} films ({pourcentage(courts, n)} %) sont des courts métrages (compétition courts métrages, Cinéfondation, La Cinef). Limite : un court présenté dans une autre section est compté comme long.

## 3. Doublons
- Constat : des films reviennent en version restaurée, avec une url différente (ex. Gilda, 1946 puis 2024).
- Chiffres : {nb_films_doublons} films présentés plusieurs fois ({len(groupes)} lignes), soit {re_presentations} re-présentations ; {uniques} films uniques.
- Décision : toutes les lignes sont gardées ; la plus ancienne est marquée « première présentation ». Les films sont reconnus par titre + premier réalisateur, sans accents ni ponctuation.

## 4. Synopsis
- Constat : {pourcentage(syn_original, n)} % des films ont un synopsis sur le site, mais seulement {pourcentage(avant_1990["a_synopsis"].sum(), len(avant_1990))} % avant 1990 (après récupération).
- Chiffres : {syn_original} synopsis d'origine ; {syn_recupere} récupérés sur une autre présentation du même film ; {syn_aucun} films sans synopsis.
- Décision : colonnes `a_synopsis` et `synopsis_source`. Les analyses fondées sur le synopsis portent surtout sur les films récents.

## 5. Palme d'or
- Constat : la récompense suprême s'est appelée « Grand Prix » avant 1955 et de 1964 à 1974, puis « Palme d'or » ; la « Palme d'or du court métrage » et la « Palme d'or spéciale » sont d'autres prix.
- Chiffres : {df["palme_or"].sum()} lauréats de la Palme d'or (Grand Prix historique inclus). Années sans lauréat : {", ".join(str(int(a)) for a in sorted(set(df["annee"]) - set(df[df["palme_or"]]["annee"])))} (1947 : prix par genre ; 1968 : festival interrompu ; 2020 : pas de compétition).
- Décision : une seule colonne `palme_or`, qui compte le Grand Prix des années où il était la récompense suprême (même prix, nom différent).
"""


# ---------- Export ----------

def exporter(df, chemin):
    """Enregistre le fichier propre (la colonne url est conservée)."""
    df.to_json(chemin, orient="records", force_ascii=False, indent=2)


def liste_en_texte(valeur):
    """Transforme une liste en texte pour le CSV, avec ' | ' entre les éléments (comme le CSV de Léo).
    Les personnes {nom, role, lien} deviennent 'NOM (rôle)'."""
    if not isinstance(valeur, list):
        return valeur
    morceaux = []
    for element in valeur:
        if isinstance(element, dict):                       # crédits et casting
            nom, role = element.get("nom", ""), element.get("role", "")
            morceaux.append(f"{nom} ({role})" if role else nom)
        else:
            morceaux.append(str(element))
    return " | ".join(morceaux)


def exporter_csv(df, chemin):
    """Même contenu que le JSON, en CSV : séparateur ';', listes séparées par ' | '."""
    df_csv = df.copy()
    for colonne in df_csv.columns:
        df_csv[colonne] = df_csv[colonne].apply(liste_en_texte)
    df_csv.to_csv(chemin, sep=";", index=False, encoding="utf-8-sig")   # utf-8-sig : accents OK dans Excel


# ---------- Programme principal ----------

def nettoyer(chemin_brut, chemin_propre):
    brut = charger(chemin_brut)
    df = brut.copy()
    df = nettoyer_nationalite(df)
    df = nettoyer_selections(df)
    df = marquer_doublons(df)
    df = completer_synopsis(df)
    df = reperer_palmes(df)

    if not verifier(df, len(brut)):
        print("\n⚠️ Fichier NON exporté : corrige les problèmes ci-dessus.")
        return df

    exporter(df, chemin_propre)
    exporter_csv(df, FICHIER_PROPRE_CSV)
    print("Fichiers écrits :", chemin_propre.name, "et", FICHIER_PROPRE_CSV.name)
    FICHIER_BILAN.write_text(generer_bilan(df, brut), encoding="utf-8")
    print("\nBilan écrit dans", FICHIER_BILAN.name)
    return df


if __name__ == "__main__":
    df = nettoyer(FICHIER_BRUT, FICHIER_PROPRE)

    print(len(df), "films nettoyés →", FICHIER_PROPRE.name)
    print("\nNationalité inconnue :", (df["nationalite"] == "Inconnue").sum())
    print(df["nationalite_source"].value_counts())
    print(df["nationalite"].value_counts().head(10))
    print("\nSections :\n", df["section"].value_counts())
    print("\nFormat :\n", df["format"].value_counts())
    print("\nPremiers films :", df["premier_film"].sum())

    print("\nFilms présentés plusieurs fois :", (df["nb_presentations"] > 1).sum(), "lignes")
    print("Lignes marquées comme re-présentation :", (~df["premiere_presentation"]).sum())
    print("Films uniques :", df["premiere_presentation"].sum())

    print("\nSynopsis :\n", df["synopsis_source"].value_counts())
    print("Part des films avec synopsis :", round(df["a_synopsis"].mean() * 100), "%")
    avant_1990 = df[df["annee"] < 1990]
    print("Part avant 1990 :", round(avant_1990["a_synopsis"].mean() * 100), "%")

    print("\nPalmes d'or (Grand Prix historique inclus) :", df["palme_or"].sum())
    toutes_les_annees = set(df["annee"])
    annees_primees = set(df[df["palme_or"]]["annee"])
    print("Années sans Palme d'or :", sorted(int(a) for a in toutes_les_annees - annees_primees))
