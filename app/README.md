# app/ — Le site « Cannes 1946-2026 »

Responsable : Antonin. Le site lit les fichiers produits par le groupe et les affiche. Il ne modifie jamais ces fichiers.

## Lancer le site

Depuis la racine du dépôt, (testé avec Python 3.12) :

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

Une connexion internet est nécessaire pour le globe, les drapeaux, la police et les affiches.

## D'où viennent les données

Les dossiers n'échangent que des fichiers, reliés par la colonne `url`. Le site n'importe le code de personne.

```
scraping/cannes_scraper.py (Léo) ──► cannes_films.csv / .json
                                        │
                                        ├──► nettoyage/nettoyage_cannes.py (Victor) ──► cannes_films_clean.csv ──┐
                                        │                                                                        ├──► app/ (Antonin)
                                        └──► ia/classement_genres.py (Noah) ──────────► genres_jev.csv ──────────┤
                                                                                                                 │
                                             app/outils/affiches_palmes.py (Antonin) ─► affiches_palmes.csv ─────┘
```

**Deux scripts de récupération, deux rôles différents :**

| | `scraping/cannes_scraper.py` (Léo) | `app/outils/affiches_palmes.py` (Antonin) |
|---|---|---|
| Rôle | LE scraping du projet : toutes les données analysées | complément d'affichage pour une seule page du site |
| Pages lues | 7 128 fiches de films et 4 830 pages de réalisateurs | les 97 fiches des Palmes d'or |
| Résultat | `donnees/cannes_films.json` / `.csv` | `donnees/affiches_palmes.csv` : affiche et titre français |
| Utilisé par | nettoyage, IA, toutes les statistiques | la page « Palmes d'or » uniquement |

L'affiche et le titre français avaient été retirés du script de Léo à la demande du groupe, car ils ne servent à
aucune analyse. Aucune image n'est copiée : le fichier ne garde que l'adresse de l'image sur le site du festival.

## Organisation du code

| Élément | Rôle | Affiche quelque chose ? |
|---|---|---|
| `app.py` | point d'entrée : menu et filtres | oui |
| `vues/` | un fichier par page, avec une fonction `afficher()` | oui |
| `affichage.py` | outils communs aux pages : format des nombres, lecture des gabarits | oui |
| `calculs/donnees.py` | lit les CSV et les réunit en un seul tableau | non |
| `calculs/pays.py` | noms, codes et contours des pays | non |
| `calculs/statistiques.py` | tous les chiffres du site | non |
| `gabarits/` | pages HTML et feuilles de style CSS | |
| `ressources/` | contours des pays et drapeaux | |
| `outils/` | script lancé à la main, jamais par le site | non |
| `tests/` | vérifications automatiques | |

Règle suivie : `app.py` appelle `vues/`, qui appelle `calculs/`, jamais l'inverse. Les calculs ne connaissent pas
Streamlit : ils se testent sans ouvrir le site. Chaque page reçoit ses données en paramètre.

**Ajouter une page** : créer `vues/ma_page.py` avec une fonction `afficher(films)`, puis l'ajouter au menu dans `app.py`.

## Tests

```bash
python -m unittest discover -s app/tests -t app
```

- `test_calculs.py` : les chiffres (7 128 films, 97 Palmes d'or, 115 pays…)
- `test_site.py` : chaque page s'ouvre, avec et sans filtres
- `test_affiches.py` : la lecture d'une fiche du festival, sans internet
