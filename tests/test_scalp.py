"""Le scalping contre un faux Revolut X. Le plus important : rien n'est jamais acheté sans un appui, et la grille n'est jamais touchée."""
import json
import random
import unittest
from decimal import Decimal as D

import scalp
from revolutx import ErreurAPI
from test_direct import Direct
from test_robot import H, marche

Q = 15 * 60_000


def bougies(prix, now, pas=Q):
    """Une bougie par prix de clôture, la dernière finie juste avant `now`."""
    fin, n = now // pas * pas, len(prix)
    return [[fin - (n - i) * pas, prix[i - 1] if i else p, max(p, prix[i - 1] if i else p) * 1.0005, min(p, prix[i - 1] if i else p) * .9995, p, 1.0] for i, p in enumerate(prix)]


class Scalping(Direct):
    def setUp(self):
        super().setUp()
        self.x.b["SOL-EUR"] = marche(3100, 3, 60.)
        self.x.force["SOL-EUR"] = 60.0
        self.x.soldes["EUR"][0] = D("20")
        self.r.lire_marche()
        self.monte()
        lire = self.r.client.bougies
        self.r.client.bougies = lambda k, a, z, m=60: self.sol() if k == "SOL-EUR" and m < 60 else lire(k, a, z, m)

    def monte(self):
        self.prix = lambda: [50 + i * .1 for i in range(100)]

    def baisse(self):
        self.prix = lambda: [70 - i * .1 for i in range(100)]

    def sol(self):
        return bougies(self.prix(), self.x.now)

    def acheter(self, **k):
        return self.dire("scalp_buy", **{"k": "SOL", "m": 15, "somme": 5, "vu": 60.0, **k})

    def pas(self, minutes=30):
        self.x.now += minutes * 60_000
        self.r.probleme = ""
        self.r.lire_prix()
        self.r.faire_scalp()

    @property
    def p(self):
        return self.r.scalp.e["position"]

    def stops(self):
        return [o for o in self.actifs() if o["type"] == "tpsl"]

    def test_grand_widget(self):
        self.monte()
        self.acheter()
        g = self.r.grand_widget(self.x.now - 3_600_000)
        self.assertEqual((g["pos"]["k"], g["pos"]["n"], g["ordres"][0][1:4], g["ordres"][0][6]), ("SOL", "Solana", ["SOL", "Solana", "achat"], "s"))
        self.assertAlmostEqual(g["pos"]["paye"], self.p["paye"], 4)
        self.pas(5)
        self.dire("scalp_sell")
        self.pas(5)
        g = self.r.grand_widget(self.x.now - 3_600_000)
        self.assertIsNone(g["pos"])
        self.assertEqual((g["sc"][1], [o[3] for o in g["ordres"][:2]], g["ordres"][0][5] == round(self.r.scalp.e["trades"][-1]["pnl"], 4)), (1, ["vente", "achat"], True))
        json.dumps(g)

    # --- SuperTrend
    def test_sens_et_changement(self):
        for prix, sens in (([50 + i * .1 for i in range(100)], 1), ([70 - i * .1 for i in range(100)], -1)):
            lu = scalp.lire(bougies(prix, self.x.now), 15, self.x.now)
            self.assertEqual(lu["sens"], sens)
            self.assertGreater(sens * (prix[-1] - lu["ligne"]), 0)
        v = [70 - i * .1 for i in range(80)] + [62 + i * .4 for i in range(12)]
        lu = scalp.lire(bougies(v, self.x.now), 15, self.x.now)
        self.assertEqual(lu["sens"], 1)
        self.assertLess(self.x.now - lu["depuis"], 13 * Q)

    def test_ne_lit_pas_l_avenir(self):
        g, p = random.Random(5), [100.0]
        for _ in range(500):
            p.append(p[-1] * (1 + g.gauss(0, .004)))
        b = bougies(p, self.x.now)
        tout = scalp.supertrend(b)
        self.assertGreater(sum(bool(a and z) and a[0] != z[0] for a, z in zip(tout, tout[1:])), 5)
        for n in (60, 200, 333):
            self.assertEqual(scalp.supertrend(b[:n]), tout[:n])

    def test_bougies_vieilles_ou_trop_courtes(self):
        b = bougies([50 + i * .1 for i in range(100)], self.x.now)
        self.assertIsNone(scalp.lire(b[:50], 15, self.x.now))
        self.assertIsNone(scalp.lire(b, 15, self.x.now + 6 * Q))

    # --- jamais sans appui
    def test_rien_n_est_achete_sans_appui(self):
        for _ in range(6):
            self.x.now += H
            self.r.passage()
        self.assertEqual(self.achats(), [])

    def test_achat_puis_stop_sur_la_ligne(self):
        c = self.acheter()
        self.assertTrue(c["ok"], c)
        self.assertEqual(len(self.achats()), 1)
        self.assertLessEqual(self.p["paye"], 5.0)
        self.assertGreater(self.p["paye"], 4.9)
        ligne = scalp.lire(self.sol(), 15, self.x.now)["ligne"]
        self.assertEqual(len(self.stops()), 1)
        self.assertAlmostEqual(float(self.stops()[0]["stop_loss"]["trigger_price"]), ligne, delta=.011)
        v = json.loads(json.dumps(self.r.vue(), allow_nan=False))["scalp"]
        self.assertEqual((v["pos"]["k"], v["pos"]["protege"], v["pos"]["vente"]), ("SOL", True, False))

    def test_le_meme_appui_n_achete_qu_une_fois(self):
        x = {"id": "un", "t": self.x.now, "type": "scalp_buy", "k": "SOL", "m": 15, "somme": 5, "vu": 60.0}
        self.r.commander(x)
        self.r.commander(x)
        self.assertEqual(len(self.achats()), 1)
        self.assertIn("déjà", self.acheter()["texte"])
        self.assertEqual(len(self.achats()), 1)

    def test_refus(self):
        self.baisse()
        self.assertIn("SELL", self.acheter()["texte"])
        self.monte()
        for k, mot in (({"k": "BTC"}, "grille"), ({"k": "PEPE"}, "inconnue"), ({"m": 1}, "inconnue"), ({"m": True}, "inconnue"), ({"somme": .5}, "entre"), ({"somme": 51}, "entre"), ({"somme": "5"}, "entre"),
                       ({"somme": True}, "entre"), ({"somme": 30}, "Pas possible"), ({"vu": 58.0}, "monté")):
            r = self.acheter(**k)
            self.assertFalse(r["ok"], k)
            self.assertIn(mot, r["texte"])
        self.r.commander({"id": "vieux", "t": self.x.now - 6 * 60_000, "type": "scalp_buy", "k": "SOL", "m": 15, "somme": 5, "vu": 60.0})
        self.assertIn("Trop tard", self.r.e["commandes"][-1]["texte"])
        self.x.ecart = 1.02
        self.assertIn("marché mondial", self.acheter()["texte"])
        self.assertEqual(self.achats(), [])
        self.assertIsNone(self.r.scalp.occupe())

    # --- la sortie
    def test_stop_touche(self):
        self.acheter()
        self.x.bouger("SOL-EUR", self.p["stop"] * .999)
        self.baisse()
        self.pas()
        self.assertIsNone(self.p)
        t = self.r.scalp.e["trades"][-1]
        self.assertEqual(t["motif"], "Stop-loss")
        self.assertLess(t["pnl"], 0)
        self.assertGreater(t["pnl"], -.4)
        self.assertNotIn("Tu en es", self.r.e["notif"]["liste"][-1]["texte"])

    def test_passe_en_sell(self):
        self.acheter()
        self.baisse()
        self.pas()
        self.assertIsNone(self.p)
        self.assertEqual(self.r.scalp.e["trades"][-1]["motif"], "SuperTrend est passé en SELL")
        self.assertEqual(self.stops(), [])

    def test_vendu_par_la_personne(self):
        self.assertFalse(self.dire("scalp_sell")["ok"])
        self.acheter()
        self.x.force["SOL-EUR"] = 63.0
        self.assertTrue(self.dire("scalp_sell")["ok"])
        self.pas(1)
        self.assertIsNone(self.p)
        self.assertGreater(self.r.scalp.e["gagne"], .2)
        self.assertEqual(float(self.x.soldes["SOL"][1]), 0)

    def test_le_stop_monte_jamais_l_inverse(self):
        self.acheter()
        avant = self.p["stop"]
        self.x.bouger("SOL-EUR", 63.0)
        self.prix = lambda: [53 + i * .1 for i in range(100)]
        self.pas()
        self.assertGreater(self.p["stop"], avant * 1.03)
        self.assertEqual(len(self.stops()), 1)
        haut = self.p["stop"]
        self.prix = lambda: [52 + i * .1 for i in range(100)]
        self.pas()
        self.assertEqual(self.p["stop"], haut)

    def test_bougies_en_panne_le_stop_reste(self):
        self.acheter()
        self.r.client.bougies = lambda *a: (_ for _ in ()).throw(ErreurAPI("panne"))
        self.pas()
        self.assertTrue(self.p["protection"])
        self.assertEqual(len(self.stops()), 1)

    def test_stop_impossible_on_revend(self):
        self.x.pannes.add("refus_stop")
        r = self.acheter()
        self.assertFalse(r["ok"])
        self.assertIn("revendu", r["texte"])
        self.assertIsNone(self.p)
        self.assertLess(float(self.x.soldes["SOL"][0]), .001)

    def test_reponse_perdue_puis_retrouvee(self):
        self.x.pannes |= {"reponse_perdue", "historique"}
        self.assertFalse(self.acheter()["ok"])
        self.assertEqual(self.r.scalp.occupe(), "SOL")
        self.x.pannes.clear()
        self.pas(2)
        self.assertEqual(len(self.stops()), 1)
        self.assertEqual(len(self.achats()), 1)
        self.assertAlmostEqual(self.p["paye"], 5, delta=.1)

    def test_sauvegarde_impossible_aucun_ordre(self):
        self.r.scalp.enregistrer = lambda: (_ for _ in ()).throw(OSError())
        self.assertFalse(self.acheter()["ok"])
        self.assertEqual((self.achats(), self.r.scalp.occupe()), ([], None))

    # --- la grille à côté
    def test_l_argent_de_la_grille_est_reserve(self):
        self.x.soldes["EUR"][0] = D("7")
        self.n = {"BTC": 0, "ETH": 0}
        self.dire("grille_on")
        self.tour()
        self.assertAlmostEqual(scalp.reserve(self.g), 5, delta=.01)  # elle attend : ses 5 € restent à elle
        self.assertIn("Pas possible", self.acheter(somme=3)["texte"])
        self.assertTrue(self.acheter(somme=1.5)["ok"])

    def test_les_deux_ensemble(self):
        self.x.soldes["EUR"][0] = D("20")
        self.allumer()
        self.tour()
        g = self.g.valeur()
        ordres = {o["id"] for o in self.actifs()}
        self.assertTrue(self.acheter()["ok"])
        self.assertTrue(ordres <= {o["id"] for o in self.actifs()})
        self.tour()
        self.assertAlmostEqual(self.g.valeur(), g, delta=.05)
        self.assertEqual(self.r.probleme, "")
        self.r.urgence()
        self.tour()
        self.pas(1)
        self.assertEqual((self.p, self.g.occupee(), self.actifs()), (None, [], []))

    def test_crypto_scalpee_refusee_dans_la_grille(self):
        self.assertNotIn("BTC", self.r.scalpables())
        self.assertIn("SOL", self.r.scalpables())
        self.r.scalp.e["position"] = {"paire": "BTC-EUR"}
        self.assertFalse(self.dire("grille_on")["ok"])
        self.assertFalse(self.dire("regler", reglages={"grille": ["BTC", "ADA"]})["ok"])


for nom in [n for n in dir(Direct) if n.startswith("test_")]:  # les tests de la grille tournent déjà dans test_direct
    setattr(Scalping, nom, None)
del Direct


if __name__ == "__main__":
    unittest.main()
