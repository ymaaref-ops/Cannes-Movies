#!/usr/bin/env python3
"""Classement des films de Cannes par genre avec JEV (TypeSafe AI).

Lit  ../donnees/cannes_films.csv (jamais modifié) et écrit ../donnees/genres_jev.csv.
Clé API : variable d'environnement TYPESAFE_API_KEY (jamais dans le code ni sur GitHub).

Exemples
  python classement_genres.py --estimer                 # coût estimé, aucun appel
  python classement_genres.py --echantillon 50          # test sur 50 films -> genres_jev_test.csv
  python classement_genres.py                           # tous les films avec synopsis, 1990+
Règle (v2) : si deux genres se partagent presque toute la probabilité (somme >= 0,85 et chacun >= 0,40),
le film est classé avec un genre principal ET un secondaire (colonne ambigu_deux_genres = oui).
Règle : un film n'est classé que si JEV est sûr (proba, écart 1er/2e genre et confiance au-dessus des
seuils). Sinon statut = "doute", aucun genre n'est attribué (la suggestion de JEV est gardée à part,
colonnes genre_suggere / motif_doute, pour relecture). Les synopsis courts passent par la même règle.
Colonne ressortie = oui : copie restaurée, hommage, rétrospective, ou film présenté 3 ans ou plus après
sa production. Ces films sont classés mais à exclure des statistiques par année (première présentation).
Le script sauvegarde chaque réponse dans ia/cache_jev.jsonl : en cas de coupure, relancer
la même commande reprend là où ça s'est arrêté (et ne repaie rien).
"""
import argparse, csv, json, os, sys, time
from pathlib import Path
import pandas as pd
import requests

ICI = Path(__file__).resolve().parent
DONNEES = ICI.parent / "donnees"
ENDPOINT = "https://api.typesafe.ai/v1/systemone"
MODELE = "jev-latest"
PRIX_PAR_MILLION_TOKENS = 0.042  # entrée ; sortie gratuite (jevplayground.com/jev-pricing)

GENRES = {
    "Comédie": "Le ton principal est léger ou humoristique, le film cherche à faire rire.",
    "Drame": "Récit sérieux centré sur des personnages, leurs relations ou des conflits intérieurs ou sociaux.",
    "Romance": "Une histoire d'amour est le moteur principal du récit.",
    "Action": "Combats, poursuites, affrontements physiques ou missions dangereuses dominent l'histoire.",
    "Aventure": "Voyage, exploration ou quête dans des lieux lointains ou inconnus.",
    "Thriller": "Suspense et tension : crime, enquête, menace, manipulation.",
    "Science-Fiction": "Futur, technologies imaginaires, espace, extraterrestres ou monde alternatif.",
    "Horreur": "Le film cherche à effrayer : monstres, surnaturel, violence terrifiante.",
    "Animation": "Film en dessin animé, en images de synthèse ou en image par image.",
    "Documentaire": "Film sur des faits, des personnes ou des événements réels, sans fiction.",
}
QUESTION = "Quel est le genre principal du film décrit par ce synopsis ?"


def charger(args):
    d = pd.read_csv(DONNEES / "cannes_films.csv", sep=";", encoding="utf-8-sig", dtype=str)
    d["synopsis"] = d["synopsis"].fillna("").str.strip()
    d["annee"] = pd.to_numeric(d["annees_festival"].str.extract(r"(\d{4})")[0], errors="coerce")
    d["nb_car"] = d["synopsis"].str.len()
    # première présentation = plus petite année du festival
    d["annee"] = d["annees_festival"].str.findall(r"\d{4}").apply(lambda l: min(map(int, l)) if l else None)
    d["statut"] = "a_classer"
    d.loc[d["nb_car"] == 0, "statut"] = "sans_synopsis"
    d.loc[(d["nb_car"] > 0) & (d["nb_car"] < args.min_car), "statut"] = "synopsis_trop_court"  # off par défaut
    d.loc[(d["statut"] == "a_classer") & (d["annee"] < args.annee_min), "statut"] = "avant_annee_min"
    d["ressortie"] = est_ressortie(d)
    return d


# Ressorties : films déjà sortis, remontrés à Cannes (copies restaurées, hommages...). La règle du groupe
# compte un film à sa première présentation : ces lignes sont gardées et classées par JEV, mais marquées
# ressortie = "oui" pour être exclues des statistiques par année/décennie.
SECTIONS_RESSORTIE = r"Copies Restaurées|Hommage|Rétrospective|World Cin[ée]ma Foundation|World Cin[ée]ma Project|Film Foundation"
ECART_RESSORTIE = 3  # ans entre production et présentation ; à 2 ans on ne trouve que des films récents


def est_ressortie(d):
    sel = d["selections"].fillna("")
    prod = pd.to_numeric(d["annee_production"], errors="coerce")
    par_section = sel.str.contains(SECTIONS_RESSORTIE)
    par_ecart = (d["annee"] - prod) >= ECART_RESSORTIE
    # Cannes Classics sans autre indication et sans année de production : ce sont des films anciens.
    # Les « Documentaires sur le cinéma » sont en général des œuvres nouvelles : seul l'écart d'années décide.
    classics_inconnu = (sel.str.contains("Cannes Classics") & ~sel.str.contains("Documentaires sur le cinéma")
                        & prod.isna())
    return (par_section | par_ecart | classics_inconnu).map({True: "oui", False: "non"})


def construire_etat(ligne, avec_selections):
    etat = ligne["synopsis"][:8000]
    if avec_selections and isinstance(ligne["selections"], str):
        etat += f"\n\nSélection(s) du festival : {ligne['selections']}"
    return etat


def appeler(session, cle, etat, essais=6):
    corps = {
        "model": MODELE,
        "state": etat,
        "questions": {"genre": {"type": "choice", "instructions": QUESTION, "criteria": GENRES}},
    }
    for k in range(essais):
        r = session.post(ENDPOINT, json=corps, headers={"Authorization": f"Bearer {cle}"}, timeout=60)
        if r.status_code in (429, 500, 502, 503, 529):
            time.sleep(min(2 ** k, 30)); continue
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code} : {r.text[:300]}")
        return r.json()
    raise RuntimeError("trop d'échecs (429/5xx)")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--annee-min", type=int, default=1990)
    p.add_argument("--min-car", type=int, default=1, help="longueur mini ; 1 = tout synopsis non vide part chez JEV")
    p.add_argument("--proba-min", type=float, default=0.50, help="règle du doute : proba du genre principal mini")
    p.add_argument("--proba-min-court", type=float, default=0.70, help="proba mini pour un synopsis < 60 caractères")
    p.add_argument("--ambigu-min", type=float, default=0.40, help="ambiguïté : proba mini du 2e genre")
    p.add_argument("--somme-min", type=float, default=0.85, help="ambiguïté : proba(1er)+proba(2e) mini pour classer avec 2 genres")
    p.add_argument("--ecart-min", type=float, default=0.15, help="règle du doute : écart mini entre 1er et 2e genre")
    p.add_argument("--confiance-min", type=float, default=0.50, help="règle du doute : confiance JEV mini")
    p.add_argument("--seuil", type=float, default=0.30, help="proba mini du genre secondaire")
    p.add_argument("--echantillon", type=int, help="tester sur N films tirés au hasard")
    p.add_argument("--graine", type=int, default=42)
    p.add_argument("--avec-selections", action="store_true", help="ajoute les sélections au contexte")
    p.add_argument("--estimer", action="store_true", help="estime le coût sans appeler l'API")
    p.add_argument("--pause", type=float, default=0.1)
    args = p.parse_args()

    d = charger(args)
    print(d["statut"].value_counts().to_string(), "\n")
    cible = d[d["statut"] == "a_classer"]
    if args.echantillon:
        cible = cible.sample(min(args.echantillon, len(cible)), random_state=args.graine)

    # ~3,5 caractères par token en français + instruction et 10 descriptions de genres
    fixe = (len(QUESTION) + sum(len(k) + len(v) for k, v in GENRES.items())) / 3.5 + 330  # surcoût mesuré au playground : ~718 tokens pour un synopsis de 33 caractères
    tokens = sum(len(construire_etat(l, args.avec_selections)) / 3.5 + fixe for _, l in cible.iterrows())
    print(f"{len(cible)} films -> ~{tokens/1e6:.2f} M tokens -> ~{tokens*PRIX_PAR_MILLION_TOKENS/1e6:.2f} $ (estimation)")
    if args.estimer:
        return

    cle = os.environ.get("TYPESAFE_API_KEY")
    if not cle:
        sys.exit("Définir TYPESAFE_API_KEY (export TYPESAFE_API_KEY=...)")

    cache_f = ICI / ("cache_jev_test.jsonl" if args.echantillon else "cache_jev.jsonl")
    cache = {}
    if cache_f.exists():
        for l in cache_f.read_text(encoding="utf-8").splitlines():
            o = json.loads(l); cache[o["url"]] = o

    s = requests.Session()
    tokens_reels = 0
    with open(cache_f, "a", encoding="utf-8") as out:
        for i, (_, l) in enumerate(cible.iterrows(), 1):
            if l["url"] in cache:
                continue
            rep = appeler(s, cle, construire_etat(l, args.avec_selections))
            res = rep["answers"]["genre"]
            o = {"url": l["url"], "probas": res["probabilities"], "confiance": res.get("confidence"),
                 "tokens": rep.get("usage", {}).get("input_tokens", 0)}
            out.write(json.dumps(o, ensure_ascii=False) + "\n"); out.flush()
            cache[l["url"]] = o
            tokens_reels += o["tokens"]
            if i % 100 == 0:
                print(f"{i}/{len(cible)}  coût réel ~{tokens_reels*PRIX_PAR_MILLION_TOKENS/1e6:.4f} $")
            time.sleep(args.pause)

    lignes = []
    l_nb_car = dict(zip(d["url"], d["nb_car"]))
    for _, l in d.iterrows():
        l_url = l["url"]
        o = cache.get(l["url"]) if l["statut"] == "a_classer" else None
        r = {"url": l["url"], "statut": l["statut"], "genre_principal": "", "proba_principale": "",
             "genre_secondaire": "", "proba_secondaire": "", "confiance": "",
             "genre_suggere": "", "proba_suggeree": "", "motif_doute": "", "nb_car_synopsis": l["nb_car"],
             "ambigu_deux_genres": "", "ressortie": l["ressortie"]}
        if o:
            tri = sorted(o["probas"].items(), key=lambda x: -x[1])
            ecart = tri[0][1] - tri[1][1]
            motifs = []
            pmin = args.proba_min_court if l_nb_car[l_url] < 60 else args.proba_min
            if tri[0][1] < pmin: motifs.append(f"proba principale {tri[0][1]:.2f} < {pmin}")
            if ecart < args.ecart_min: motifs.append(f"écart 1er/2e {ecart:.2f} < {args.ecart_min}")
            if (o["confiance"] or 0) < args.confiance_min: motifs.append(f"confiance {o['confiance']} < {args.confiance_min}")
            r["confiance"] = o["confiance"]
            # AMBIGUÏTÉ ENTRE DEUX GENRES : les deux genres portent presque toute la probabilité
            # et le 2e dépasse le seuil -> on classe avec genre principal + secondaire
            ambigu = (tri[1][1] >= args.ambigu_min and tri[0][1] + tri[1][1] >= args.somme_min)
            if motifs and ambigu:
                r.update(statut="classe", genre_principal=tri[0][0], proba_principale=round(tri[0][1], 4),
                         genre_secondaire=tri[1][0], proba_secondaire=round(tri[1][1], 4), ambigu_deux_genres="oui")
            elif motifs:
                # RÈGLE : en cas de doute on ne classe pas ; on garde la suggestion JEV pour relecture
                r.update(statut="doute", genre_suggere=tri[0][0], proba_suggeree=round(tri[0][1], 4),
                         motif_doute=" ; ".join(motifs))
            else:
                r.update(statut="classe", genre_principal=tri[0][0], proba_principale=round(tri[0][1], 4))
                if tri[1][1] >= args.seuil:
                    r.update(genre_secondaire=tri[1][0], proba_secondaire=round(tri[1][1], 4))
        lignes.append(r)
    sortie = DONNEES / ("genres_jev_test.csv" if args.echantillon else "genres_jev.csv")
    pd.DataFrame(lignes).to_csv(sortie, index=False, sep=";", encoding="utf-8-sig")
    print("écrit :", sortie)
    tokens_tot = sum(o["tokens"] for o in cache.values())
    print(f"tokens d'entrée cumulés dans le cache : {tokens_tot} -> {tokens_tot*PRIX_PAR_MILLION_TOKENS/1e6:.4f} $")


if __name__ == "__main__":
    main()
