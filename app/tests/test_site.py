"""Ouvre chaque page du site comme un visiteur et vérifie qu'aucune ne plante."""
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

APP = Path(__file__).parent.parent / "app.py"
PAGES = ["nationalites", "genres", "fiabilite"]  # les pages qui ont des filtres


def ouvrir(page, reglage=None):
    """Lance le vrai app.py sur la page voulue, désignée par son adresse (ex. « genres »)."""
    app = AppTest.from_file(APP, default_timeout=60)
    if page:  # Streamlit repère une page par l'empreinte de son adresse ; AppTest ne sait pas cliquer sur le menu
        app._page_hash = calc_hash(page)
    app.run()
    if reglage:
        reglage(app)
        app.run()
    return app


class TestSite(unittest.TestCase):
    def verifier(self, reglage=None):
        for page in PAGES:
            with self.subTest(page=page):
                self.assertEqual([e.value for e in ouvrir(page, reglage).exception], [])

    def test_accueil(self):
        self.assertEqual([e.value for e in ouvrir("").exception], [])

    def test_chaque_adresse_ouvre_la_bonne_page(self):
        titres = {"nationalites": "Quels pays", "sections": "Les sections", "genres": "Quels genres",
                  "palmes": "Les 97 Palmes", "fiabilite": "Peut-on se fier"}
        for page, debut in titres.items():
            with self.subTest(page=page):
                self.assertTrue(ouvrir(page).title[0].value.startswith(debut))

    def test_palmes(self):
        app = ouvrir("palmes")
        cartes = lambda: sum(h.proto.body.count("<a href=") for h in app.get("html"))
        self.assertEqual([e.value for e in app.exception], [])
        self.assertEqual(cartes(), 97)
        app.selectbox[0].set_value("États-Unis").run()
        self.assertEqual(cartes(), 17)
        app.button_group[0].set_value("2010-2019").run()
        self.assertEqual(cartes(), 1)  # The Tree of Life
        app.button_group[0].set_value("1946-1949").run()
        app.selectbox[0].set_value("Iran").run()
        self.assertEqual((cartes(), len(app.info)), (0, 1))

    def test_sections(self):
        app = ouvrir("sections")
        for nom, films in [("En Compétition", 3180), ("Un Certain Regard", 949), ("Toutes les autres sections", 2999)]:
            app.button(key=f"films {nom}").click().run()
            self.assertEqual([e.value for e in app.exception], [])
            self.assertEqual([len(d.value) for d in app.dataframe], [films])

    def test_sans_filtre(self):
        self.verifier()

    def test_sans_sections_francaises(self):
        app = ouvrir("nationalites")
        france = lambda: next(d.value.set_index("Pays")["Films"]["France"] for d in app.dataframe)
        self.assertEqual(france(), 1590)
        app.toggle[0].set_value(True).run()
        self.assertEqual([e.value for e in app.exception], [])
        self.assertLess(france(), 1590)

    def test_totaux_comme_le_globe(self):
        genres = ouvrir("genres")
        self.assertIn("pour 3\u202f420 films", " ".join(m.value for m in genres.caption))
        self.assertIn("2000-2009 : 94 %", " ".join(m.value for m in genres.caption))  # 95 % avec les synopsis non lus par l'IA
        nationalites = ouvrir("nationalites")
        self.assertIn(6129, [d.value["Films"].sum() for d in nationalites.dataframe if "Films" in d.value])

    def test_courts(self):
        self.verifier(lambda a: a.sidebar.radio[0].set_value("Courts métrages"))

    def test_periode_ancienne(self):
        self.verifier(lambda a: a.sidebar.slider[0].set_value((1946, 1949)))

    def test_aucun_film(self):
        self.verifier(lambda a: (a.sidebar.slider[0].set_value((1946, 1950)),
                                 a.sidebar.multiselect[0].set_value(["La Cinef"])))


if __name__ == "__main__":
    unittest.main()
