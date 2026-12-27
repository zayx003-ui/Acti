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
        self.assertEqual({(k, d) for _, k, d in faits}, {("BTC", True)})
        self.assertEqual(lent.passer(self.e, self.t(299, 100), lire, self.now + 1800_000, .0009), [])  # une décision par jour
        v = lent.vue(self.e, self.t(299, 100))
        self.assertTrue(all(-.2 < c["gain"] < 0 for c in v["comptes"]))  # moitié investie, on a payé l'écart et les frais
        self.now += J
        chute = jours([100 + i for i in range(200)] + [50.0], 401)
        plat2 = jours([100.0] * 201, 401)
        faits = lent.passer(self.e, self.t(50, 100), lambda k: chute if k == "BTC" else plat2, self.now, .0009)
        self.assertEqual({(k, d) for _, k, d in faits}, {("BTC", False)})
        v = lent.vue(self.e, self.t(50, 100))
        self.assertTrue(all(not c["tient"] and -50 < c["gain"] < -40 for c in v["comptes"]))
        json.dumps(self.e)

    def test_jour_manquant_pas_de_decision(self):
        b = jours([100 + i for i in range(200)])
        del b[50]
        self.assertEqual(lent.passer(self.e, self.t(299, 100), lambda k: b, self.now, .0009), [])
        self.assertFalse(lent.vue(self.e, self.t(299, 100))["decide"])


if __name__ == "__main__":
    unittest.main()
