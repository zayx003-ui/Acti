import base64
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ia  # noqa: E402
from robot import Coffre  # noqa: E402

MDP = "un mot de passe long"


class IA(unittest.TestCase):
    def test_chiffres_inventes(self):
        self.assertEqual(ia.suspects("BTC est à 54433 €, soit 1,20 %, 2 raisons", "BTC : 54 433 €, 1,2 %"), set())
        self.assertEqual(ia.suspects("Il ira à 60 000 €", "BTC : 54 433 €"), {60000.0})

    def test_consignes_et_regle(self):
        m = ia.messages({"faits": "F", "question": "Q", "regle": "R", "fil": [{"moi": True, "t": "a"}] * 9})
        self.assertEqual(len(m), 6)
        self.assertIn("RÉPONSE DU BOT :\nR", m[0]["content"])

    def test_aller_retour_chiffre(self):
        i = "0" * 8 + "-0000-4000-8000-" + "0" * 12
        with tempfile.TemporaryDirectory() as d:
            def q(t):
                return base64.b64encode(Coffre(MDP).fermer(json.dumps({"id": i, "t": t, "question": "?", "faits": ""}).encode(), b"acti-ia-question")).decode()
            with mock.patch.dict(os.environ, {"ACTI_MDP": MDP, "QUESTION": q(0)}):
                self.assertRaises(ValueError, ia.ouvrir, d)
            with mock.patch.dict(os.environ, {"ACTI_MDP": MDP, "QUESTION": q(time.time() * 1000)}):
                ia.ouvrir(d)
                with mock.patch.object(ia, "allumer"), mock.patch.object(ia, "demander", return_value="Salut"):
                    ia.penser(d, "", "")
                ia.fermer(d)
            brut = base64.b64decode(Path(d, "sortie", i + ".enc").read_text())
            self.assertNotIn(b"Salut", brut)
            self.assertEqual(json.loads(Coffre(MDP).ouvrir(brut, b"acti-ia-reponse")), {"ok": True, "texte": "Salut"})


if __name__ == "__main__":
    unittest.main()
