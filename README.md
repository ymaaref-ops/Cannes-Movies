# Cannes 1946-2026 : 80 ans de sélections au Festival de Cannes

**Site en ligne :** https://cannes-movies.streamlit.app/

Projet de scraping Python, réalisé dans le cadre du Master IA appliquée au business.

On récupère tous les films présentés au Festival de Cannes depuis 1946, à partir de la
[rétrospective du site officiel](https://www.festival-cannes.com/retrospective/). On étudie ensuite comment la
sélection a évolué selon trois axes : **la nationalité des réalisateurs**, **les sections** et **les genres**.
Les genres n'existent pas sur le site : une IA (JEV) les déduit des synopsis.

| | |
|---|---|
| Films récupérés | **7 128** (1946-2026, 79 éditions) |
| Réalisateurs | **4 826**, avec leur pays d'origine |
| Palmes d'or | **97** (Grand Prix historique inclus) |
| Films classés par genre | **2 736** (1990-2026, tous formats, hors ressorties), pour 0,11 $ d’API |

---

## L'équipe

| Membre | Rôle | Dossier |
|---|---|---|
| Léo | Scraping : le script unique d'extraction | `scraping/` |
| Victor | Nettoyage et préparation des données | `nettoyage/` |
| Noah | Classement des genres par IA (JEV) | `ia/` |
| Antonin | Analyse et site Streamlit | `app/` |
| Yecin | Chef de projet : coordination, intégration, rapport | `README.md`, `rapport/` |

## Structure du dépôt

```
Cannes-Movies/
├── scraping/                ← LE script de scraping (tout le site, nationalités comprises) et sa notice
├── requirements.txt         ← bibliothèques du scraper et du nettoyage
├── donnees/
│   ├── cannes_films.json / .csv         ← données brutes du scraper (jamais modifiées à la main)
│   ├── cannes_films_clean.json / .csv   ← données nettoyées (Victor)
│   ├── genres_jev.csv                   ← genres attribués par l'IA (Noah)
│   └── affiches_palmes.csv              ← affiches et titres français des Palmes d'or (app/outils/)
├── nettoyage/               ← script de nettoyage + choix_nettoyage.md (constats, chiffres, décisions)
├── ia/                      ← script de classement JEV + cache des réponses déjà payées
├── app/                     ← site Streamlit (pages, calculs, tests)
└── rapport/                 ← rapport et livrables PDF
```

Tous les fichiers sont reliés par la colonne **`url`**, l'identifiant unique de chaque film. Chaque étape lit les
fichiers de l'étape précédente et écrit les siens, sans jamais modifier les données brutes :

```
scraping/cannes_scraper.py ──► cannes_films.json/.csv ──┬──► nettoyage/ ──► cannes_films_clean.csv ──┐
                                                        │                                            ├──► app/ (site)
                                                        └──► ia/ ────────► genres_jev.csv ───────────┘
```

Un seul fichier de `donnees/` ne découle pas du scraping de Léo : `affiches_palmes.csv`. Il est produit par
`app/outils/affiches_palmes.py`, un petit complément du site qui relit les 97 fiches des Palmes d'or pour y prendre
l'affiche et le titre français. Ces deux informations servent seulement à la page « Palmes d'or » du site : elles
avaient été retirées du scraping principal, car elles ne servent à aucune analyse. Aucune image n'est copiée, le
fichier garde seulement l'adresse de l'image sur le site du festival. Détails dans [`app/README.md`](app/README.md).

---

## Installation

Python 3.12 ou plus récent.

```bash
git clone https://github.com/ymaaref-ops/Cannes-Movies.git
cd Cannes-Movies
python3 -m venv venv
source venv/bin/activate            # Windows : venv\Scripts\activate
pip install -r requirements.txt
```

## Lancer le projet, étape par étape

Toutes les commandes se lancent depuis la racine du dépôt. Les données de chaque étape sont déjà dans
`donnees/` : on peut lancer n'importe quelle étape sans refaire les précédentes.

### 1. Scraping (Léo)

```bash
python scraping/cannes_scraper.py            # tout le festival, 1946 → 2026 (environ 15 à 20 minutes)
```

**Pour un test rapide**, sur 5 films de la dernière édition (moins d'une minute) :

```bash
python scraping/cannes_scraper.py --test
```

Un test, ou un lancement limité à quelques années (`--start` / `--end`), écrit dans `donnees_test/` : les données
complètes de `donnees/` ne peuvent pas être écrasées.

Le fonctionnement détaillé (pages visitées, cache, reprise après interruption, colonnes) est dans
[`scraping/README.md`](scraping/README.md). Le processus et le code expliqué sont dans
`rapport/Rapport_scraping_Leo.pdf`.

### 2. Nettoyage (Victor)

```bash
python nettoyage/nettoyage_cannes.py
```

Le script produit `donnees/cannes_films_clean.json` et `.csv`, et met à jour `nettoyage/choix_nettoyage.md`.

### 3. Classement des genres par IA (Noah)

```bash
pip install -r ia/requirements.txt
export TYPESAFE_API_KEY="..."                # clé JEV, jamais écrite dans le dépôt
python ia/classement_genres.py --estimer     # coût estimé, aucun appel
python ia/classement_genres.py
```

Les 3 699 réponses de JEV sont gardées dans `ia/cache_jev.jsonl` : relancer le script ne repaie rien. Il demande
quand même une clé pour démarrer. Sans clé, le résultat est déjà disponible dans `donnees/genres_jev.csv`.
Détails : [`ia/README.md`](ia/README.md).

### 4. Site (Antonin)

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

Tests automatiques du site (27 tests : chiffres, pages, filtres) :

```bash
python -m unittest discover -s app/tests -t app
```

---

## Règles d'analyse décidées par le groupe

| Sujet | Règle |
|---|---|
| Nationalité | Premier pays du premier réalisateur crédité (ou du suivant si son origine est inconnue). |
| Longs / courts | L'analyse principale porte sur les **longs métrages**. Les courts restent disponibles en filtre. |
| Ressorties | Chaque film est compté **une seule fois, l'année de sa première présentation**. Les copies restaurées, hommages et autres ressorties sont retirés (filtre activé par défaut sur le site). |
| Genres | Analysés de **1990 à 2026** seulement : avant 1990, à peine 15 % des films ont un synopsis. |
| Genres incertains | Un film dont le genre est ambigu pour l'IA reste **sans genre** plutôt que d'être classé au hasard. |
| Palme d'or | Compte aussi le « Grand Prix », nom de la récompense suprême avant 1955 et de 1964 à 1974. |

## Principales limites

- **Fiches anciennes incomplètes** : les synopsis, années de production et nationalités manquent surtout avant
  1990. C'est le site du festival qui ne les donne pas, ce n'est pas une erreur du script.
- **Genres** : dix genres seulement (pas de Western ni de Fantastique). L'Animation est sans doute sous-estimée,
  car un synopsis dit rarement qu'un film est animé.
- **Long ou court** : le format est déduit de la section, car le site ne donne pas la durée de façon fiable.
- **Ressorties** : elles sont repérées à partir des sections et de l'écart entre l'année de production et l'année
  du festival. Quelques-unes peuvent manquer quand l'année de production est inconnue.

Le détail se trouve dans [`nettoyage/choix_nettoyage.md`](nettoyage/choix_nettoyage.md) et dans le livrable IA
(`rapport/`).

## Sources

- Données : [rétrospective du Festival de Cannes](https://www.festival-cannes.com/retrospective/). Le fichier
  `robots.txt` du site autorise le scraping (`Allow: /`).
- IA : JEV (TypeSafe AI), [jevplayground.com](https://jevplayground.com/).
- Carte du site : Natural Earth. Drapeaux : flag-icons (licence MIT).
