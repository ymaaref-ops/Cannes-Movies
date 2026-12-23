# ia/ — Classement des genres par IA (JEV)

Responsable : Noah. Le genre n'existe pas sur le site du festival : il est déduit du synopsis
par JEV (TypeSafe AI), l'IA fournie par le professeur. Méthode complète, résultats et limites :
[`rapport/Classement des genres par IA (JEV) - Noah.pdf`](<../rapport/Classement des genres par IA (JEV) - Noah.pdf>).

| Fichier | Contenu |
|---|---|
| `classement_genres.py` | le script : 10 genres et leurs descriptions, règle du doute, repérage des ressorties |
| `cache_jev.jsonl` | les 3 699 réponses de JEV déjà payées : relancer le script ne repaie rien |
| `requirements.txt` | bibliothèques du script (pandas, requests) |
| `../donnees/genres_jev.csv` | RÉSULTAT : 1 ligne par film (7 128), jointure par `url` |

## Comment ça marche

1. **Choix des films.** Seuls les films qui ont un synopsis et qui sont présentés en 1990 ou après sont envoyés
   à JEV (3 699 films). Avant 1990, trop peu de films ont un synopsis pour que les chiffres aient un sens.
2. **Question posée à JEV.** Pour chaque synopsis, JEV choisit parmi 10 genres, chacun décrit en une phrase :
   Comédie, Drame, Romance, Action, Aventure, Thriller, Science-Fiction, Horreur, Animation, Documentaire.
   Il renvoie une probabilité par genre et un score de confiance.
3. **Décision.** Le script n'attribue un genre que si la réponse est nette (règle du doute ci-dessous).
4. **Ressorties.** Les copies restaurées, hommages et films présentés 3 ans ou plus après leur production sont
   marqués `ressortie = oui`, pour que chaque film soit compté à sa première présentation.

### La règle du doute : ne jamais classer au hasard

| Situation | Décision |
|---|---|
| Genre principal sous 50 % (70 % si le synopsis fait moins de 60 caractères) | `doute`, aucun genre |
| Moins de 15 points d'écart entre les deux premiers genres | `doute`, aucun genre |
| Confiance de JEV sous 0,50 | `doute`, aucun genre |
| Deux genres à 40 % ou plus, qui totalisent 85 % ou plus | classé avec les deux genres (`ambigu_deux_genres = oui`) |
| Un autre genre à 30 % ou plus | genre secondaire |

Les seuils ont été fixés sur un test de 50 films, puis vérifiés à la main sur un échantillon du classement complet.

## Résultats

2 964 films analysés (1990-2026, tous formats, hors ressorties) : **2 736 classés (92 %)**, 228 laissés en doute.
Coût total : **0,11 $** (2,6 millions de tokens), pour un budget de 15 $.

| Genre principal | Films | Part |
|---|---:|---:|
| Drame | 1 570 | 57,4 % |
| Documentaire | 316 | 11,5 % |
| Thriller | 294 | 10,7 % |
| Romance | 182 | 6,7 % |
| Comédie | 147 | 5,4 % |
| Aventure | 58 | 2,1 % |
| Horreur | 53 | 1,9 % |
| Action | 49 | 1,8 % |
| Science-Fiction | 46 | 1,7 % |
| Animation | 21 | 0,8 % |

Le site affiche par défaut les longs métrages seulement (2 034 films classés) : les parts y diffèrent un peu.

## Limites

- **Animation et Documentaire** sont des formats plus que des genres : un film d'animation dramatique est classé
  dans l'un ou l'autre selon ce que le synopsis met en avant.
- **Pas de genre « Fantastique »** : on s'en tient aux 10 genres ; ces films sont rangés dans le genre le plus proche ou laissés en doute.
- **Synopsis très courts** : moins d'information, d'où un seuil plus strict (70 %).
- **Drame domine** : beaucoup de films de festival le sont, mais le Drame sert aussi de genre refuge quand le synopsis est peu marqué.
- Une partie de la hausse du documentaire vient de Cannes Classics (documentaires sur l'histoire du cinéma).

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
