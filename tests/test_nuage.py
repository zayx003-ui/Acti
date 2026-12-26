import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuage
from cryptography.exceptions import InvalidTag
from moteur import Moteur
from test_acti import H, T0, FauxClient, marche

MDP = "phrase de test seulement"


class Nuage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.etat, self.site = d / "e" / "acti.enc", d / "site"
        self.c = FauxClient({"BTC-EUR": marche(3000), "ETH-EUR": marche(3000, 2)})
        self.c.now = T0 + 2900 * H + 180_000
        self.vrai = nuage.Moteur
        nuage.Moteur = lambda client, base: Moteur(client, base, horloge=lambda: self.c.now)

    def tearDown(self):
        nuage.Moteur = self.vrai
        self.tmp.cleanup()

    def aller(self, action="passage", mdp=MDP):
        return nuage.principal(self.etat, self.site, action, self.c, mdp, lambda s: None)

    def lu(self):
        import base64
        j = json.loads((self.site / "donnees.json").read_text())
        return json.loads(nuage.dechiffrer(base64.b64decode(j["d"]), MDP))

    def test_cycle(self):
        self.assertTrue(self.aller())
        s = self.lu()
        self.assertEqual(s["capital"], 1000)
        self.assertEqual((s["etape"], s["erreur"]), ("", ""))
        self.assertEqual(s["test"]["etat"], "fini", s["test"])
        self.assertTrue(all(x["d"] for x in s["marche"]))
        brut = self.etat.read_bytes() + (self.site / "donnees.json").read_bytes()
        self.assertNotIn(b"BTC", brut)
        self.assertNotIn(MDP.encode(), brut)
        self.c.now += 900_000
        self.aller("pause")
        self.assertEqual(self.lu()["mode"], "pause")
        self.aller()
        self.assertEqual(self.lu()["mode"], "pause")  # l'état survit d'un passage à l'autre
        self.aller("reprendre")
        self.assertEqual(self.lu()["mode"], "actif")
        self.aller("urgence")
        self.assertEqual(self.lu()["mode"], "urgence")

    def test_mauvais_mot_de_passe_ne_detruit_rien(self):
        self.aller()
        avant = self.etat.read_bytes()
        self.assertFalse(self.aller(mdp="une autre phrase longue"))
        self.assertEqual(self.etat.read_bytes(), avant)
        with self.assertRaises(InvalidTag):
            nuage.dechiffrer(avant, "une autre phrase longue")

    def test_sans_mot_de_passe(self):
        self.assertFalse(self.aller(mdp=""))
        self.assertFalse(self.etat.exists())

    def test_panne(self):
        self.c.panne = True
        self.assertTrue(self.aller())
        self.assertIn("panne", self.lu()["erreur"])
