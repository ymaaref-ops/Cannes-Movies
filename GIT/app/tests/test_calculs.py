"""Vérifie les chiffres du site, sans l'ouvrir."""
import unittest

from calculs import donnees, pays, statistiques as stats


class TestCalculs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.films = donnees.charger()

    def test_aucun_film_perdu_a_la_jointure(self):
        self.assertEqual(len(self.films), 7128)
        self.assertTrue(self.films["url"].is_unique)
        self.assertTrue(self.films["statut"].notna().all())

    def test_genres(self):
        tous = self.films[(self.films["statut"] == "classe") & ~self.films["ressortie"]]
        self.assertEqual(len(tous), 2736)  # chiffre du PDF de Noah
        self.assertEqual(stats.genres_classes(self.films).value_counts("genre_principal")["Drame"], 1904)
        self.assertGreaterEqual(stats.genres_classes(self.films)["annee"].min(), 1990)

    def test_palmes(self):
        palmes = donnees.palmes(self.films)
        self.assertEqual(len(palmes), 97)
        self.assertEqual(palmes["annee"].iloc[0], 2026)
        self.assertEqual((palmes["affiche"] != "").sum(), 96)  # Scarecrow n'a pas d'affiche sur le site
        self.assertEqual(palmes.set_index("titre").loc["GISAENGCHUNG", "titre_fr"], "PARASITE")

    def test_tous_les_pays_sont_sur_la_carte(self):
        noms = set(self.films["nationalite"]) - {donnees.INCONNUE}
        noms |= set(self.films["pays"].map(pays.liste_pays).explode().dropna())
        self.assertEqual([n for n in noms if pays.code_pays(n) is None], [])

    def test_aucun_contour_vide(self):
        # un contour réduit à un point bloque le dessin des pays suivants sur le globe
        for f in pays.FRONTIERES["features"]:
            g = f["geometry"]
            for polygone in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
                self.assertGreater(len({tuple(p) for p in polygone[0]}), 2, f["properties"]["nom"])

    def test_part_de_la_france(self):
        parts = stats.parts_par_decennie(stats.nationalite_connue(self.films), "nationalite")
        self.assertEqual(parts["films"].sum(), 6129)  # même total que le globe
        france = parts[parts["nationalite"] == "France"].set_index("decennie")["part"]
        self.assertAlmostEqual(france["1970-1979"], 49.4, places=1)
        hors = self.films[~self.films["section"].isin(stats.SECTIONS_FRANCAISES)]
        parts = stats.parts_par_decennie(stats.nationalite_connue(hors), "nationalite")
        france = parts[parts["nationalite"] == "France"].set_index("decennie")["part"]
        self.assertAlmostEqual(france["1970-1979"], 24.0, places=1)

    def test_les_parts_font_100(self):
        parts = stats.parts_par_decennie(stats.nationalite_connue(self.films), "nationalite")
        for total in parts.groupby("decennie")["part"].sum():
            self.assertAlmostEqual(total, 100)

    def test_course(self):
        classement = stats.course(self.films)
        self.assertEqual(len(classement), 115)
        self.assertEqual([(p["nom"], p["iso2"], len(p["films"])) for p in classement[:3]],
                         [("France", "fr", 1590), ("États-Unis", "us", 805), ("Italie", "it", 378)])
        self.assertEqual(sum(len(p["films"]) for p in classement), 6129)  # même total que le globe
        self.assertTrue(all(sum(p["annees"].values()) == len(p["films"]) for p in classement))
        self.assertEqual(len({p["iso2"] for p in classement}), 115)  # un drapeau différent par pays

    def test_salle(self):
        salle = stats.salle(stats.genres_classes(self.films))
        self.assertEqual([p["nom"] for p in salle["periodes"]],
                         ["Toute la période", "1990-1999", "2000-2009", "2010-2019", "2020-2026"])
        for p in salle["periodes"]:
            self.assertEqual((sum(p["places"].values()), sum(p["films"].values())), (100, p["total"]))
            self.assertTrue(all(abs(p["places"][g] - 100 * n / p["total"]) < 1 for g, n in p["films"].items()))
        self.assertEqual((salle["periodes"][0]["places"]["Drame"], salle["periodes"][0]["films"]["Drame"]), (56, 1904))
        petite = stats.salle(stats.genres_classes(self.films).head(7))["periodes"][0]  # moins de 100 films : un fauteuil par film
        self.assertEqual(petite["places"], petite["films"])

    def test_accueil(self):
        d = stats.donnees_accueil(self.films)
        self.assertEqual(d["chiffres"], {"films": 7128, "differents": 6924, "courts": 1784, "connus": 6129, "pays": 115, "palmes": 97})
        self.assertEqual(sum(p["films"] for p in d["pays"].values()), 6129)
        self.assertEqual(sum(d["annees"].values()), 7128)
        # chaque Palme apparaît une seule fois : dans son pays ou dans « inconnues »
        self.assertEqual(sum(len(p["palmes"]) for p in d["pays"].values()) + len(d["inconnues"]), 97)
        self.assertEqual(len(d["pays"]["USA"]["palmes"]), 17)
        self.assertIn({"annee": 2021, "titre": "TITANE", "realisateurs": "Julia DUCOURNAU"}, d["pays"]["FRA"]["palmes"])
        self.assertEqual([f["annee"] for f in d["pays"]["KOR"]["a_verifier"]], [2019])  # Parasite

    def test_fiches_sections(self):
        fiches = stats.fiches_sections(self.films)
        self.assertEqual([(f["films"], f["courts"], f["palmes"]) for f in fiches],
                         [(3180, 1295, 97), (949, 0, 0), (2999, 489, 0)])
        self.assertEqual(sum(f["films"] for f in fiches), 7128)  # aucun film oublié
        self.assertEqual(sum(sum(f["annees"].values()) for f in fiches), 7128)
        self.assertEqual(list(fiches[2]["familles"].values()), [945, 881, 557, 489, 127])
        self.assertEqual(sum(fiches[2]["familles"].values()), 2999)
        sections = set(self.films["section"])
        self.assertEqual([s for noms in stats.FAMILLES.values() for s in noms if s not in sections], [])
        self.assertEqual(fiches[0]["realisateurs"]["Ken LOACH"], 15)
        self.assertEqual(fiches[2]["realisateurs"], {"Federico FELLINI": 18, "Claude LELOUCH": 15, "Jean-Luc GODARD": 14,
                                                     "Norman MCLAREN": 14})  # écrit aussi « Norman McLaren »
        self.assertEqual(len(fiches[1]["realisateurs"]), 5)  # 5 ex-aequo avec 4 films

    def test_filtrer(self):
        periode = (1946, 2026)
        self.assertEqual(len(stats.filtrer(self.films, periode, None, [])), 7128)  # aucun filtre : rien n'est retiré
        self.assertEqual(len(stats.filtrer(self.films, periode, "long", [])), 5344)
        self.assertEqual(len(stats.filtrer(self.films, periode, "court", [])), 1784)
        self.assertEqual(len(stats.filtrer(self.films, (1978, 2026), None, ["Un Certain Regard"])), 949)
        self.assertEqual(len(stats.filtrer(self.films, (1948, 1948), None, [])), 0)  # pas de festival
        # Règle du groupe : chaque film compté à sa première présentation, ressorties retirées
        self.assertEqual(len(stats.filtrer(self.films, periode, None, [], True)), 6327)
        self.assertEqual(len(stats.filtrer(self.films, periode, "long", [], True)), 4544)
        self.assertEqual(len(stats.genres_classes(stats.filtrer(self.films, periode, None, [], True))), 2732)

    def test_filtre_annee(self):
        d = stats.donnees_accueil(self.films)
        def annee(a):  # films, pays en clair, films sans nationalité
            par_pays = [p["annees"][a] for p in d["pays"].values() if a in p["annees"]]
            return d["annees"][a], len(par_pays), d["annees"][a] - sum(par_pays)
        self.assertEqual(annee(1965), (52, 13, 31))
        self.assertEqual(annee(2019), (120, 35, 2))
        self.assertTrue(all(annee(a)[2] >= 0 for a in d["annees"]))
        self.assertNotIn(1948, d["annees"])  # pas de festival


if __name__ == "__main__":
    unittest.main()
