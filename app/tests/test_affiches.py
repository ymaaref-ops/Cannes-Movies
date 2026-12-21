"""Vérifie la lecture d'une fiche du festival, sur des extraits de pages (aucun accès à internet)."""
import base64
import unittest

from outils.affiches_palmes import lire_fiche


def fiche(onglet, fichier_image):
    adresse = "https://exemple.test/" + base64.b64encode(fichier_image).decode().rstrip("=")
    return (f'<title>{onglet} - Festival de Cannes</title><h1 class="entry-title" itemprop="name">GISAENGCHUNG</h1>'
            f'<img itemprop="image" alt="" src="{adresse}">'), adresse


class TestAffiches(unittest.TestCase):
    def test_titre_francais_et_affiche(self):
        page, adresse = fiche("GISAENGCHUNG (PARASITE)", b"affiche.jpg")
        self.assertEqual(lire_fiche(page), ("PARASITE", adresse))

    def test_ni_titre_francais_ni_affiche(self):
        page, _ = fiche("GISAENGCHUNG", b"default-image.png")  # image grise du site : elle ne compte pas
        self.assertEqual(lire_fiche(page), ("", ""))


if __name__ == "__main__":
    unittest.main()
