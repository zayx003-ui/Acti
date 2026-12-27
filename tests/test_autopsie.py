import json
import unittest

import autopsie
from test_robot import H, Base


def bougies(prix, debut=0):
    return [[debut + i * H, p, p * 1.001, p * .999, p, 1.0] for i, p in enumerate(prix)]


def trade(entree=10, sortie=20, pnl=-1.0, prix=98.0):
    return {"paire": "BTC-EUR", "entree": entree * H, "sortie": sortie * H, "entree_prix": 100.0, "sortie_prix": prix, "pnl": pnl}


class TestAutopsie(unittest.TestCase):
    def test_verdicts(self):
        for fin, attendu in ((90.0, "utile"), (103.0, "tot"), (98.1, "neutre")):
            t = trade()
            b = {"BTC-EUR": bougies([100.0] * 15 + [102.0] * 5 + [98.0] * 5 + [fin] * 40)}
            self.assertEqual(autopsie.suivre([t], b, 44 * H), 0)  # moins de 24 h : on attend
            self.assertEqual(autopsie.suivre([t], b, 46 * H), 1)
            self.assertEqual(autopsie.verdict(t), attendu)
            self.assertAlmostEqual(t["apres"]["sommet"], 2.1, 1)
            garde = json.dumps(t)
            self.assertEqual(autopsie.suivre([t], {"BTC-EUR": bougies([1.0] * 65)}, 99 * H), 0)  # jamais réécrit
            self.assertEqual(json.dumps(t), garde)

    def test_donnees_incompletes(self):
        t = trade()
        self.assertEqual(autopsie.suivre([t], {}, 99 * H), 0)
        self.assertEqual(autopsie.suivre([t], {"BTC-EUR": bougies([100.0] * 60, 18 * H)}, 99 * H), 0)  # le début du trade manque
        self.assertEqual(autopsie.suivre([trade(prix=None)], {"BTC-EUR": bougies([100.0] * 60)}, 99 * H), 0)
        self.assertEqual(autopsie.resume([t]), {"n": 0, "utile": 0, "tot": 0, "neutre": 0, "h24": None})

    def test_gain_jamais_compte_comme_perte(self):
        t = trade(pnl=1.0, prix=104.0)
        autopsie.suivre([t], {"BTC-EUR": bougies([100.0] * 60)}, 99 * H)
        self.assertIsNone(autopsie.verdict(t))


class TestDansLeRobot(Base):
    def test_apres_une_vente(self):
        self.signal()
        self.r.commander({"id": "v", "t": self.x.now, "type": "sim_vendre"})
        self.tour()
        t = self.r.e["sim"]["trades"][-1]
        self.x.now += 27 * H
        self.r.lire_prix()
        self.r.analyser()
        self.assertIn("h24", t["apres"])
        json.dumps(self.r.vue(), allow_nan=False)


if __name__ == "__main__":
    unittest.main()
