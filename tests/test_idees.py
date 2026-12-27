import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import labo_idees as I


def marche(c, pas, n=1500, debut=0):
    r, x, b, d = random.Random(c + pas), 100.0, [], {"1d": I.JOUR, "4h": 4 * I.HEURE}[pas]
    for i in range(debut, n):
        o, x = x, x * (1 + r.gauss(.0004, .02))
        b.append([i * d, o, max(o, x) * 1.005, min(o, x) * .995, x])
    return b


class TestIdees(unittest.TestCase):
    def test_aucune_regle_ne_voit_le_futur(self):
        for _, nom, cryptos, pas, regle, _ in I.IDEES:
            m = {c: marche(c, pas) for c in cryptos}
            t, d = I.aligner(m, m["BTC"][1][0])
            a = I.poids(regle, t, d)
            faux = {c: b[:900] + [[x[0], 1.0, 1.0, 1.0, 1.0] for x in b[900:]] for c, b in d.items()}
            b = I.poids(regle, t, faux)
            for c in d:
                self.assertEqual(a[c][:900], b[c][:900], nom)
            self.assertTrue(any(any(w) for w in a.values()), nom)
            self.assertLessEqual(max(sum(a[c][i] for c in d) for i in range(len(t))), 1 + 1e-9, nom)  # jamais plus que 100 % : pas de levier

    def test_crypto_pas_nee_ou_retiree(self):
        m = {"BTC": marche("BTC", "1d"), "EOS": marche("EOS", "1d", 900, 300)}
        t, d = I.aligner(m, I.JOUR)
        self.assertEqual((d["EOS"][0], d["EOS"][950]), (None, None))
        for regle in ("moyenne100", "rotation", "creux", "vote", "hebdo"):
            p = I.poids(regle, t, d)["EOS"]
            self.assertFalse(any(p[:300]) or any(p[900:]), regle)
        g = I.garder(d)
        self.assertEqual((g["BTC"][0], g["BTC"][500]), (1.0, .5))

    def test_cout_compte_une_fois_par_ordre(self):
        t, d = I.aligner({"BTC": [[i * I.JOUR, 1, 1, 1, 1.0] for i in range(10)]}, I.JOUR)
        r, n = I.jouer({"BTC": [0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 0]}, I.rendements(d), 0, 9)
        self.assertEqual(n, 2)
        self.assertAlmostEqual(sum(r), -2 * I.COUTS["BTC"])

    def test_jours_de_la_semaine(self):
        lundi_5_janvier_1970 = 4 * I.JOUR
        self.assertFalse(I.lundi(lundi_5_janvier_1970))
        self.assertTrue(I.lundi(3 * I.JOUR))  # bougie du dimanche 4 janvier, finie le lundi à 0 h

    def test_complet(self):
        m = {(c, p): marche(c, p, 2200 if p == "4h" else 900) for c in I.HUIT for p in ("1d", "4h")}
        a, b = I.etudier(m, 5), I.etudier(m, 5)
        self.assertEqual(a, b)
        self.assertEqual(len(a["lignes"]), len(I.IDEES))
        self.assertEqual(len(a["solide"]), len(I.DUREES))


if __name__ == "__main__":
    unittest.main()
