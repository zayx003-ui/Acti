import unittest

import controle
import garde
from strategie import HEURE as H

PRIX = {"bid": 100.0, "ask": 100.1, "indice": 100.05}


def bougies(n=800, sans=()):
    return [[i * H, 100.0, 101.0, 99.0, 100.0, 5.0] for i in range(n) if i not in sans]


class TestControle(unittest.TestCase):
    def test_bonnes_donnees(self):
        self.assertEqual(controle.controler(bougies(), 799 * H, PRIX), [])

    def test_douteuses(self):
        fin = 799 * H
        self.assertIn("périmées", controle.controler(bougies(), 800 * H)[0])
        self.assertIn("48 dernières", controle.controler(bougies(sans=(790, 791, 792)), fin)[0])
        self.assertIn("30 jours", controle.controler(bougies(sans=range(300, 320)), fin)[0])
        b = bougies()
        b[-10][4] = 200.0
        self.assertIn("Pic", controle.controler(b, fin)[0])
        self.assertIn("éloigné", controle.controler(bougies(), fin, {"bid": 130, "ask": 131})[0])
        b = bougies()
        for x in b[-24:]:
            x[5] = 0.0
        self.assertIn("aucun échange", controle.controler(b, fin)[0])

    def test_vrai_krach_accepte(self):
        """Une chute qui reste basse est un vrai mouvement, pas une erreur."""
        b = bougies()
        for x in b[-10:]:
            x[1:5] = [60.0, 61.0, 59.0, 60.0]
        self.assertEqual(controle.controler(b, 799 * H, {"bid": 60, "ask": 60.1}), [])


class TestGarde(unittest.TestCase):
    def test_refus(self):
        self.assertIsNone(garde.refus(PRIX, 1000, 0))
        self.assertEqual(garde.refus(PRIX, 500_000, 0), "Prix trop vieux")
        self.assertIn("Écart", garde.refus({**PRIX, "ask": 101.0, "indice": 100.5}, 0))
        self.assertIn("mondial", garde.refus({**PRIX, "indice": None}, 0))
        self.assertIn("éloigné", garde.refus({**PRIX, "indice": 102.0}, 0))


if __name__ == "__main__":
    unittest.main()
