import json
import math
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest as B
import labo
import labo_lent as L
import strategie as S


class Marche:
    """Faux Revolut X : prix tirés au sort, toujours les mêmes, avec quelques heures manquantes."""
    def paires(self):
        return {f"{c}-EUR": {} for c in ("BTC", "ETH", "SOL")}

    def prix(self, l):
        return 0, {p: {"bid": 99.9, "ask": 100.0} for p in l}

    def bougies(self, p, a, z):
        r, b, x = random.Random(p), [], 100.0
        for i in range(int((z - a) // S.HEURE)):
            o, x = x, x * (1 + r.gauss(0.0003 * math.sin(i / 150), .006))
            if p[0] == "B" or r.random() > .002:
                b.append([a + i * S.HEURE, o, max(o, x) * 1.002, min(o, x) * .998, x, r.uniform(5, 30)])
        return b


class TestLabo(unittest.TestCase):
    def test_reproductible_et_cahier(self):
        with tempfile.TemporaryDirectory() as d:
            un, deux = os.path.join(d, "1.json"), os.path.join(d, "2.json")
            labo.main(un, None, Marche(), 150, 40)
            labo.main(deux, un, Marche(), 150, 40)
            a, b = json.load(open(un)), json.load(open(deux))
        self.assertEqual(a["lignes"], b["lignes"])
        self.assertEqual(len(b["cahier"]), 2)
        self.assertEqual([l["id"] for l in a["lignes"]], [e[0] for e in labo.ESSAIS])
        self.assertLess(a["coupe"], a["fin"])

    def test_trous_comptes(self):
        b = [[i * S.HEURE, 1, 1, 1, 1, 1] for i in range(100) if i not in (50, 51, 52, 98)]
        q = labo.qualite(b)
        self.assertEqual((q["manque"], q["plus_long"], q["manque_48h"]), (4, 3, 2))

    def test_suite(self):
        n = 30
        f = {"t": [i * S.HEURE for i in range(n)], "o": [100.0] * n, "h": [101.0] * n, "l": [99.0] * n, "c": [100.0] * n}
        cfg = labo.config("equilibre", {})
        self.assertIsNone(B.suite(f, 5, .05, .1, cfg))  # rien de touché : pas encore fini
        f["h"][10] = 120.0
        r, motif, duree = B.suite(f, 5, .05, .1, cfg)
        self.assertEqual((motif, duree), ("Objectif atteint", 5))
        self.assertTrue(9 < r < 10)  # 10 % moins les frais
        f["l"][8] = 80.0
        self.assertEqual(B.suite(f, 5, .05, .1, cfg)[1], "Stop-loss")
        f["l"][6] = 100.0  # le prix ne redescend pas : l'ordre d'attente n'est pas servi
        self.assertIsNone(B.suite(f, 5, .05, .1, cfg, attente=True))

    def test_regles_lentes(self):
        r, prix = random.Random(3), {}
        for c in ("BTC", "ETH"):
            x, b = 100.0, []
            for i in range(900):
                o, x = x, x * (1 + r.gauss(.002 * math.sin(i / 90), .03))
                b.append([i * L.JOUR, o, max(o, x) * 1.01, min(o, x) * .99, x])
            prix[c] = b
        self.assertEqual(L.etudier(prix, 20)["lignes"], L.etudier(prix, 20)["lignes"])
        for genre, n in (("moyenne", 100), ("record", 55)):  # changer le futur ne change pas les décisions passées
            a = L.positions(prix["BTC"], genre, n, True)
            b = L.positions(prix["BTC"][:600] + [[t, 1, 1, 1, 1] for t in range(300)], genre, n, True)
            self.assertEqual(a[:600], b[:600])
            self.assertTrue(any(a))
        plat = [[i * L.JOUR, 100, 100, 100, 100] for i in range(10)]
        g, ordres = L.jouer([plat], [[1.0] * 10], 1, 10)
        self.assertEqual(ordres, 1)
        self.assertAlmostEqual(sum(g), -L.COUT)  # prix plat : on ne perd que le coût d'un seul ordre


if __name__ == "__main__":
    unittest.main()
