# ia/ — Classement des genres par IA (JEV)

Responsable : Noah. Le genre n'existe pas sur le site du festival : il est déduit du synopsis
par JEV (TypeSafe AI), l'IA fournie par le professeur. Méthode, résultats et limites :
`rapport/` (PDF « Classement des genres par IA (JEV) »).

| Fichier | Contenu |
|---|---|
| `classement_genres.py` | le script : 10 genres et leurs descriptions, règle du doute, repérage des ressorties |
| `cache_jev.jsonl` | les 3 699 réponses de JEV déjà payées : relancer le script ne repaie rien |
| `requirements.txt` | bibliothèques du script (pandas, requests) |
| `../donnees/genres_jev.csv` | RÉSULTAT : 1 ligne par film (7 128), jointure par `url` |

## Utiliser le résultat

Pour les statistiques de genre, garder `statut = classe` et `ressortie = non` (2 736 films).
Les ressorties (copies restaurées, hommages, films présentés 3 ans ou plus après leur
production) sont à exclure de toute statistique par année, pas seulement pour les genres.

## Relancer le classement

Depuis la racine du dépôt :

```bash
pip install -r ia/requirements.txt
export TYPESAFE_API_KEY="..."                      # clé JEV, jamais dans un fichier du dépôt
python ia/classement_genres.py --estimer           # coût estimé, aucun appel
python ia/classement_genres.py                     # gratuit tant que cache_jev.jsonl est là
```

Les seuils se changent en option sans rien repayer (`--proba-min`, `--ecart-min`,
`--confiance-min`, `--seuil`, `--ambigu-min`, `--somme-min`) : `python ia/classement_genres.py -h`.
Le script lit `donnees/cannes_films.csv` (jamais modifié) et écrit `donnees/genres_jev.csv`.
