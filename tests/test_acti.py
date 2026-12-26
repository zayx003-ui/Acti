"""python -m unittest discover tests   (aucune connexion nécessaire)

Les bougies ci-dessous sont fabriquées : elles servent UNIQUEMENT à vérifier le code.
"""
import math
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest as B
import strategie as S
from moteur import Moteur
from revolutx import ErreurAPI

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


class FauxClient:
    """Rejoue des bougies comme si c'était Revolut X, avec pannes à la demande."""
    def __init__(self, donnees):
        self.d, self.now, self.panne, self.force, self.fond = donnees, 0, False, {}, 1e9

    def _verif(self):
        if self.panne:
            raise ErreurAPI("panne simulée")

    def paires(self):
        self._verif()
        return {p: {"pas": "0.00001", "min": 0.00001, "min_devise": 1} for p in self.d}

    def _px(self, p):
        if p in self.force:
            return self.force[p]
        i = (self.now - self.d[p][0][0]) // H
        x = self.d[p][int(i)]
        return x[1] + (x[4] - x[1]) * (self.now % H) / H

    def prix(self, s):
        self._verif()
        return self.now, {p: {"bid": self._px(p) * .9998, "ask": self._px(p) * 1.0002, "var24": 0, "vol24": 1} for p in s}

    def carnet(self, p, niveaux=50):
        self._verif()
        x = self._px(p)
        return [(x * .9998, self.fond)], [(x * 1.0002, self.fond)]

    def bougies(self, p, a, z, minutes=60):
        self._verif()
        if minutes == 60:
            return [list(x) for x in self.d[p] if a <= x[0] and x[0] + H <= z]
        s, t, ici = [], a, self.now
        while t + minutes * 60000 <= z:
            self.now = t
            v = self._px(p)
            s.append([t, v, v, v, v, 1])
            t += minutes * 60000
        self.now = ici
        return s


def bot(n=3000, i=2900, fichier=None, donnees=None):
    c = FauxClient(donnees or {"BTC-EUR": marche(n), "ETH-EUR": marche(n, 2)})
    c.now = T0 + i * H + 60_000
    m = Moteur(c, fichier or ":memory:", horloge=lambda: c.now)
    m.preparer()
    return m, c


ACHAT = {"strategie": "tendance", "score": 80, "stop_rel": .02, "cout_rel": .0028, "pour": [], "contre": []}


def acheter(m, p="BTC-EUR"):
    return m.acheter(p, {**ACHAT, "prix": m.prix[p]["bid"], "indicateurs": {"atr_pct": 1}})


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


class Direct(unittest.TestCase):
    def test_achat_puis_stop(self):
        m, c = bot()
        self.assertIsNone(acheter(m))
        p = m.compte["position"]
        self.assertIsNotNone(acheter(m, "ETH-EUR"))  # une seule position
        c.force["BTC-EUR"] = p["stop"] * .999
        c.now += 5000
        m.battement()
        self.assertIsNone(m.compte["position"])
        t = m.trades()[0]
        self.assertEqual(t["motif"], "Stop-loss")
        self.assertAlmostEqual(m.valeur(), 1000 + t["pnl"], places=8)
        self.assertTrue(-6 < t["pnl"] < -4, t["pnl"])  # risque prévu : 5

    def test_objectif(self):
        m, c = bot()
        acheter(m)
        c.force["BTC-EUR"] = m.compte["position"]["objectif"] * 1.001
        c.now += 5000
        m.battement()
        self.assertTrue(9 < m.trades()[0]["pnl"] < 11.5)  # gain net visé : 2 x 5

    def test_coupure_reseau_garde_le_stop(self):
        m, c = bot()
        acheter(m)
        c.panne = True
        with self.assertRaises(ErreurAPI):
            m.battement()
        self.assertIsNotNone(m.compte["position"])
        c.panne = False
        m.compte["position"]["stop"] = m.prix["BTC-EUR"]["bid"] * 2  # touché pendant la coupure
        c.now += 600_000
        m.battement()
        self.assertEqual(m.trades()[0]["motif"], "Stop-loss pendant la coupure")

    def test_redemarrage(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.db")
            m, c = bot(fichier=f)
            acheter(m)
            p = m.compte["position"]["id"]
            m.db.close()
            m2 = Moteur(c, f, horloge=lambda: c.now)
            self.assertEqual(m2.compte["position"]["id"], p)
            m2.preparer()
            m2.db.close()

    def test_urgence_meme_en_panne(self):
        m, c = bot()
        acheter(m)
        c.panne = True
        m.urgence()
        self.assertEqual(m.compte["mode"], "urgence")
        c.panne = False
        c.now += 5000
        m.battement()
        self.assertIsNone(m.compte["position"])
        self.assertIsNotNone(acheter(m))
        m.reprendre()
        self.assertEqual(m.compte["mode"], "actif")

    def test_pause_surveille_encore(self):
        m, c = bot()
        acheter(m)
        m.pause()
        c.force["BTC-EUR"] = m.compte["position"]["stop"] * .99
        c.now += 5000
        m.battement()
        self.assertIsNone(m.compte["position"])

    def test_double_vente(self):
        m, c = bot()
        acheter(m)
        m.vendre("a")
        m.vendre("b")
        self.assertEqual(len(m.trades()), 1)

    def test_carnet_trop_mince(self):
        m, c = bot()
        c.fond = .0001
        self.assertIn("vendeurs", acheter(m))

    def test_drawdown_met_en_pause(self):
        m, c = bot()
        m.compte["cash"] = 940
        c.now += 5000
        m.battement()
        self.assertEqual(m.compte["mode"], "pause")
        m.reprendre()
        m.battement()
        self.assertEqual(m.compte["mode"], "actif")

    def test_donnees_perimees(self):
        m, c = bot()
        vieux = c.now
        c.prix = lambda s: (vieux, {})
        c.now += 120_000
        with self.assertRaises(ErreurAPI):
            m.battement()

    def test_reglages_bornes(self):
        m, _ = bot()
        for x in ({"risque_trade": 50}, {"inconnu": 1}, {"frais": "nan"}, {"frais": None}):
            with self.assertRaises(ValueError):
                m.regler(x)
        self.assertEqual(m.cfg, S.DEFAUT)

    def test_direct_egal_backtest(self):
        """Le bot en direct prend les mêmes décisions que le backtest."""
        b = marche(3000, 5)
        m, c = bot(i=1700, donnees={"BTC-EUR": b})
        while c.now < T0 + 2900 * H:
            c.now += 300_000
            m.battement()
            m.analyse_horaire()
            if m.compte["mode"] != "actif":
                break
        fin = c.now
        ref = B.simuler({"BTC-EUR": b}, S.DEFAUT, debut=T0 + 1700 * H, fin=fin)["trades"]
        direct = {t["entree"] // H for t in m.trades()}
        self.assertGreater(len(direct), 5)
        commun = direct & {t["entree"] // H for t in ref}
        self.assertGreaterEqual(len(commun) / len(direct), .6)


if __name__ == "__main__":
    unittest.main()
