import json
import unittest

import controle
import garde
import memoire
import strategie as S
from test_robot import H, Base

PRIX = {"bid": 100.0, "ask": 100.1, "indice": 100.05}
D = {"prix": 100.0, "indicateurs": {"atr_pct": 1}}


def bougies(n=800, sans=()):
    return [[i * H, 100.0, 101.0, 99.0, 100.0, 5.0] for i in range(n) if i not in sans]


class TestControle(unittest.TestCase):
    def test_bonnes_donnees(self):
        self.assertEqual(controle.controler(bougies(), 799 * H, PRIX), [])

    def test_douteuses(self):
        fin = 799 * H
        self.assertIn("périmées", controle.controler(bougies(), 800 * H)[0])
        self.assertIn("48 dernières", controle.controler(bougies(sans=(790, 791, 792)), fin)[0])
        self.assertIn("30 jours", controle.controler(bougies(sans=range(300, 320)), fin)[0])
        b = bougies()
        b[-10][4] = 200.0
        self.assertIn("Pic", controle.controler(b, fin)[0])
        self.assertIn("éloigné", controle.controler(bougies(), fin, {"bid": 130, "ask": 131})[0])
        b = bougies()
        for x in b[-24:]:
            x[5] = 0.0
        self.assertIn("aucun échange", controle.controler(b, fin)[0])

    def test_vrai_krach_accepte(self):
        """Une chute qui reste basse est un vrai mouvement, pas une erreur."""
        b = bougies()
        for x in b[-10:]:
            x[1:5] = [60.0, 61.0, 59.0, 60.0]
        self.assertEqual(controle.controler(b, 799 * H, {"bid": 60, "ask": 60.1}), [])


class TestGarde(unittest.TestCase):
    def test_refus(self):
        self.assertIsNone(garde.refus(D, PRIX, True, 1000, 0))
        self.assertEqual(garde.refus(D, PRIX, True, 500_000, 0), "Prix trop vieux")
        self.assertIn("Écart", garde.refus(D, {**PRIX, "ask": 101.0}, False, 0))
        self.assertIn("indice", garde.refus(D, {**PRIX, "indice": None}, True, 0))
        self.assertIsNone(garde.refus(D, {**PRIX, "indice": None}, False, 0))
        self.assertIn("éloigné du signal", garde.refus({**D, "prix": 98.0}, PRIX, False, 0))

    def test_pause_apres_incident(self):
        e = {"actif": True, "raison": "", "position": None, "intention": None, "somme": 2, "incident": 10 * H}
        r = {"trades_jour": 3}
        self.assertIn("Pause", garde.interdits(e, r, [], 12 * H)[0])
        self.assertEqual(garde.interdits(e, r, [], 17 * H), [])


class TestMemoire(Base):
    def test_prix_douteux_aucun_achat(self):
        """Même un signal parfait est bloqué si des heures manquent."""
        self.allumer()
        b, fin = self.x.b["BTC-EUR"], self.x.now // H * H
        self.x.b["BTC-EUR"] = [z for z in b if not fin - 20 * H <= z[0] < fin - 10 * H]
        vrai = S.decider
        S.decider = lambda *a, **k: {"decision": "BUY", "score": 90, "strategie": "tendance", "pour": [], "contre": [], "blocages": [],
                                     "stop_rel": .02, "objectif_rel": .05, "cout_rel": .003, "indicateurs": {"atr_pct": 1}}
        try:
            self.r.analyser()
        finally:
            S.decider = vrai
        self.assertEqual(self.r.e["decisions"]["BTC-EUR"]["decision"], "BLOCKED")
        self.assertFalse([c for c in self.achats() if "BTC" in json.dumps(c)])
        self.assertTrue([m for m in self.r.e["memoire"] if m["p"] == "BTC-EUR" and "incomplets" in m["raisons"][0]])

    def test_protection_retiree_une_fois_puis_au_choix(self):
        """Demande du 27/12/2026 : plus d'attente d'une règle prouvée. La personne peut la remettre."""
        self.allumer()
        e = json.loads(json.dumps(self.r.e))
        e["reglages"]["preuve"] = True  # état d'avant
        del e["preuve_libre"]
        self.r = self.robot(e)
        self.r.lire_marche()
        self.assertFalse(self.r.e["reglages"]["preuve"])
        self.assertIn("reprennent", self.r.e["notif"]["liste"][-1]["titre"])
        self.assertEqual(self.r.e["reglages"]["perte_totale"], e["reglages"]["perte_totale"])  # les autres sécurités ne bougent pas
        n = len(self.r.e["notif"]["liste"])
        self.r.commander({"id": "p", "t": self.x.now, "type": "preuve", "actif": True})
        self.r = self.robot(self.r.e)
        self.r.lire_marche()
        self.assertEqual((self.r.e["reglages"]["preuve"], len(self.r.e["notif"]["liste"])), (True, n))  # remise par la personne : elle reste
        self.signal()
        self.assertEqual(self.achats(), [])
        self.assertIsNotNone(self.r.e["sim"]["position"])  # la simulation, elle, continue
        self.r.commander({"id": "p2", "t": self.x.now, "type": "preuve", "actif": False})
        self.x.now += 3 * H
        self.r.lire_prix()
        self.signal("ETH-EUR")
        self.assertEqual(len(self.achats()), 1)

    def test_retirer_la_protection_n_allume_pas_le_reel(self):
        e = json.loads(json.dumps(self.r.e))
        e["reglages"]["preuve"] = True
        del e["preuve_libre"]
        self.r = self.robot(e)
        self.r.lire_marche()
        self.signal()
        self.assertFalse(self.r.e["reel"]["actif"])
        self.assertEqual(self.achats(), [])
        self.assertFalse([n for n in self.r.e["notif"]["liste"] if "reprennent" in n["titre"]])

    def test_protection_ne_bloque_pas_la_vente(self):
        self.allumer()
        self.signal()
        self.r.commander({"id": "p", "t": self.x.now, "type": "preuve", "actif": True})
        self.r.commander({"id": "v", "t": self.x.now, "type": "reel_vendre"})
        self.tour()
        self.assertIsNone(self.r.e["reel"]["position"])

    def test_signal_garde_puis_suite(self):
        d = {"paire": "BTC-EUR", "bougie": self.x.now // H * H - 300 * H, "prix": 1.0, "stop_rel": .01, "objectif_rel": .02, "strategie": "tendance",
             "score": 80, "decision": "BUY", "blocages": [], "pour": ["a"], "contre": [], "indicateurs": {"rsi": 50.123456}}
        cfg = self.r.cfg()
        m = memoire.noter(self.r.e, d, cfg, .05)
        self.assertIsNone(memoire.noter(self.r.e, d, cfg, .05))  # jamais deux fois
        avant = json.dumps({k: v for k, v in m.items() if k != "suite"})
        f = S.analyser([z for z in self.x.b["BTC-EUR"] if z[0] < self.x.now - H])
        memoire.suivre(self.r.e, "BTC-EUR", f, cfg)
        self.assertEqual(len(m["suite"]), 3)
        self.assertEqual(avant, json.dumps({k: v for k, v in m.items() if k != "suite"}))
        self.assertEqual(memoire.resume(self.r.e)["gardes"][0], 1)
        self.assertEqual(m["v"], S.VERSION)

    def test_prix_prevu_et_obtenu(self):
        self.allumer()
        self.signal()
        p = self.r.e["reel"]["position"]
        self.assertTrue(p["prevu"] and p["version"] == S.VERSION)
        self.r.commander({"id": "v", "t": self.x.now, "type": "reel_vendre"})
        self.tour()
        self.assertEqual(len(self.r.e["reel"]["trades"][-1]["glisse"]), 2)

    def test_ecran_sans_ancienne_memoire(self):
        for k in ("memoire", "donnees"):
            self.r.e.pop(k, None)
        v = self.r.vue()
        self.assertEqual((v["memoire"], v["sim"]["garde"]["donnees"]), ([], [0, 0]))


if __name__ == "__main__":
    unittest.main()
