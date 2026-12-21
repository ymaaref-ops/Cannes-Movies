# Passation — Scraper de la rétrospective du Festival de Cannes

Ce dossier contient tout ce qu'il faut pour reprendre le projet : le code, les données déjà
récupérées et cette notice.

**Objectif :** récupérer tous les films présentés au Festival de Cannes de 1946 à 2026
(rubrique *Rétrospective* de https://www.festival-cannes.com/retrospective/), avec pour
chaque film : réalisateur(s) et leur origine, année de production, pays, prix, sélections,
casting, crédits et synopsis.

**État :** terminé et fonctionnel. Dernier scraping complet le 15/12/2026 :
**7 128 films** et **4 826 réalisateurs**, sans erreur.

---

## Contenu du dossier

```
passation_cannes/
├── README.md                    ← cette notice
├── cannes_scraper.py            ← le script (Python)
├── requirements.txt             ← bibliothèques nécessaires
└── donnees/
    ├── cannes_films.csv         ← RÉSULTAT : 1 ligne par film (à ouvrir dans Excel)
    ├── cannes_films.json        ← même chose au format JSON
    └── cache/
        ├── cannes_films.jsonl          ← sauvegarde brute des fiches films
        └── cannes_realisateurs.jsonl   ← sauvegarde brute des pages réalisateurs
```

Le fichier à utiliser au quotidien est **`donnees/cannes_films.csv`**.

---

## Installation (une seule fois)

Il faut Python 3 (testé avec Python 3.14).

```bash
cd passation_cannes
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Lancer le script

```bash
cd passation_cannes
source venv/bin/activate
python cannes_scraper.py
```

Options utiles :

| Commande | Effet |
|---|---|
| `python cannes_scraper.py` | toutes les années (1946 → 2026) |
| `python cannes_scraper.py --start 2024 --end 2026` | seulement certaines années |
| `python cannes_scraper.py --workers 4` | moins de requêtes en parallèle (défaut : 10) |
| `python cannes_scraper.py --delay 1` | pause plus longue entre requêtes (défaut : 0,5 s) |

**Bon à savoir :**
- ⚠️ Avec `--start` / `--end`, le CSV et le JSON sont **réécrits avec seulement ces années**.
  Pour retrouver le fichier complet, relancer sans option : ça ne prend que quelques
  secondes, grâce au cache.
- Le cache est déjà rempli. Relancer le script ne refait donc **que ce qui manque** et
  régénère le CSV en quelques secondes. C'est ce qu'il faut faire après l'édition 2027 :
  la nouvelle année sera détectée toute seule.
- Pour **tout refaire de zéro** (par exemple si le site a mis à jour des fiches), supprimer
  le dossier `donnees/cache/` puis relancer. Durée : environ 15 à 20 minutes.
- Le script peut être arrêté avec Ctrl+C à tout moment. Au prochain lancement, il reprend là
  où il s'était arrêté.
- Erreur `command not found: python` → le `venv` n'est pas activé
  (`source venv/bin/activate`), ou utiliser `python3`.
- Si beaucoup de lignes `!! échec` apparaissent, le site freine le script : faire Ctrl+C
  puis relancer avec `--workers 4 --delay 1`.

---

## Comment fonctionne le script

1. **Liste des années** — page `/retrospective/` → 79 éditions (pas de festival en 1948
   ni en 1950).
2. **Liste des films par année** — page `/retrospective/<année>/` → liens vers les fiches
   `/f/<film>/`.
3. **Fiche de chaque film** — page `/f/<film>/` → titre, réalisateurs, sélections, prix,
   synopsis, année de production, pays, crédits, casting.
4. **Page de chaque réalisateur** — page `/p/<nom>/` (ex. `/p/pedro-almodovar/`) → le pays
   écrit sous son nom = son origine. Le lien est trouvé dans les crédits du film. Chaque
   réalisateur n'est récupéré qu'une fois, même s'il a plusieurs films.
5. **Export** — `donnees/cannes_films.csv` et `donnees/cannes_films.json`.

Outils : `requests` pour télécharger les pages, `BeautifulSoup` pour lire le HTML,
`ThreadPoolExecutor` pour faire plusieurs requêtes en parallèle.

---

## Colonnes du CSV

Le séparateur est le **point-virgule** (`;`). Dans une même cellule, les listes sont séparées
par ` | `.

| Colonne | Contenu | Exemple |
|---|---|---|
| `titre` | titre original | `ALL ABOUT EVE` |
| `realisateurs` | réalisateur(s) | `Jean-Pierre DARDENNE \| Luc DARDENNE` |
| `origine_realisateurs` | origine de chaque réalisateur, dans le même ordre (`?` = non indiquée) | `Belgique \| Belgique` |
| `annees_festival` | édition(s) où le film a été présenté | `1951` |
| `selections` | sélection(s) | `En Compétition \| Longs Métrages` |
| `prix` | prix reçus | `Palme d'or (Unanimité) 1955` |
| `annee_production` | année de production | `1976` |
| `pays` | pays de production | `France, Belgique` |
| `casting` | acteurs (et rôle si indiqué) | `Alvilda LYNEBORG LASSEN (Agnes) \| …` |
| `credits` | équipe technique (nom et poste) | `William GOLDMAN (Scénario / Dialogues) \| …` |
| `synopsis` | résumé | |
| `url` | lien vers la fiche du film | |

Si Excel affiche tout dans une seule colonne : **Données → Convertir → Délimité →
Point-virgule**.

---

## Taux de remplissage et limites connues

Les cases vides viennent du **site lui-même**, pas d'un bug : les fiches anciennes sont
souvent incomplètes (par exemple, en 1946 et 1964, aucune année de production n'est indiquée).

| Information | Films renseignés (sur 7 128) |
|---|---|
| Crédits | ~99 % |
| Pays | ~88 % |
| Origine du réalisateur | 6 129 (86 %) |
| Casting | ~71 % |
| Synopsis | ~58 % |
| Année de production | ~42 % |
| Prix | ~16 % (normal : tous les films ne sont pas primés) |

Autres points :
- 73 films ayant plusieurs réalisateurs ont un `?` pour l'un d'eux : le site n'indique pas
  le pays de ce réalisateur.
- 4 pages de réalisateurs sur 4 830 n'ont pas pu être récupérées.
- Si le site change sa structure HTML, il faudra adapter les sélecteurs dans les fonctions
  `parse_year_page`, `parse_film_page` et `parse_person_page`.

---

## Choix faits pendant le projet

- **Colonnes retirées à la demande :** section, titre français, durée, affiche.
- **Contacts des fiches films non récupérés :** ce bloc contient des e-mails de personnes, et
  on n'en avait pas besoin.
- **En-têtes navigateur :** le script envoie les en-têtes d'une vraie requête Chrome (récupérés
  avec un « curl converter »), plus le cookie de langue `wp-wpml_current_language=fr`.
- **Pas de cookie `cf_clearance` :** c'est un jeton Cloudflare temporaire, lié à un navigateur.
  Le réutiliser reviendrait à contourner la protection anti-robots du site, et le site répond
  très bien sans lui.
- **`timeout=20` dans le code :** c'est le temps d'attente maximum d'une requête, pas sa
  durée. Le baisser n'accélère rien. Pour aller plus vite, on joue sur `--workers` et
  `--delay`.
- Le fichier `robots.txt` du site autorise le scraping (`Allow: /`).
