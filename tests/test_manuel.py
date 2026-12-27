import unittest

from test_robot import H, Base


class TestManuel(Base):
    def dire(self, i, **k):
        self.r.commander({"id": i, "t": self.x.now, **k})
        return self.r.e["commandes"][-1]

    def test_acheter_puis_vendre(self):
        r = self.dire("a", type="main_achat", paire="BTC-EUR", montant=100, stop=None, objectif=None)
        self.assertTrue(r["ok"], r)
        m = self.r.e["main"]
        self.assertAlmostEqual(m["cash"], 900, delta=1)
        self.assertFalse(self.dire("a", type="main_achat", paire="BTC-EUR", montant=100)["texte"].startswith("x"))
        self.assertEqual(len(m["pos"]), 1)  # même commande : un seul achat
        self.assertTrue(self.dire("v", type="main_vente", position="m1")["ok"])
        self.assertEqual(m["pos"], [])
        self.assertLess(m["trades"][-1]["pnl"], 0)  # aller-retour immédiat : on perd les frais
        self.assertGreater(m["trades"][-1]["pnl"], -2)
        self.assertFalse(self.dire("w", type="main_vente", position="m1")["ok"])
        self.assertEqual([c for c in self.x.recus if c[0] == "POST"], [])  # aucun ordre réel, jamais

    def test_refus(self):
        for i, k in enumerate((dict(montant=5000), dict(montant=-3), dict(montant=True), dict(montant="10"), dict(montant=50, stop=90), dict(montant=50, paire="XXX-EUR"))):
            self.assertFalse(self.dire(f"r{i}", type="main_achat", **{"paire": "BTC-EUR", **k})["ok"], k)
        self.assertEqual((self.r.e.get("main") or {"pos": []})["pos"], [])

    def test_stop_automatique_et_vue(self):
        self.dire("a", type="main_achat", paire="BTC-EUR", montant=200, stop=0.5, objectif=0.5)
        self.assertIsNone(self.r.vue()["main"]["trades"][:1] or None)
        for _ in range(12):
            self.x.now += H
            self.r.lire_prix()
            self.r.essai_main()
        v = self.r.vue()["main"]
        self.assertEqual((len(v["trades"]), v["pos"]), (1, []))
        self.assertIn(v["trades"][0]["motif"], ("Stop-loss", "Objectif atteint"))
        self.assertIn("Trader", self.r.e["notif"]["liste"][-1]["titre"])
        self.assertTrue(self.dire("n", type="main_neuf", montant=500)["ok"])
        self.assertEqual(self.r.vue()["main"]["valeur"], 500)


if __name__ == "__main__":
    unittest.main()
