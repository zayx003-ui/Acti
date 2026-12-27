import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import labo_grille as G


def plate(prix):
    return [prix] * 4


def marche(graine, jours=620):
    r, x, b = random.Random(graine), 100.0, []
    for i in range(jours * 24):
        o, x = x, x * (1 + .0008 * math.sin(i / 900) + r.gauss(.00003, .006))
        b.append([i * G.HEURE, o, max(o, x) * (1 + r.random() * .002), min(o, x) * (1 - r.random() * .002), x])
    return b


class TestGrille(unittest.TestCase):
    def neuve(self, zone=.10, pas=.02, bas="garde", prix=100.0):
        g = G.Grille(zone, pas, bas, .0005)
        g.ouvrir(prix)
        return g

    def test_depart(self):
        g = self.neuve()
        self.assertEqual((len(g.plein), sum(map(bool, g.plein))), (10, 5))
        self.assertAlmostEqual(g.cash, .5)
        self.assertTrue(.998 < g.valeur(100) < 1)  # on a payé les frais et l'écart sur la moitié

    def test_aller_retour_gagne_un_etage(self):
        """Le prix descend d'un étage puis remonte : une vente de plus, un étage de gain sur une mise."""
        g = self.neuve()
        avant = g.valeur(100)
        bas = g.niv[4]
        g.bougie(100, 100, bas * .999, bas * .999)
        self.assertEqual(sum(map(bool, g.plein)), 6)
        g.bougie(bas * .999, 100.1, bas * .999, 100)
        self.assertEqual(sum(map(bool, g.plein)), 5)
        self.assertAlmostEqual(g.valeur(100) - avant, .1 * .02, 6)

    def test_juste_toucher_ne_suffit_pas(self):
        g = self.neuve()
        g.bougie(100, 100, g.niv[4], 100)
        self.assertEqual(sum(map(bool, g.plein)), 5)

    def test_une_action_par_heure_et_par_etage(self):
        g = self.neuve()
        g.bougie(100, 101, g.niv[4] * .99, 100)  # descend sous l'étage et revient dans la même heure
        self.assertEqual(sum(map(bool, g.plein)), 6)

    def test_chute_garde_ou_vend(self):
        for bas in ("garde", "stop"):
            g = self.neuve(bas=bas)
            for p in range(99, 49, -1):
                g.bougie(p + 1, p + 1, p, p)
            v = g.valeur(50)
            self.assertLess(v, .8, bas)
            self.assertGreater(v, .3, bas)
            if bas == "garde":
                self.assertTrue(all(g.plein))
                self.assertAlmostEqual(g.cash, 0)
                self.assertAlmostEqual(v, g.q * 50)

    def test_sortie_par_le_haut(self):
        g = self.neuve()
        for p in range(101, 116):
            g.bougie(p - 1, p, p - 1, p)
        self.assertGreater(g.valeur(115), 1.02)
        self.assertLess(g.valeur(115), 1.10)  # moins que garder : c'est le prix de la grille
        self.assertGreater(g.niv[-1], 115)  # une nouvelle grille est repartie

    def test_argent_jamais_cree(self):
        """Valeur recalculée à part, ordre par ordre ; ni dette, ni quantité négative."""
        for graine in range(3):
            for bas in G.BAS:
                g = self.neuve(.20, .01, bas)
                for _, o, h, l, c in marche(graine, 120):
                    g.bougie(o, h, l, c)
                    self.assertGreaterEqual(g.cash, -1e-9)
                    self.assertAlmostEqual(g.q, sum(g.plein), 9)
                    self.assertTrue(all(x >= 0 for x in g.plein))

    def test_eteinte_ne_bouge_plus(self):
        g = self.neuve()
        g.fermer(100)
        v = g.valeur(100)
        self.assertGreater(v, .996)
        g.bougie(100, 200, 10, 50)
        self.assertEqual(g.valeur(50), v)

    def test_vote_connu_la_veille_seulement(self):
        b = marche("BTC")
        v = G.votes(G.journees(b))
        court = marche("BTC")[:400 * 24]
        self.assertEqual({j: n for j, n in v.items() if j < 400}, G.votes(G.journees(court)))
        a, _, _ = G.rejouer(b, v, .2, .02, "garde", "hausse", .0005, 220)
        # changer le vote d'un jour ne change rien ce jour-là, seulement à partir du lendemain
        w = {**v, 300: 0 if v[300] >= 2 else 3}
        z, _, _ = G.rejouer(b, w, .2, .02, "garde", "hausse", .0005, 220)
        self.assertEqual([a[j] for j in range(220, 301)], [z[j] for j in range(220, 301)])
        self.assertNotEqual(a[301], z[301])

    def test_complet(self):
        m = {c: marche(c, 900) for c in ("BTC", "ETH", "XRP")}
        zones, pas, G.ZONES, G.PAS = G.ZONES, G.PAS, (.2,), (.02, .04)
        try:
            r = G.etudier(m)
        finally:
            G.ZONES, G.PAS = zones, pas
        self.assertEqual([l["id"] for l in r["lignes"]], list(G.FILTRES))
        self.assertEqual(r["essais"], 12)
        self.assertEqual([x["c"] for x in r["ailleurs"]], ["XRP"])
        self.assertEqual(r["lignes"][0]["mini"], 2.0 if r["lignes"][0]["pas"] == 4 else 4.0)


if __name__ == "__main__":
    unittest.main()
