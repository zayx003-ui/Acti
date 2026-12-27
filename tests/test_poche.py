import json
import unittest
from decimal import Decimal as D

import poche
from compte import neuf
from test_robot import H, Base, ancien_achat


class TestPoche(Base):
    """Les modes sont retirés : rien ne s'achète, mais une position réelle restante est suivie jusqu'à la vente."""

    def setUp(self):
        super().setUp()
        self.x.soldes["EUR"][0] = D("10")

    def ancien(self, mode="actif", acheter=True, actif=True):
        """Refait l'état laissé par la version d'avant, avec de vrais ordres chez le faux Revolut X."""
        now, r = self.x.now, self.r
        for g in ("sim", "reel"):
            r.e["poches"][f"{mode}.{g}"] = {"actif": actif, "raison": "", "somme": 2.0, "cases": {p: {**neuf(1.0, now), "actif": actif} for p in ("BTC-EUR", "ETH-EUR")}}
        k = f"{mode}.reel"
        for p, c in zip(("BTC-EUR", "ETH-EUR"), r.poches.cases(k)) if acheter else ():
            ancien_achat(c, {"paire": p, "bougie": now // H * H - H, "stop_rel": .03, "objectif_rel": .025 if mode == "actif" else 1e18, "strategie": "actif", "score": 0, "pour": []}, r.prix, r.infos, now)
            self.assertTrue(c.e["position"]["protection"])
        e = json.loads(json.dumps(r.e))
        self.r = self.robot(e)
        self.r.lire_marche()
        return e

    def dire(self, type_, **k):
        self.r.commander({"id": f"{type_}{self.x.now}{k}", "t": self.x.now, "type": type_, **k})
        return self.r.e["commandes"][-1]

    def suivre(self, minutes=20):
        self.x.now += minutes * 60_000
        self.r.lire_prix()
        self.r._surveiller_poches()

    def cases(self, k="actif.reel"):
        return self.r.e["poches"][k]["cases"]

    def test_plus_de_bouton_pour_les_allumer(self):
        self.assertFalse(self.dire("mode_on", mode="actif", genre="reel", montant=2)["ok"])
        self.r.passage()
        self.assertEqual((self.r.e["poches"], self.achats()), ({}, []))

    def test_retrait_garde_la_position_reelle(self):
        self.ancien()
        self.assertEqual(list(self.r.e["poches"]), ["actif.reel"])  # l'argent inventé est effacé
        self.assertFalse(self.r.e["poches"]["actif.reel"]["actif"])
        self.assertIn("arrêté", self.r.e["notif"]["liste"][-1]["titre"])
        n = len(self.r.e["notif"]["liste"])
        self.assertEqual(len(self.robot(self.r.e).e["notif"]["liste"]), n)  # prévenu une seule fois
        self.assertEqual(len([o for o in self.x.ordres.values() if o["type"] == "tpsl" and o["status"] == "new"]), 2)  # stops toujours posés
        achats = len(self.achats())
        self.r.passage()
        self.assertEqual(len(self.achats()), achats)
        v = json.loads(json.dumps(self.r.vue(), allow_nan=False))["restes"]
        self.assertEqual(([x["paire"] for x in v], v[0]["protege"], v[0]["mode"]), (["BTC-EUR", "ETH-EUR"], True, "Mode actif"))
        self.assertFalse(self.dire("grille_on")["ok"])  # jamais deux programmes réels en même temps

    def test_stop_ou_objectif_termine(self):
        self.ancien()
        c = self.cases()["BTC-EUR"]
        self.x.bouger("BTC-EUR", c["position"]["objectif"] * 1.001)
        self.suivre()
        self.assertIsNone(c["position"])
        self.assertEqual(c["trades"][-1]["motif"], "Objectif atteint")
        self.assertEqual(self.r.poches.restes(), ["actif.reel"])  # l'Ether est encore là

    def test_bouton_vendre(self):
        for k, mode in (("reste_vendre", "lent"), ("reste_vendre", "actif")):
            self.r.e["poches"].clear()
            self.ancien(mode)
            self.assertTrue(self.dire(k)["ok"])
            self.r._surveiller_poches(ventes=True)
            self.assertEqual(self.r.poches.restes(), [], mode)
            self.assertEqual([o for o in self.x.ordres.values() if o["status"] == "new"], [])
            self.x.now += 60_000
            self.r.lire_prix()
        self.assertTrue(self.dire("grille_on")["ok"])

    def test_urgence(self):
        self.ancien()
        self.r.urgence()
        self.r._surveiller_poches()
        self.assertEqual(self.r.poches.restes(), [])

    def test_sans_cle_on_previent(self):
        self.ancien()
        r = self.robot(self.r.e, prive=False)
        r.lire_marche()
        r._surveiller_poches()
        self.assertIn("clé absente", r.probleme)

    def test_mode_eteint_sans_position(self):
        self.ancien(acheter=False, actif=False)
        self.assertEqual((self.r.poches.restes(), self.r.vue()["restes"]), ([], []))
        self.assertTrue(self.dire("grille_on")["ok"])

    def test_etat_sans_poches(self):
        e = json.loads(json.dumps(self.r.e))
        e.pop("poches")
        self.assertEqual(self.robot(e).vue()["restes"], [])
        self.assertEqual(set(poche.NOMS), {"actif", "lent"})


if __name__ == "__main__":
    unittest.main()
