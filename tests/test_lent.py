import json
import unittest

import lent

J = lent.JOUR


def jours(prix, fin=400):
    return [[(fin - len(prix) + i) * J, p, p, p, p] for i, p in enumerate(prix)]


class TestLent(unittest.TestCase):
    def setUp(self):
        self.e, self.now = {}, 400 * J + 1000
        self.t = lambda a, b: {"BTC-EUR": {"bid": a * .999, "ask": a}, "ETH-EUR": {"bid": b * .999, "ask": b}}

    def test_achete_garde_vend(self):
        monte, plat = jours([100 + i for i in range(200)]), jours([100.0] * 200)
        lire = lambda k: monte if k == "BTC" else plat
        faits = lent.passer(self.e, self.t(299, 100), lire, self.now, .0009)
        self.assertEqual({(i, k, d) for i, k, d in faits}, {(i, "BTC", True) for i in ("duo100", "record", "vote")})
        self.assertEqual(lent.passer(self.e, self.t(299, 100), lire, self.now + 1800_000, .0009), [])  # une décision par jour
        v = lent.vue(self.e, self.t(299, 100))
        g = {c["id"]: c["gain"] for c in v["comptes"]}
        self.assertTrue(-.2 < g["duo100"] < 0 and -.2 < g["record"] < 0 and g["creux"] == 0)  # moitié investie, on a payé l'écart et les frais
        self.now += J
        chute = jours([100 + i for i in range(200)] + [50.0], 401)
        plat2 = jours([100.0] * 201, 401)
        faits = lent.passer(self.e, self.t(50, 100), lambda k: chute if k == "BTC" else plat2, self.now, .0009)
        self.assertEqual({(k, d) for _, k, d in faits}, {("BTC", False)})
        v = lent.vue(self.e, self.t(50, 100))
        self.assertTrue(all(not c["tient"] for c in v["comptes"]))
        self.assertTrue(-50 < {c["id"]: c["gain"] for c in v["comptes"]}["duo100"] < -40)
        json.dumps(self.e)

    def test_ancien_etat_et_regles_ajoutees(self):
        """Les deux premiers comptes gardent leur argent ; les nouveaux commencent à zéro."""
        q = 50 / 299
        self.e["lent"] = {"debut": 1, "jour": 400, "depart": {"BTC": 299, "ETH": 100}, "comptes": {k: {"nom": "x", "cash": 50.0, "q": {"BTC": q}, "ordres": 1, "frais": 0.1, "courbe": [[1, 100]]} for k in ("duo100", "record")}}
        monte, plat = jours([100 + i for i in range(200)]), jours([100.0] * 200)
        faits = lent.passer(self.e, self.t(299, 100), lambda k: monte if k == "BTC" else plat, self.now, .0009)
        self.assertEqual(faits, [("vote", "BTC", True)])
        self.assertEqual((self.e["lent"]["comptes"]["duo100"]["cash"], self.e["lent"]["comptes"]["duo100"]["q"]["BTC"]), (50.0, q))
        self.assertGreater({c["id"]: c["debut"] for c in lent.vue(self.e, self.t(299, 100))["comptes"]}["vote"], 1)

    def test_vote_par_tiers(self):
        """Un tiers de moins quand une moyenne sur trois dit de sortir : vente partielle, jamais plus de 100 % investi."""
        b = [100 + i for i in range(300)]
        lire = lambda n: (lambda k: jours((b + [355.0] * 40)[:300 + n], 400 + n) if k == "BTC" else jours([100.0] * (300 + n), 400 + n))
        vus = []
        for n in range(0, 40):
            lent.passer(self.e, self.t(355, 100), lire(n), self.now + n * J, .0009)
            c = self.e["lent"]["comptes"]["vote"]
            vus.append(round(c["w"].get("BTC", 0) * 6))
            self.assertLessEqual(sum(c["w"].values()), 1 + 1e-9)
            self.assertGreaterEqual(c["cash"], -1e-9)
        self.assertEqual(vus[0], 3)
        self.assertTrue(0 < vus[-1] < 3 and set(vus) <= {3, 2, 1})
        self.assertEqual(self.e["lent"]["comptes"]["vote"]["ordres"], 1 + sum(a != z for a, z in zip(vus, vus[1:])))

    def test_creux_achete_puis_revend(self):
        t = {f"{k}-EUR": {"bid": 99.9, "ask": 100} for k in lent.PETITES}
        haut = [100 + i for i in range(250)]
        baisse = jours(haut + [348, 347, 346])
        lent.passer(self.e, t, lambda k: baisse if k == "XRP" else jours(haut + [350, 351, 352]), self.now, .0009)
        c = self.e["lent"]["comptes"]["creux"]
        self.assertEqual(list(c["q"]), ["XRP"])
        self.assertAlmostEqual(c["cash"], 100 * 6 / 7)
        lent.passer(self.e, t, lambda k: jours(haut + ([348, 347, 346, 360] if k == "XRP" else [350, 351, 352, 353]), 401), self.now + J, .0009)
        self.assertEqual((c["q"], c["ordres"]), ({}, 2))

    def test_crypto_absente_ignoree(self):
        monte = jours([100 + i for i in range(200)])
        lent.passer(self.e, self.t(299, 299), lambda k: monte if k in lent.CRYPTOS else [], self.now, .0009)
        self.assertEqual(self.e["lent"]["comptes"]["creux"]["cash"], 100)
        self.assertEqual(len(lent.vue(self.e, self.t(299, 299))["comptes"]), 4)

    def test_jour_manquant_pas_de_decision(self):
        b = jours([100 + i for i in range(200)])
        del b[50]
        self.assertEqual(lent.passer(self.e, self.t(299, 100), lambda k: b, self.now, .0009), [])
        self.assertFalse(lent.vue(self.e, self.t(299, 100))["decide"])


if __name__ == "__main__":
    unittest.main()
