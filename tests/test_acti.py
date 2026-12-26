"""python -m unittest discover tests   (aucune connexion nécessaire)

Les bougies ci-dessous sont fabriquées : elles servent UNIQUEMENT à vérifier le code.
"""
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest as B
import strategie as S

H = S.HEURE
T0 = 1_760_000_400_000 // S.JOUR * S.JOUR


def marche(n, graine=1, prix=100.0):
    r, b = random.Random(graine), []
    for i in range(n):
        o = prix
        c = o * (1 + r.gauss(0.0004 * math.sin(i / 150) + 0.0001, 0.006))
        b.append([T0 + i * H, o, max(o, c) * (1 + abs(r.gauss(0, .002))), min(o, c) * (1 - abs(r.gauss(0, .002))), c, r.uniform(5, 30)])
        prix = c
    return b


class Indicateurs(unittest.TestCase):
    def test_valeurs_connues(self):
        self.assertEqual(S.ema([1, 2, 3, 4, 5], 3), [None, None, 2, 3, 4])
        c = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28]
        self.assertAlmostEqual(S.rsi(c)[14], 70.46, places=1)  # exemple classique de Wilder
        self.assertEqual(S.rsi([5.0] * 20)[-1], 50)

    def test_pas_de_futur(self):
        b = marche(1500)
        f = S.analyser(b)
        for i in (1210, 1307, 1444):
            g = S.analyser(b[:i + 1])
            for k in f:
                self.assertEqual(f[k][i], g[k][i], k)

    def test_backtest_pas_de_futur(self):
        b = marche(3000)
        court = B.simuler({"BTC-EUR": b[:2500]}, S.DEFAUT, arret_drawdown=False)["trades"]
        long = B.simuler({"BTC-EUR": b}, S.DEFAUT, arret_drawdown=False)["trades"]
        self.assertGreater(len(court), 5)
        self.assertEqual(court[:-1], long[:len(court) - 1])


class Risque(unittest.TestCase):
    def test_taille_document(self):
        self.assertAlmostEqual(S.taille(1000, 1000, 1, .02, .0028, S.DEFAUT), 219.298, places=2)

    def test_trop_petit_on_renonce(self):
        self.assertEqual(S.taille(1000, 1000, 100, .02, .0028, S.DEFAUT, {"pas": "1", "min": 5, "min_devise": 0}), 0)

    def test_limites(self):
        L = lambda cap, tr=(): S.limites(T0 + 10 * H, cap, 1000, 1000, 1000, list(tr), S.DEFAUT)
        self.assertEqual(L(990), [])
        self.assertIn("Perte maximale du jour atteinte", L(985))
        self.assertIn("DRAWDOWN", L(950))
        perte = {"entree": T0, "sortie": T0 + 9 * H, "pnl": -1}
        self.assertIn("Repos après une perte", L(999, [perte]))
        self.assertTrue(any("affilée" in x for x in L(999, [perte] * 4)))

    def test_stop_ne_descend_jamais(self):
        p = {"entree_prix": 100, "stop_initial": 98, "stop": 98, "plus_haut": 100, "cout_rel": .003}
        avant = 98
        for h in (101, 102.5, 104, 103, 99, 108):
            S.suivre(p, h, 1.0, S.DEFAUT)
            self.assertGreaterEqual(p["stop"], avant)
            avant = p["stop"]
        self.assertAlmostEqual(p["stop"], 105)


if __name__ == "__main__":
    unittest.main()
