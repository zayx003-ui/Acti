import json
import unittest

import labo_actif
import labo_lent as L
import poche
import robot
from test_robot import H, Base

J = L.JOUR


class TestPoche(Base):
    def dire(self, type_, **k):
        self.r.commander({"id": f"{type_}{self.x.now}{k}", "t": self.x.now, "type": type_, **k})
        return self.r.e["commandes"][-1]

    def on(self, mode="actif", genre="reel", montant=2):
        r = self.dire("mode_on", mode=mode, genre=genre, montant=montant)
        self.assertTrue(r["ok"], r)

    def creux(self, oui=True):
        """Force le signal du Mode actif, puis fait une heure de passage."""
        vrai, labo_actif.signal = labo_actif.signal, lambda *a: oui
        try:
            self.r.series = {}
            self.r.e["heure_faite"] = 0
            self.r.analyser()
        finally:
            labo_actif.signal = vrai

    def jours(self, monte):
        n = self.x.now // J
        return lambda k: [[(n - 200 + i) * J, *[100.0 + (i if monte else -i / 4)] * 4, 1.0] for i in range(200)]

    def lent(self, monte):
        self.r.poches.lent(self.jours(monte), self.r.prix, self.r.infos, self.r.now(), self.r.prix_t)

    def suivre(self, minutes=20):
        self.x.now += minutes * 60_000
        self.r.lire_prix()
        self.r._surveiller_poches()

    def p(self, k="actif.reel"):
        return self.r.e["poches"][k]

    def test_eteint_par_defaut(self):
        self.creux()
        self.lent(True)
        self.assertEqual((self.r.e["poches"], self.achats()), ({}, []))

    def test_premier_passage_demarre_seulement_la_simulation(self):
        self.r.passage()
        self.assertEqual(sorted(k for k, p in self.r.e["poches"].items() if p["actif"]), ["actif.sim", "lent.sim"])
        self.assertEqual(self.achats(), [])
        self.dire("mode_off", mode="actif", genre="sim", vendre=True)
        self.x.now += 60_000
        self.r.passage()
        self.assertFalse(self.p("actif.sim")["actif"])  # éteint par la personne : il le reste

    def test_actif_reel_achete_partout_et_protege(self):
        self.on()
        self.assertEqual(list(self.p()["cases"]), ["BTC-EUR", "ETH-EUR"])
        self.creux()
        self.assertEqual(sorted(c["symbol"] for c in self.achats()), ["BTC-EUR", "ETH-EUR"])
        for c in self.achats():
            x = c["order_configuration"]["limit"]
            self.assertLessEqual(float(x["base_size"]) * float(x["price"]), 1.0001)  # jamais plus que sa part
        actifs = [o for o in self.x.ordres.values() if o["type"] == "tpsl" and o["status"] == "new"]
        self.assertEqual(len(actifs), 2)
        self.assertTrue(all(c["position"]["protection"] for c in self.p()["cases"].values()))
        self.creux()  # même heure ou position ouverte : aucun achat de plus
        self.assertEqual(len(self.achats()), 2)

    def test_objectif_touche_puis_rachat(self):
        self.on()
        self.creux()
        c = self.p()["cases"]["BTC-EUR"]
        self.x.bouger("BTC-EUR", c["position"]["objectif"] * 1.001)
        self.suivre()
        self.assertIsNone(c["position"])
        self.assertEqual(c["trades"][-1]["motif"], "Objectif atteint")
        self.assertGreater(c["trades"][-1]["pnl"], 0)
        self.assertIsNotNone(self.p()["cases"]["ETH-EUR"]["position"])  # l'autre crypto n'est pas touchée
        self.x.force.clear()  # le prix revient près de la bougie
        self.x.now += H
        self.r.lire_prix()
        self.creux()
        self.assertIsNotNone(c["position"], self.r.e["journal"][:3])
        self.assertEqual(len(c["trades"]), 1)

    def test_perte_totale_vend_tout_et_s_arrete(self):
        self.on()
        self.creux()
        for c in self.p()["cases"].values():  # trades déjà perdus : la poche passe sous 75 %
            c["gagne"] = -0.3
        self.suivre()
        self.assertFalse(self.p()["actif"])
        self.r._surveiller_poches(ventes=True)
        self.assertFalse(self.r.poches.tient("actif", "reel"))
        self.assertIn("arrêté", self.r.e["notif"]["liste"][-3]["titre"] + self.r.e["notif"]["liste"][-1]["titre"] + self.r.e["notif"]["liste"][-2]["titre"])
        self.assertEqual([o for o in self.x.ordres.values() if o["status"] == "new"], [])

    def test_un_seul_programme_reel(self):
        self.allumer()
        self.on()
        self.assertFalse(self.r.e["reel"]["actif"])  # l'ancien bot réel s'éteint
        self.assertFalse(self.dire("reel_on")["ok"])
        self.assertFalse(self.dire("mode_on", mode="lent", genre="reel", montant=2)["ok"])
        self.assertTrue(self.dire("mode_on", mode="lent", genre="sim", montant=100)["ok"])
        self.assertTrue(self.dire("mode_off", mode="actif", genre="reel", vendre=True)["ok"])
        self.assertTrue(self.dire("mode_on", mode="lent", genre="reel", montant=2)["ok"])

    def test_refus(self):
        for m in (0.5, 5.01, 50, True, "2", None):
            self.assertFalse(self.dire("mode_on", mode="actif", genre="reel", montant=m)["ok"], m)
        self.assertFalse(self.dire("mode_on", mode="x", genre="reel", montant=2)["ok"])
        self.x.soldes["EUR"][0] = type(self.x.soldes["EUR"][0])("1")
        self.assertFalse(self.dire("mode_on", mode="actif", genre="reel", montant=2)["ok"])
        self.assertEqual(self.achats(), [])

    def test_ne_rallume_pas_en_effacant_une_position(self):
        self.on()
        self.creux()
        self.dire("mode_off", mode="actif", genre="reel", vendre=False)
        avant = json.dumps(self.p()["cases"]["BTC-EUR"]["position"])
        self.x.now += 60_000
        self.on()
        self.assertEqual(json.dumps(self.p()["cases"]["BTC-EUR"]["position"]), avant)

    def test_lent_reel_stop_seul_puis_sortie(self):
        self.on("lent")
        self.lent(True)
        cs = self.p("lent.reel")["cases"]
        self.assertTrue(all(c["position"]["protection"] for c in cs.values()))
        o = [o for o in self.x.ordres.values() if o["type"] == "tpsl"]
        self.assertTrue(all("take_profit" not in x and "stop_loss" in x for x in o))
        self.lent(False)  # déjà décidé aujourd'hui
        self.assertTrue(all(c["position"] for c in cs.values()))
        for _ in range(8):  # plus de 4 jours : le Mode lent garde sa position
            self.suivre(24 * 60 * 0 + 12 * 60)
        self.assertTrue(all(c["position"] for c in cs.values()))
        self.lent(False)
        self.assertTrue(all(c["position"] is None and c["trades"][-1]["motif"] == "La hausse est finie" for c in cs.values()))
        self.assertEqual([x for x in self.x.ordres.values() if x["status"] == "new"], [])

    def test_lent_stop_touche_attend_une_nouvelle_hausse(self):
        self.on("lent", "sim", 100)
        self.lent(True)
        c = self.p("lent.sim")["cases"]["BTC-EUR"]
        self.x.force["BTC-EUR"] = c["position"]["stop"] * .99
        self.suivre()
        self.assertEqual(c["trades"][-1]["motif"], "Stop-loss")
        for monte, attendu in ((True, False), (False, False), (True, True)):
            self.x.now += J
            self.r.lire_prix()
            self.lent(monte)
            self.assertEqual(bool(c["position"]), attendu, monte)

    def test_simulation_aucun_ordre_reel(self):
        self.on("actif", "sim", 100)
        self.on("lent", "sim", 100)
        self.creux()
        self.lent(True)
        self.assertTrue(self.r.poches.tient("actif", "sim") and self.r.poches.tient("lent", "sim"))
        self.assertEqual([c for c in self.x.recus if c[0] == "POST"], [])

    def test_urgence_et_vue(self):
        self.on()
        self.creux()
        json.loads(json.dumps(self.r.vue(), allow_nan=False))
        v = self.r.vue()["poches"]["liste"]["actif.reel"]
        self.assertEqual((len(v["pos"]), v["actif"]), (2, True))
        self.r.urgence()
        self.r._surveiller_poches()
        self.assertFalse(self.r.poches.tient("actif", "reel") or self.p()["actif"])

    def test_vendue_ailleurs_arrete_la_poche(self):
        self.on()
        self.creux()
        for o in self.x.ordres.values():
            if o["type"] == "tpsl":
                o["status"] = "cancelled"
        for k in ("BTC", "ETH"):
            self.x.soldes[k] = [type(self.x.soldes["EUR"][0])(0)] * 2
        self.suivre()
        self.assertFalse(self.p()["actif"])
        self.assertIn("en dehors", self.p()["raison"])

    def test_reponse_perdue_un_seul_achat(self):
        self.on()
        self.x.pannes.add("reponse_perdue")
        self.creux()
        self.suivre()
        self.assertEqual(len(self.achats()), 2)
        self.assertTrue(all(c["position"]["protection"] for c in self.p()["cases"].values()))

    def test_stop_refuse_on_revend(self):
        self.on()
        self.x.pannes.add("refus_stop")
        self.creux()
        self.assertFalse(self.r.poches.tient("actif", "reel"))

    def test_ancien_etat_accepte(self):
        e = json.loads(json.dumps(self.r.e))
        e.pop("poches")
        r = self.robot(e)
        r.lire_marche()
        self.assertEqual(r.vue()["poches"]["liste"], {})
        self.assertEqual(poche.MAX_REEL, 5)
        self.assertTrue(robot.PLAFOND >= poche.MAX_REEL)


if __name__ == "__main__":
    unittest.main()
