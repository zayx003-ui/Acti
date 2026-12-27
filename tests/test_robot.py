import base64
import json
import math
import os
import random
import sys
import tempfile
import time
import unittest
from decimal import Decimal as D
from pathlib import Path

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(ICI), ICI]
import backtest as B
import robot
import strategie as S
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from faux_revolutx import Bourse
from prive import ComptePrive
from revolutx import ErreurAPI, RevolutX

H, MDP = S.HEURE, "phrase de test seulement"
T0 = (int(time.time() * 1000) // S.JOUR - 125) * S.JOUR


def marche(n, graine, prix):
    r, b = random.Random(graine), []
    for i in range(n):
        o = prix
        c = o * (1 + r.gauss(0.0004 * math.sin(i / 150) + 0.0002, 0.006))
        b.append([T0 + i * H, o, max(o, c) * 1.002, min(o, c) * .998, c, r.uniform(5, 30)])
        prix = c
    return b


class Base(unittest.TestCase):
    def setUp(self):
        k = Ed25519PrivateKey.generate()
        self.x = Bourse({"BTC-EUR": marche(3100, 1, 40000.), "ETH-EUR": marche(3100, 2, 2000.)}, 0, k.public_key())
        self.x.now = T0 + 2990 * H + 180_000
        self.url = self.x.servir()
        pem = k.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode()
        self.prive = ComptePrive("k" * 64, pem, self.url)
        self.sauves = []
        self.r = self.robot()
        self.r.e["reglages"]["preuve"] = False  # ici on teste les ordres ; la protection a son propre test
        self.r.lire_marche()

    def tearDown(self):
        self.x.serveur.shutdown()
        self.x.serveur.server_close()

    def robot(self, etat=None, prive=True):
        return robot.Robot(etat, RevolutX(self.url, pause=0), self.prive if prive else None, lambda: self.x.now, lambda s: None,
                           lambda e: self.sauves.append(json.dumps(e)))

    def allumer(self):
        self.r.commander({"id": "on", "t": self.x.now, "type": "reel_on"})
        self.assertTrue(self.r.e["commandes"][-1]["ok"], self.r.e["commandes"][-1])

    def signal(self, p="BTC-EUR"):
        d = {"paire": p, "bougie": self.x.now // H * H - H, "prix": self.r.prix[p]["bid"], "stop_rel": .02, "objectif_rel": .05,
             "strategie": "tendance", "score": 80, "pour": [], "indicateurs": {"atr_pct": 1}}
        self.r._proposer(d)
        return d

    def tour(self, minutes=15):
        self.x.now += minutes * 60_000
        self.r.lire_prix()
        self.r.probleme = ""
        self.r._surveiller()

    def achats(self):
        return [json.loads(c) for m, f, c in self.x.recus if m == "POST" and '"buy"' in c]


class Passe(Base):
    """Les bougies déjà lues sont gardées d'un passage à l'autre : mêmes décisions, beaucoup moins de questions à Revolut X."""

    def compter(self, r):
        n, vrai = [], r.client.bougies
        r.client.bougies = lambda p, a, z, m=60: n.append((p, (z - a) // H)) or vrai(p, a, z, m)
        return n

    def test_memes_bougies_en_une_seule_question(self):
        self.r.analyser()
        garde = json.loads(json.dumps(self.r.passe))
        self.assertEqual(set(garde), {"BTC-EUR", "ETH-EUR"})
        self.x.now += 2 * H
        libre, avec = self.robot(), self.robot()
        avec.reprendre_passe(garde)
        for r in (libre, avec):
            r.lire_marche()
        cible = self.x.now // H * H - H
        n = self.compter(avec)
        for p in avec.infos:
            self.assertEqual(avec._bougies(p, cible), libre._bougies(p, cible))
        self.assertEqual(sorted(h > 100 for _, h in n), [False, True])  # une seule crypto relue en entier, chacune son tour
        for r in (libre, avec):
            r.analyser()
        self.assertEqual(libre.e["decisions"], avec.e["decisions"])

    def test_bougies_gardees_fausses_ou_abimees(self):
        self.r.analyser()
        bon = json.loads(json.dumps(self.r.passe))
        for abimer in (lambda l: l[-5].__setitem__(4, l[-5][4] * 1.5), lambda l: l[10].__setitem__(2, -1), lambda l: l.reverse(), lambda l: l[3].pop(), lambda l: l.__setitem__(0, None)):
            faux = json.loads(json.dumps(bon))
            for p in faux:
                abimer(faux[p][1])
            r = self.robot()
            r.lire_marche()
            r.reprendre_passe(faux)
            cible = self.x.now // H * H - H
            self.assertEqual(r._bougies("BTC-EUR", cible), bon["BTC-EUR"][1])
        self.r.reprendre_passe(None)

    def test_une_crypto_sans_echange_ne_bloque_pas_les_autres(self):
        dodo = []
        self.r.attendre = dodo.append
        cible = self.x.now // H * H - H
        self.r.e["courbes"] = {}
        self.r._bougies = lambda p, c, v=self.r._bougies: v(p, c)[:-1] if p == "ETH-EUR" else v(p, c)
        self.r._analyser_lot(["BTC-EUR"] * 3 + ["ETH-EUR"], cible, 10)
        self.assertEqual(len(dodo), 1)
        self.assertEqual(self.r.e["decisions"]["ETH-EUR"]["decision"], "BLOCKED")


class Reel(Base):
    def test_eteint_par_defaut(self):
        d = self.signal()
        self.assertIsNotNone(self.r.sim.e["position"])
        self.assertEqual(self.achats(), [])
        self.assertIn("Réel", d["refus"])

    def test_achat_protege_puis_stop(self):
        self.allumer()
        self.signal()
        p = self.r.reel.e["position"]
        self.assertLessEqual(p["paye"], 1.5)  # 75 % de 2 €
        o = self.x.ordres[p["protection"]]
        self.assertEqual(o["type"], "tpsl")
        self.assertAlmostEqual(float(o["stop_loss"]["trigger_price"]), p["entree_prix"] * .98, delta=.02)
        self.assertLessEqual(D(o["quantity"]), D(str(p["quantite"])))
        self.x.bouger("BTC-EUR", p["stop"] * .999)
        self.tour()
        self.assertIsNone(self.r.reel.e["position"])
        t = self.r.reel.e["trades"][-1]
        self.assertEqual(t["motif"], "Stop-loss")
        self.assertAlmostEqual(self.r.reel.valeur(), float(self.x.soldes["EUR"][0]), places=4)  # le bot et la bourse sont d'accord
        self.assertTrue(-.05 < t["pnl"] < -.02, t["pnl"])
        s = self.r.sim.e["trades"][-1]
        self.assertAlmostEqual(s["pnl"], t["pnl"], delta=.004)  # la simulation ressemble au réel

    def test_objectif(self):
        self.allumer()
        self.signal()
        self.x.bouger("BTC-EUR", self.r.reel.e["position"]["objectif"] * 1.001)
        self.tour()
        self.assertEqual(self.r.reel.e["trades"][-1]["motif"], "Objectif atteint")
        self.assertGreater(self.r.reel.e["trades"][-1]["pnl"], .05)

    def test_reponse_perdue_un_seul_achat(self):
        self.allumer()
        self.x.pannes.add("reponse_perdue")
        self.signal()
        self.assertEqual(len(self.achats()), 1)
        self.assertIsNotNone(self.r.reel.e["position"]["protection"])

    def test_plantage_apres_achat(self):
        """Le programme meurt juste après l'envoi : au passage suivant il retrouve l'achat et le protège."""
        self.allumer()
        self.x.pannes |= {"reponse_perdue", "historique"}
        self.signal()
        self.assertIsNotNone(self.r.reel.e["intention"])
        etat = next(s for s in reversed(self.sauves) if json.loads(s)["reel"]["intention"])
        self.r = self.robot(json.loads(etat))
        self.x.pannes.clear()
        self.r.lire_marche()
        self.signal("ETH-EUR")  # aucun second achat tant que le doute existe
        self.assertEqual(len(self.achats()), 1)
        self.tour()
        p = self.r.reel.e["position"]
        self.assertEqual(self.x.ordres[p["protection"]]["status"], "new")
        self.assertEqual(len(self.achats()), 1)

    def test_stop_refuse_on_revend(self):
        self.allumer()
        self.x.pannes.add("refus_stop")
        self.signal()
        self.assertIsNone(self.r.reel.e["position"])
        self.assertEqual(self.r.reel.e["trades"][-1]["motif"], "Stop impossible à poser")
        self.assertLess(float(self.x.soldes["BTC"][0]), 1e-7)

    def test_achat_partiel(self):
        self.allumer()
        self.x.pannes.add("partiel")
        self.signal()
        p = self.r.reel.e["position"]
        self.assertTrue(.7 < p["paye"] < 1)
        self.assertLessEqual(float(self.x.ordres[p["protection"]]["quantity"]), p["quantite"])

    def test_vente_demandee(self):
        self.allumer()
        self.signal()
        self.r.commander({"id": "v", "t": self.x.now, "type": "reel_vendre"})
        self.tour()
        self.assertIsNone(self.r.reel.e["position"])
        self.assertFalse(self.r.reel.e["actif"])
        self.assertFalse([o for o in self.x.ordres.values() if o["status"] == "new"])
        self.assertEqual(self.r.reel.e["trades"][-1]["motif"], "Vente demandée par toi")

    def test_panne_totale_garde_le_stop(self):
        self.allumer()
        self.signal()
        self.x.pannes.add("tout")
        self.r._surveiller()
        self.assertTrue(self.r.probleme)
        self.x.pannes.clear()
        self.assertEqual(self.x.ordres[self.r.reel.e["position"]["protection"]]["status"], "new")

    def test_stop_annule_a_la_main_est_repose(self):
        self.allumer()
        self.signal()
        ancien = self.r.reel.e["position"]["protection"]
        self.prive.annuler(ancien)
        self.tour()
        neuf = self.r.reel.e["position"]["protection"]
        self.assertNotEqual(ancien, neuf)
        self.assertEqual(self.x.ordres[neuf]["status"], "new")

    def test_vendue_ailleurs(self):
        self.allumer()
        self.signal()
        self.prive.annuler(self.r.reel.e["position"]["protection"])
        self.x.soldes["BTC"] = [D(0), D(0)]
        self.tour()
        self.assertFalse(self.r.reel.e["actif"])
        self.assertTrue(self.r.reel.e["trades"][-1]["estime"])

    def test_nouvelles_alertes_silence_et_limite(self):
        def dire(t, **k):
            self.r.commander({"id": t + str(k), "t": self.x.now, "type": t, **k})
            return self.r.e["commandes"][-1]["ok"]
        self.r.passage()
        self.assertTrue(dire("alerte", paire="BTC-EUR", prix=1, genre="pct"))
        self.assertTrue(dire("alerte", paire="BTC-EUR", prix=100, genre="note"))
        self.assertFalse(dire("alerte", paire="BTC-EUR", prix=80, genre="pct"))
        self.r._var24 = lambda p: -3.2
        avant = len(self.r.e["alertes"])
        self.r.annoncer()
        self.assertEqual(len(self.r.e["alertes"]), avant - 1)
        n = self.r.e["notif"]["liste"][-1]
        self.assertEqual(n["genre"], "alerte")
        self.assertGreater(len(n["courbe"]), 10)
        self.assertTrue(dire("silence", actif=True))
        import unittest.mock as M
        for heure, muet in ((3, True), (14, False), (23, True)):
            with M.patch.object(robot, "datetime") as d:
                d.fromtimestamp.return_value.hour = heure
                self.assertEqual(self.r.nuit(), muet)
        self.assertEqual(self.r.e["commandes"][-1]["type"], "silence")
        self.assertTrue(dire("regler", reglages={"perte_jour": 5}))
        e = self.r.sim.e
        e["trades"].append({"partie": e["partie"], "entree": self.x.now - 9 * S.JOUR, "sortie": self.x.now, "pnl": -.5 * e["somme"], "frais": 0})
        self.assertIn("Limite de perte du jour atteinte", self.r.sim.interdits(self.x.now))
        self.assertTrue(dire("regler", reglages={"perte_jour": None}))
        self.assertNotIn("Limite de perte du jour atteinte", self.r.sim.interdits(self.x.now))

    def test_actus(self):
        import actus
        brut = ("<rss><channel><item><title>Bitcoin &amp; l&#039;or <b>x</b></title><link>https://cryptoast.fr/a-b/</link><pubDate>Sat, 26 Dec 2026 08:30:27 +0000</pubDate></item>"
                "<item><title>Pub</title><link>https://cryptoast.fr/p/</link><pubDate>Sat, 26 Dec 2026 08:30:27 +0000</pubDate><category><![CDATA[Sponso]]></category></item>"
                "<item><title>Piège</title><link>javascript:alert(1)</link><pubDate>Sat, 26 Dec 2026 08:30:27 +0000</pubDate></item></channel></rss>")
        l = actus.lire(brut)
        self.assertEqual([x["titre"] for x in l], ["Bitcoin & l'or x"])
        g = actus.agenda([{"title": "Core PCE Price Index m/m", "country": "USD", "date": "2026-12-23T08:30:00-05:00", "impact": "High", "forecast": "0.2%", "previous": "0.3%"},
                          {"title": "x", "country": "NZD", "date": "2026-12-23T08:30:00-05:00", "impact": "High"}, {"title": "y", "country": "EUR", "date": "?", "impact": "High"}])
        self.assertEqual([(x["titre"], x["t"], x["fort"]) for x in g], [("Inflation (PCE)", 1798032600000, True)])

    def test_crypto_surveillee_seulement(self):
        """Une crypto ajoutée est montrée, mais ni achetée, ni attendue, tant qu'elle n'est pas cochée."""
        self.assertNotIn("SUI", self.r.e["reglages"]["cryptos"])
        self.x.b["SUI-EUR"] = marche(3100, 5, .5)
        self.x.b["NEAR-EUR"] = marche(3100, 6, 2.)
        vraies = self.r.client.bougies  # NEAR : aucun échange depuis 4 h
        self.r.client.bougies = lambda p, *a: [z for z in vraies(p, *a) if p != "NEAR-EUR" or z[0] < self.x.now - 4 * H]
        pauses, vus = [], []
        self.r.attendre = pauses.append
        vrai = S.decider
        S.decider = lambda *a, **k: {**vrai(*a, **k), "decision": "BUY", "blocages": []}
        self.r._proposer = lambda d: vus.append(d["paire"])
        try:
            self.r.e["heure_faite"] = 0
            self.r.lire_marche()
            self.r.analyser()
        finally:
            S.decider = vrai
        self.assertEqual(set(vus), {"BTC-EUR", "ETH-EUR"})
        self.assertEqual(pauses, [])
        self.assertEqual(self.r.e["decisions"]["SUI-EUR"]["decision"], "BLOCKED")
        self.assertIn("SUI-EUR", self.r.e["courbes"])
        self.assertEqual(self.r.e["decisions"]["NEAR-EUR"]["blocages"], ["Données périmées ou absentes"])

    def test_ne_touche_pas_aux_autres_cryptos(self):
        self.x.soldes["BTC"] = [D("0.5"), D(0)]
        self.allumer()
        self.signal()
        self.r.commander({"id": "v", "t": self.x.now, "type": "reel_vendre"})
        self.tour()
        self.assertGreaterEqual(self.x.soldes["BTC"][0], D("0.5"))

    def test_solde_insuffisant(self):
        self.x.soldes["EUR"][0] = D("0.40")
        self.r.commander({"id": "a", "t": self.x.now, "type": "reel_on"})
        c = self.r.e["commandes"][-1]
        self.assertFalse(c["ok"])
        self.assertIn("Pas possible", c["texte"])

    def test_plafond(self):
        with self.assertRaises(ValueError):
            self.r.regler({"somme": 51})
        with self.assertRaises(ErreurAPI):
            self.r.reel.c.acheter("x", "BTC-EUR", D(1), D(60), {"now": 0})
        self.assertEqual(self.achats(), [])

    def test_perte_totale(self):
        self.allumer()
        self.r.reel.e["gagne"] = -.55
        self.tour()
        self.assertFalse(self.r.reel.e["actif"])
        self.signal()
        self.assertEqual(self.achats(), [])

    def test_extinction_et_prolongation(self):
        prolonger = lambda n: (self.r.commander({"id": n, "t": self.x.now, "type": "reel_prolonger"}), self.r.e["commandes"][-1]["ok"])[1]
        self.assertFalse(prolonger("p0"))  # n'allume jamais un réel éteint
        self.assertFalse(self.r.reel.e["actif"])
        self.allumer()
        self.assertEqual(self.r.reel.e["expire"], self.x.now + 100 * S.JOUR)
        self.r.reel.e["expire"] = self.x.now + S.JOUR
        self.assertTrue(prolonger("p1"))
        self.assertEqual(self.r.reel.e["expire"], self.x.now + 100 * S.JOUR)
        self.r.reel.e["expire"] = self.x.now
        self.tour()
        self.assertFalse(self.r.reel.e["actif"])

    def test_indice_eloigne(self):
        self.allumer()
        self.x.ecart = 1.02
        self.r.lire_prix()
        self.assertIn("marché mondial", self.signal()["refus"]["Réel"])
        self.assertEqual(self.achats(), [])

    def test_sauvegarde_impossible_pas_d_ordre(self):
        self.allumer()

        def echec():
            raise OSError
        self.r.reel.enregistrer = echec
        self.signal()
        self.assertEqual(self.achats(), [])

    def test_trades_du_jour(self):
        self.r.regler({"trades_jour": 1})
        self.allumer()
        self.signal()
        self.x.bouger("BTC-EUR", self.r.reel.e["position"]["objectif"] * 1.001)
        self.tour(1)
        self.signal("ETH-EUR")
        self.assertEqual(len(self.achats()), 1)

    def test_mauvaise_cle(self):
        k = Ed25519PrivateKey.generate().private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode()
        self.prive = ComptePrive("k" * 64, k, self.url)
        self.r = self.robot()
        self.r.commander({"id": "a", "t": self.x.now, "type": "reel_on"})
        self.assertFalse(self.r.e["commandes"][-1]["ok"])


class Commandes(Base):
    def test_une_seule_fois(self):
        c = {"id": "z", "t": self.x.now, "type": "regler", "reglages": {"somme": 5}}
        self.r.commander(c)
        self.r.commander({**c, "reglages": {"somme": 9}})
        self.assertEqual(self.r.e["reglages"]["somme"], 5)
        self.assertEqual(self.r.sim.valeur(), 5)
        self.r.commander({"id": "vieux", "t": self.x.now - 3 * H, "type": "reel_on"})
        self.assertFalse(self.r.e["reel"]["actif"])
        self.r.commander({"id": "x", "t": self.x.now, "type": "__init__"})
        self.assertFalse(self.r.e["commandes"][-1]["ok"])

    def test_mettre_en_route_et_arreter(self):
        dire = lambda n, t: self.r.commander({"id": n, "t": self.x.now, "type": t})
        dire("1", "sim_off")
        self.signal()
        self.assertIsNone(self.r.sim.e["position"])
        dire("2", "sim_on")
        self.x.now += H
        self.r.lire_prix()
        self.signal()
        self.assertIsNotNone(self.r.sim.e["position"])
        self.assertEqual(self.achats(), [])

    def test_graphes(self):
        g = self.r.graphes()
        self.assertEqual(g["BTC"]["h"][-1][0], self.x.now // H * H - H)
        self.assertGreater(len(g["BTC"]["h"]), 590)
        n = len(self.x.recus)
        self.assertEqual(self.r.graphes(lambda nom: g[nom])["BTC"], g["BTC"])
        self.assertEqual(len(self.x.recus), n)

    def test_reglages_refuses(self):
        for n in ({"stop": 0}, {"somme": "2"}, {"somme": True}, {"cryptos": []}, {"stop": 5, "objectif": 4}, {"profil": "yolo"}):
            with self.assertRaises(ValueError):
                self.r.regler(n)
        self.assertEqual(self.r.e["reglages"], {**robot.DEPART, "preuve": False})

    def test_passage_complet_chiffre(self):
        with tempfile.TemporaryDirectory() as d:
            e, s = Path(d) / "acti.enc", Path(d) / "site"
            aller = lambda **k: robot.principal(e, s, client=RevolutX(self.url, pause=0), prive=self.prive, mdp=k.pop("mdp", MDP),
                                                attendre=lambda s: None, horloge=lambda: self.x.now, **k)
            r = aller()
            self.assertEqual(r.probleme, "")
            self.assertEqual(r.e["test"]["etat"], "fini", r.e["test"])
            h = r.vue()["marche"][0]["h"]
            self.assertEqual(len(h["c"]), 169)
            self.assertEqual(h["t"], self.x.now // H * H)
            self.assertNotIn(None, h["c"])
            brut = e.read_bytes() + (s / "donnees.json").read_bytes() + (s / "notif.json").read_bytes()
            self.assertNotIn(b"BTC-EUR", brut)
            coffre = robot.Coffre(MDP)
            cmd = robot.b64(coffre.fermer(json.dumps({"id": "1", "t": self.x.now, "type": "reel_on"}).encode(), b"acti-commande"))
            self.assertTrue(aller(commande=cmd).e["reel"]["actif"])
            faux = robot.b64(robot.Coffre("un autre mot de passe").fermer(b'{"id":"2","t":0,"type":"reel_off"}', b"acti-commande"))
            self.assertTrue(aller(commande=faux).e["reel"]["actif"])
            avant = e.read_bytes()
            self.assertIsNone(aller(mdp="mauvais mot de passe !"))
            self.assertEqual(e.read_bytes(), avant)
            self.assertFalse(aller(action="urgence").e["reel"]["actif"])
            n = json.loads((s / "notif.json").read_text())
            x = base64.b64decode(n["d"])
            cle = base64.b64decode(r.e["notif"]["cle"])
            self.assertIn("Réel", robot.AESGCM(cle).decrypt(x[:12], x[12:], None).decode())

    def test_resume_du_dimanche(self):
        self.x.now += (6 - time.gmtime(self.x.now / 1000).tm_wday) * S.JOUR
        self.x.now = self.x.now // S.JOUR * S.JOUR + 18 * H
        self.r.resumer()
        self.r.resumer()
        self.assertEqual(sum("semaine" in x["titre"] for x in self.r.e["notif"]["liste"]), 1)

    def test_solde_detaille(self):
        self.x.soldes["ETH"] = [D("0.01"), D(0)]
        self.x.soldes["ZZZ"] = [D("5"), D(0)]
        self.r.lire_solde()
        s = self.r.e["solde"]
        self.assertAlmostEqual(s["total"], 2 + .01 * self.r.prix["ETH-EUR"]["bid"], places=6)
        self.assertTrue(s["partiel"])  # ZZZ n'a pas de prix : jamais inventé
        self.assertIsNone(next(a for a in s["avoirs"] if a["c"] == "ZZZ")["v"])
        self.assertEqual(self.r.e.get("soldes", []), [])
        del self.x.soldes["ZZZ"]
        self.r.lire_solde()
        self.assertEqual(len(self.r.e["soldes"]), 1)

    def test_alertes_et_objectif(self):
        titres = lambda: [x["titre"] for x in self.r.e["notif"]["liste"]]
        dire = lambda n, t, **k: (self.r.commander({"id": n, "t": self.x.now, "type": t, **k}), self.r.e["commandes"][-1]["ok"])[1]
        b = self.r.prix["BTC-EUR"]["bid"]
        self.assertTrue(dire("a", "alerte", paire="BTC-EUR", prix=b * 1.01, vu=b))
        self.assertTrue(dire("b", "alerte", paire="BTC-EUR", prix=b * .9, vu=b))
        self.assertFalse(dire("c", "alerte", paire="BTC-EUR", prix="1", vu=b))
        self.assertFalse(dire("d", "alerte", paire="ZZZ-EUR", prix=1, vu=2))
        self.r.annoncer()
        self.assertEqual(len(self.r.e["alertes"]), 2)
        self.x.bouger("BTC-EUR", b * 1.02)
        self.r.lire_prix()
        self.r.annoncer()
        self.r.annoncer()
        self.assertEqual(sum("🎯 BTC a dépassé" in x for x in titres()), 1)
        self.assertTrue(dire("e", "alerte_off", alerte="b"))
        self.assertEqual(self.r.e["alertes"], [])
        self.assertFalse(dire("f", "objectif", montant=1, mode="sim"))
        self.assertTrue(dire("g", "objectif", montant=3, mode="sim"))
        self.r.sim.e["gagne"] = 1.5
        self.r.annoncer()
        self.r.annoncer()
        self.assertEqual(titres().count("🏆 Simulation : objectif atteint !"), 1)
        self.assertEqual(self.r.vue()["sim"]["btc0"]["partie"], 1)

    def test_bilan_du_soir_une_fois(self):
        self.x.now = self.x.now // S.JOUR * S.JOUR + 20 * H
        self.r.annoncer()
        self.r.annoncer()
        self.assertEqual(sum(x["canal"] == "bilan" for x in self.r.e["notif"]["liste"]), 1)

    def test_urgence_simulation(self):
        self.signal()
        self.r.commander({"id": "u", "t": self.x.now, "type": "sim_urgence"})
        self.tour()
        self.assertIsNone(self.r.sim.e["position"])
        self.assertFalse(self.r.sim.e["actif"])

    def test_somme_de_simulation_libre(self):
        dire = lambda n, t, **k: (self.r.commander({"id": n, "t": self.x.now, "type": t, **k}), self.r.e["commandes"][-1]["ok"])[1]
        self.assertFalse(dire("a", "sim_somme", montant=1e9))
        self.assertTrue(dire("b", "sim_somme", montant=1000))
        self.assertEqual((self.r.sim.valeur(), self.r.reel.valeur(), self.r.e["reglages"]["somme"]), (1000, 2, 2))
        self.allumer()  # allumer le réel ne touche plus la simulation
        self.assertEqual(self.r.sim.valeur(), 1000)
        self.signal()
        self.assertGreater(self.r.sim.e["position"]["paye"], 500)  # au-delà du plafond du réel
        self.assertLessEqual(self.r.reel.e["position"]["paye"], 2)
        self.assertTrue(dire("c", "sim_repartir"))
        self.assertEqual(self.r.sim.valeur(), 1000)
        self.assertTrue(dire("d", "sim_somme", montant=None))
        self.assertEqual(self.r.sim.valeur(), 2)

    def test_signaux_et_attentes(self):
        self.r.analyser()
        x = self.r.vue()["marche"][0]
        self.assertEqual([a[0] for a in x["att"]], ["cassure", "tendance", "rebond"])
        n = 0
        for m in self.r.vue()["marche"]:
            for s in m["sig"]:
                n += 1
                if s["sortie"]:
                    self.assertGreaterEqual(s["sortie"], s["entree"])
                    self.assertLess(s["pct"], 100 * (s["sortie_prix"] / s["entree_prix"] - 1))  # frais comptés
        f = self.r.series["BTC-EUR"]
        for i in range(400, 2800):  # l'écran et la décision ne doivent jamais se contredire
            rempli = next((k for k, c in S.attentes(f, i) if all(z[2] for z in c)), None)
            self.assertEqual(S.decider(f, i, self.r.cfg())["strategie"], rempli)

    def test_ntfy(self):
        import http.server
        import threading
        recu, code = [], [200]

        class F(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                recu.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(code[0])
                self.end_headers()

            def do_GET(self):
                recu.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass
        f = http.server.ThreadingHTTPServer(("127.0.0.1", 0), F)
        threading.Thread(target=f.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{f.server_port}"
        dire = lambda n, t, **k: self.r.commander({"id": n, "t": self.x.now, "type": t, **k})
        self.r.prevenir("Avant", "12.00 €")
        self.r.envoyer_ntfy(url)
        self.assertEqual(recu, [])  # éteint : rien ne sort
        dire("1", "ntfy", mode="discret")
        sujet = self.r.e["ntfy"]["sujet"]
        self.assertRegex(sujet, r"^acti-[0-9a-f]{40}$")
        self.r.prevenir("Réel : vente BTC", "‹+0,123 €› net. Prix : 50 000 €.")
        self.r.prevenir("BTC : prix atteint", "50000 €", "marche")
        self.r.envoyer_ntfy(url)
        self.assertEqual([m["title"] for m in recu], ["👋 ACTI est relié", "Réel : vente BTC", "BTC : prix atteint", "😴 Le bot s'est endormi"])
        self.assertEqual([recu[1]["message"], recu[2]["message"]], ["••• net. Prix : 50 000 €.", "50000 €"])
        self.assertEqual((recu[-1]["delay"], recu[-1]["sequence_id"]), ("90min", "veille"))
        code[0] = 429
        self.r.prevenir("Essai", "x")
        self.r.envoyer_ntfy(url)
        self.assertIn("saturé", self.r.e["ntfy"]["erreur"])
        code[0] = 200
        recu.clear()
        self.r.envoyer_ntfy(url)
        self.assertEqual(recu[0]["title"], "Essai")  # rien de perdu, rien en double
        self.assertEqual(len(recu), 2)
        dire("2", "ntfy", mode="off")
        recu.clear()
        self.r.envoyer_ntfy(url)
        self.r.envoyer_ntfy(url)
        self.assertEqual(recu, [f"/{sujet}/veille/delete"])
        f.shutdown()
        f.server_close()

    def test_ancien_etat_accepte(self):
        self.r.e["but"] = {"montant": 3, "atteint": {"Simulation": 5}}
        for k in ("buts", "alertes", "soldes", "mouvements", "soir"):
            self.r.e.pop(k, None)
        self.r = self.robot(json.loads(json.dumps(self.r.e)))
        self.r.passage()
        self.assertEqual(self.r.probleme, "")
        self.assertEqual(json.loads(json.dumps(self.r.vue()))["buts"]["sim"], {"montant": 3, "t": 5})

    def test_simulation_seule_sans_cle(self):
        self.r = self.robot(prive=False)
        self.r.passage()
        self.assertEqual(self.r.probleme, "")


class Regles(unittest.TestCase):
    def test_backtest_suit_les_reglages(self):
        b = {"BTC-EUR": marche(3000, 5, 100.)}
        cfg = {**S.DEFAUT, "stop_fixe": 2, "objectif_fixe": 6, "part": 75, "suiveur": False, "score_min": 50}
        r = B.simuler(b, cfg, 2.0, arret_drawdown=False)
        self.assertGreater(len(r["trades"]), 3)
        for t in r["trades"]:
            self.assertAlmostEqual(t["stop"] / t["entree_prix"], .98, places=6)
            self.assertLess(t["quantite"] * t["entree_prix"], 2.2)


if __name__ == "__main__":
    unittest.main()
