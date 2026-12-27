import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest as B
import labo
import labo_pertes as P
import strategie as S


def marche(graine, n=9000):
    r, x, b = random.Random(graine), 100.0, []
    for i in range(n):
        o, x = x, x * (1 + .0006 * math.sin(i / 700) + r.gauss(.00015, .006))
        b.append([i * S.HEURE, o, max(o, x) * (1 + r.random() * .002), min(o, x) * (1 - r.random() * .002), x, r.lognormvariate(3, .7)])
    return b


class TestPertes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prix = {c: marche(c) for c in ("BTC", "ETH", "SOL", "XRP")}

    def test_reproductible_et_complet(self):
        mini, P.MINI = P.MINI, 15
        try:
            a, b = P.etudier(self.prix, 20), P.etudier(self.prix, 20)
        finally:
            P.MINI = mini
        self.assertEqual(a, b)
        self.assertEqual(sum(x["n"] for x in a["annees"]), a["n"])
        self.assertLessEqual(len(a["lecons"]), 3)
        self.assertTrue(all(x["sur"] < 0 for x in a["lecons"]))

    def test_signaux_sans_le_futur(self):
        cfg = labo.config("equilibre", {})
        court = {c: b[:6000] for c, b in self.prix.items()}
        a = P.signaux({c: S.analyser(b) for c, b in self.prix.items()}, cfg)
        z = P.signaux({c: S.analyser(b) for c, b in court.items()}, cfg)
        lim = 5800 * S.HEURE
        f = lambda l: [(s["t"], s["c"], s["v"]) for s in l if s["fin"] < lim]
        self.assertGreater(len(f(z)), 5)
        self.assertEqual(f(a), f(z))  # ce qu'on savait au moment de l'achat ne dépend pas de la suite

    def test_une_vraie_lecon_est_trouvee(self):
        """On fabrique des achats où le week-end fait perdre : la leçon doit sortir, et le hasard ne doit pas en créer."""
        r = random.Random(5)

        def faux(biais):
            l = []
            for i in range(1500):
                t = i * 9 * S.HEURE
                v = {k: 0 for k in P.CASES} | {"weekend": (t // S.JOUR + 3) % 7 >= 5, "heure": t // S.HEURE % 24}
                l.append({"t": t, "c": "BTC", "i": 0, "fin": t, "stop": .01, "v": v, "r": r.gauss(.1, 1) - biais * v["weekend"]})
            return l
        l = faux(1.5)
        _, lecons = P.apprendre(l[:900], l[900:], random.Random(1))
        self.assertEqual([x["cas"] for x in lecons][:1], ["le week-end"])
        self.assertLess(lecons[0]["ecart2"], -1)
        l = faux(0)
        self.assertLessEqual(len(P.apprendre(l[:900], l[900:], random.Random(1))[1]), 1)

    def test_weekend(self):
        lundi = 4 * S.JOUR  # 5 janvier 1970
        self.assertEqual([(lundi + k * S.JOUR) // S.JOUR % 7 for k in (0,)], [4])
        self.assertEqual([((lundi + k * S.JOUR) // S.JOUR + 3) % 7 >= 5 for k in range(7)], [False] * 5 + [True] * 2)

    def test_stop_qui_monte(self):
        n = 40
        f = {"t": [i * S.HEURE for i in range(n)], "o": [100.0] * n, "h": [100.5] * n, "l": [99.5] * n, "c": [100.0] * n, "atr": [1.0] * n}
        cfg = {**labo.config("equilibre", {}), "slippage": 0, "frais": 0}
        self.assertIsNone(P.suiveur(f, 5, 3, cfg, 0))
        f["h"][10], f["l"][12] = 120.0, 100.0  # monte à 120, puis retombe : vendu à 117, pas à 100
        for k in ("o", "c"):
            f[k][11] = f[k][12] = 118.0
        f["h"][11] = f["h"][12] = 118.5
        f["l"][11] = 117.5
        self.assertAlmostEqual(P.suiveur(f, 5, 3, cfg, 0), 17.0)

    def test_meme_resultat_que_le_backtest(self):
        cfg = labo.config("equilibre", {})
        series = {c: S.analyser(b) for c, b in self.prix.items()}
        l = P.signaux(series, cfg)
        for s in l[:20]:
            d = S.decider(series[s["c"]], s["i"], cfg, P.ECARTS.get(s["c"], .15), None)
            self.assertAlmostEqual(s["r"], B.suite(series[s["c"]], s["i"], d["stop_rel"], d["objectif_rel"], cfg, P.ECARTS.get(s["c"], .15))[0])


if __name__ == "__main__":
    unittest.main()
