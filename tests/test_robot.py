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
import compte as C
import robot
import strategie as S
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from compte import neuf
from faux_revolutx import Bourse
from prive import ComptePrive
from revolutx import RevolutX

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


def ancien_achat(c, d, prix, infos, now):
    """Refait un achat de l'ancienne règle, avec un vrai ordre chez le faux Revolut X. Le bot, lui, ne sait plus le faire."""
    p, t = d["paire"], prix[d["paire"]]
    i = {**infos[p], "now": now}
    q = C._arrondi(min(c.valeur(), 50) * c.r["part"] / 100 / (t["ask"] * 1.003), i["pas"])
    c.e["intention"] = {"id": C._id(c.nom, c.e["partie"], p, d["bougie"]), "t": now, "paire": p, "stop_rel": d["stop_rel"], "objectif_rel": d["objectif_rel"], "strategie": d["strategie"],
                        "score": d["score"], "pour": d["pour"], "prevu": t["ask"], "version": S.VERSION}
    c.enregistrer()
    c._ouvrir(c.c.acheter(c.e["intention"]["id"], p, q, C._arrondi(t["ask"] * 1.003, i["pas_prix"]), i), i)


class Base(unittest.TestCase):
    def setUp(self):
        k = Ed25519PrivateKey.generate()
        self.x = Bourse({"BTC-EUR": marche(3100, 1, 40000.), "ETH-EUR": marche(3100, 2, 2000.)}, 0, k.public_key())
        self.x.now = T0 + 2990 * H + 180_000
        self.url = self.x.servir()
        pem = k.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode()
        self.prive = ComptePrive("k" * 64, pem, self.url, dormir=lambda s: None)
        self.sauves = []
        self.r = self.robot()
        self.r.lire_marche()

    def tearDown(self):
        self.x.serveur.shutdown()
        self.x.serveur.server_close()

    def robot(self, etat=None, prive=True):
        return robot.Robot(etat, RevolutX(self.url, pause=0), self.prive if prive else None, lambda: self.x.now, lambda s: None,
                           lambda e: self.sauves.append(json.dumps(e)))

    def signal(self, p="BTC-EUR"):
        """Une position laissée par l'ancienne règle."""
        c = self.r.ancien
        c.r = {**c.r, "part": 75}
        ancien_achat(c, {"paire": p, "bougie": self.x.now // H * H - H, "stop_rel": .02, "objectif_rel": .05, "strategie": "tendance", "score": 80, "pour": []}, self.r.prix, self.r.infos, self.x.now)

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

    def test_bougies_en_retard_ne_font_pas_attendre(self):
        """Juste après l'heure pile, le bot ne dort pas : il finit vite et analysera au passage suivant."""
        dodo, vrai = [], self.r._bougies
        self.r.attendre = dodo.append
        self.x.now = self.x.now // H * H + 60_000
        self.r.e["heure_faite"] = 0
        self.r._bougies = lambda p, c: vrai(p, c)[:-1]
        self.r.passage()
        self.assertEqual((dodo, self.r.e["heure_faite"], self.r.probleme), ([], 0, ""))
        self.r._bougies = vrai
        self.r.passage()
        self.assertEqual((dodo, self.r.e["heure_faite"]), ([], self.x.now // H * H - H))
        self.assertEqual(self.r.probleme, "")

    def test_une_demande_qui_attend_ecourte_les_informations(self):
        self.r.passage()
        anciens = self.r.graphes()
        self.x.now += 2 * H
        fait, lus, vrai = self.r.e["heure_faite"], [], self.r.client.bougies
        r = self.robot(json.loads(json.dumps(self.r.e)))
        r.client.bougies = lambda p, *a: lus.append(p) or vrai(p, *a)
        r.file_attente = lambda: True
        try:
            r.passage()
            lus.clear()  # la grille a lu ce qu'il lui fallait
            r.analyser()
            g = r.graphes(anciens.get)
        finally:
            r.client.bougies = vrai
        self.assertEqual((lus, r.e["heure_faite"], r.probleme), ([], fait, ""))
        self.assertEqual(set(g), set(anciens))
        r = self.robot(json.loads(json.dumps(r.e)))
        r.passage()
        self.assertGreater(r.e["heure_faite"], fait)

    def test_analyse_ecourtee_reprend_ou_elle_s_est_arretee(self):
        self.r.passage()
        self.x.now += 2 * H
        lus, vrai, r = [], self.r.client.bougies, self.r
        r.client.bougies = lambda p, *a: lus.append(p) or vrai(p, *a)
        fait, choix = r.e["heure_faite"], iter([False, True])
        r.ceder = lambda: next(choix, True)
        r.analyser()
        self.assertEqual((set(lus), r.e["heure_faite"]), ({"BTC-EUR"}, fait))
        garde, lus[:] = {p: list(x) for p, x in r.passe.items()}, []
        n = self.robot(json.loads(json.dumps(r.e)))
        n.lire_marche()
        n.reprendre_passe(json.loads(json.dumps(garde)))
        n.client.bougies = lambda p, *a: lus.append(p) or vrai(p, *a)
        n.analyser()
        self.assertEqual(set(lus), {"ETH-EUR"})
        self.assertGreater(n.e["heure_faite"], fait)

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
    """Une position laissée par l'ancienne règle garde son stop et son objectif, jusqu'à la vente."""

    def setUp(self):
        super().setUp()
        self.r.e["reel"].update(neuf(2, self.x.now))

    @property
    def pos(self):
        return self.r.ancien.e["position"]

    def dernier(self):
        return self.r.ancien.e["trades"][-1]

    def test_protege_puis_stop(self):
        self.signal()
        p = self.pos
        self.assertLessEqual(p["paye"], 1.5)
        o = self.x.ordres[p["protection"]]
        self.assertEqual(o["type"], "tpsl")
        self.assertAlmostEqual(float(o["stop_loss"]["trigger_price"]), p["entree_prix"] * .98, delta=.02)
        self.assertEqual(self.r.vue()["restes"][0]["mode"], "Ancienne règle")
        self.x.bouger("BTC-EUR", p["stop"] * .999)
        self.tour()
        self.assertIsNone(self.pos)
        self.assertEqual(self.dernier()["motif"], "Stop-loss")
        self.assertAlmostEqual(self.r.ancien.valeur(), float(self.x.soldes["EUR"][0]), places=4)
        self.assertEqual(self.r.vue()["reel"]["trades"][0]["motif"], "Stop-loss")  # l'historique reste visible

    def test_objectif(self):
        self.signal()
        self.x.bouger("BTC-EUR", self.pos["objectif"] * 1.001)
        self.tour()
        self.assertEqual(self.dernier()["motif"], "Objectif atteint")
        self.assertGreater(self.dernier()["pnl"], .05)

    def test_vente_demandee_et_grille_refusee_avant(self):
        self.signal()
        dire = lambda t: (self.r.commander({"id": t + str(len(self.r.e["commandes"])), "t": self.x.now, "type": t}), self.r.e["commandes"][-1])[1]
        self.assertIn("ancienne règle", dire("grille_on")["texte"])
        self.assertTrue(dire("reste_vendre")["ok"])
        self.tour()
        self.assertIsNone(self.pos)
        self.assertFalse([o for o in self.x.ordres.values() if o["status"] == "new"])
        self.assertEqual(self.dernier()["motif"], "Vente demandée par toi")

    def test_duree_maximale(self):
        self.signal()
        self.x.now += 97 * H
        self.tour()
        self.assertIn("Durée maximale", self.dernier()["motif"])

    def test_panne_totale_garde_le_stop(self):
        self.signal()
        self.x.pannes.add("tout")
        self.r._surveiller()
        self.assertTrue(self.r.probleme)
        self.x.pannes.clear()
        self.assertEqual(self.x.ordres[self.pos["protection"]]["status"], "new")

    def test_stop_annule_a_la_main_est_repose(self):
        self.signal()
        ancien = self.pos["protection"]
        self.prive.annuler(ancien)
        self.tour()
        self.assertNotEqual(ancien, self.pos["protection"])
        self.assertEqual(self.x.ordres[self.pos["protection"]]["status"], "new")

    def test_vendue_ailleurs(self):
        self.signal()
        self.prive.annuler(self.pos["protection"])
        self.x.soldes["BTC"] = [D(0), D(0)]
        self.tour()
        self.assertTrue(self.dernier()["estime"])

    def test_achat_retrouve_apres_une_coupure(self):
        self.signal()
        etat = json.loads(next(s for s in self.sauves if json.loads(s)["reel"]["intention"]))
        self.prive.annuler(self.pos["protection"])
        self.r = self.robot(etat)
        self.r.lire_marche()
        self.tour()
        self.assertEqual(self.x.ordres[self.pos["protection"]]["status"], "new")
        self.assertEqual(len(self.achats()), 1)

    def test_ne_touche_pas_aux_autres_cryptos(self):
        self.x.soldes["BTC"] = [D("0.5"), D(0)]
        self.signal()
        self.r.urgence()
        self.tour()
        self.assertGreaterEqual(self.x.soldes["BTC"][0], D("0.5"))

    def test_mauvaise_cle(self):
        k = Ed25519PrivateKey.generate().private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode()
        self.prive = ComptePrive("k" * 64, k, self.url)
        self.r = self.robot()
        self.r.commander({"id": "a", "t": self.x.now, "type": "grille_on"})
        self.assertFalse(self.r.e["commandes"][-1]["ok"])


class Commandes(Base):
    def test_nouvelles_alertes_et_silence(self):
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
        pauses = []
        self.r.attendre = pauses.append
        self.r.e["heure_faite"] = 0
        self.r.lire_marche()
        self.r.analyser()
        self.assertEqual(pauses, [])
        self.assertEqual(self.achats(), [])  # l'analyse n'achète jamais rien
        self.assertIn("SUI-EUR", self.r.e["courbes"])
        self.assertEqual(self.r.e["decisions"]["NEAR-EUR"]["blocages"], ["Données périmées ou absentes"])

    def test_une_seule_fois(self):
        c = {"id": "z", "t": self.x.now, "type": "regler", "reglages": {"somme": 5}}
        self.r.commander(c)
        self.r.commander({**c, "reglages": {"somme": 9}})
        self.assertEqual(self.r.e["reglages"]["somme"], 5)
        self.assertEqual(self.r.grille.valeur(), 5)
        self.r.commander({"id": "vieux", "t": self.x.now - 3 * H, "type": "grille_on"})
        self.assertFalse(self.r.grille.e["actif"])
        self.assertIn("trop ancienne", self.r.e["commandes"][-1]["texte"])
        self.r.commander({"id": "x", "t": self.x.now, "type": "__init__"})
        self.assertFalse(self.r.e["commandes"][-1]["ok"])

    def test_graphes(self):
        g = self.r.graphes()
        self.assertEqual(g["BTC"]["h"][-1][0], self.x.now // H * H - H)
        self.assertGreater(len(g["BTC"]["h"]), 590)
        n = len(self.x.recus)
        self.assertEqual(self.r.graphes(lambda nom: g[nom])["BTC"], g["BTC"])
        self.assertTrue(.0001 < self.r.agitation["BTC"] < .1, self.r.agitation)
        self.assertEqual(set(self.r.vue()["agitation"]), {"BTC", "ETH"})
        self.assertIsNone(robot.agitation([1, 2, 3]))  # trop peu de prix : aucune durée affichée
        self.assertEqual(len(self.x.recus), n)

    def test_reglages_refuses(self):
        for n in ({"perte_totale": 0}, {"somme": "5"}, {"somme": True}, {"somme": 3}, {"cryptos": []}):
            with self.assertRaises(ValueError):
                self.r.regler(n)
        self.assertEqual(self.r.e["reglages"], robot.DEPART)

    def test_passage_complet_chiffre(self):
        self.x.soldes["EUR"][0] = D("10")
        self.x.b["SOL-EUR"] = marche(3100, 3, 60.)
        self.x.force["SOL-EUR"] = 60.0
        with tempfile.TemporaryDirectory() as d:
            e, s = Path(d) / "acti.enc", Path(d) / "site"
            aller = lambda **k: robot.principal(e, s, client=RevolutX(self.url, pause=0), prive=self.prive, mdp=k.pop("mdp", MDP),
                                                attendre=lambda s: None, horloge=lambda: self.x.now, **k)
            r = aller()
            self.assertEqual(r.probleme, "")
            h = r.vue()["marche"][0]["h"]
            self.assertEqual(len(h["c"]), 169)
            self.assertEqual(h["t"], self.x.now // H * H)
            self.assertNotIn(None, h["c"])
            brut = e.read_bytes() + (s / "donnees.json").read_bytes() + (s / "notif.json").read_bytes()
            self.assertNotIn(b"BTC-EUR", brut)
            coffre = robot.Coffre(MDP)
            cmd = robot.b64(coffre.fermer(json.dumps({"id": "1", "t": self.x.now, "type": "grille_on"}).encode(), b"acti-commande"))
            self.assertTrue(aller(commande=cmd).grille.e["actif"])
            faux = robot.b64(robot.Coffre("un autre mot de passe").fermer(b'{"id":"2","t":0,"type":"grille_off"}', b"acti-commande"))
            self.assertTrue(aller(commande=faux).grille.e["actif"])
            avant = e.read_bytes()
            self.assertIsNone(aller(mdp="mauvais mot de passe !"))
            self.assertEqual(e.read_bytes(), avant)
            ouvre = lambda: json.loads(robot.AESGCM(base64.b64decode(r.e["notif"]["cle"])).decrypt((w := base64.b64decode(json.loads((s / "notif.json").read_text())["w"]))[:12], w[12:], None))
            self.assertIsNone(ouvre()["auto"])
            cmd = robot.b64(coffre.fermer(json.dumps({"id": "3", "t": self.x.now, "type": "scalp_auto_on", "k": "SOL", "m": 15, "somme": 2}).encode(), b"acti-commande"))
            z = aller(commande=cmd)
            self.assertTrue(z.e["commandes"][-1]["ok"], z.e["commandes"][-1])
            self.assertEqual(ouvre()["auto"], {"k": "SOL", "n": "Solana", "m": 15})
            self.x.now += 20 * 60_000
            z = aller()  # relu depuis l'état chiffré : toujours allumé, et rien d'acheté sans nouveau BUY
            self.assertEqual((z.scalp.e["auto"]["n"], z.scalp.occupe(), z.vue()["scalp"]["auto"]["mise"]), (0, None, 2))
            z = aller(action="urgence")
            self.assertEqual((z.grille.e["actif"], z.scalp.e["auto"], ouvre()["auto"]), (False, None, None))
            n = json.loads((s / "notif.json").read_text())
            x = base64.b64decode(n["d"])
            cle = base64.b64decode(r.e["notif"]["cle"])
            self.assertIn("grille", robot.AESGCM(cle).decrypt(x[:12], x[12:], None).decode())
            w = base64.b64decode(n["w"])
            w = json.loads(robot.AESGCM(cle).decrypt(w[:12], w[12:], None))
            self.assertEqual((w["guet"], w["silence"]), ([], False))
            self.assertEqual((w["grand"]["pos"], w["grand"]["ordres"], w["grand"]["sc"]), (None, [], [0, 0, 0, 0]))
            sw = (s / "sw.js").read_text()  # l'appli gardée sur le téléphone : tous les fichiers, et une version
            self.assertNotIn("__", sw)
            for f in [x for x in (s / "js").rglob("*") if x.is_file()] + [s / "index.html"]:
                self.assertIn(json.dumps(str(f.relative_to(s))), sw)
            self.assertNotIn('"donnees.json"', sw)

    def test_passage_presse_ne_refait_pas_l_analyse(self):
        """Une commande venue de la page n'attend pas l'analyse de l'heure. Elle est faite au passage suivant."""
        self.r.passage()
        fait = self.r.e["heure_faite"]
        self.assertGreater(fait, 0)
        self.x.now += H
        self.r.passage(presse=True)
        self.assertEqual((self.r.e["heure_faite"], self.r.probleme), (fait, ""))
        self.r.passage()
        self.assertGreater(self.r.e["heure_faite"], fait)
        self.x.now += 6 * H  # trop vieux : on analyse quand même
        fait = self.r.e["heure_faite"]
        self.r.passage(presse=True)
        self.assertGreater(self.r.e["heure_faite"], fait)

    def test_resume_du_dimanche(self):
        self.x.now += (6 - time.gmtime(self.x.now / 1000).tm_wday) * S.JOUR
        self.x.now = self.x.now // S.JOUR * S.JOUR + 18 * H
        self.r.resumer()
        self.assertEqual(self.r.e["notif"]["liste"], [])  # grille éteinte : rien à raconter
        self.r.e["semaine"] = ""
        self.r.grille.allumer(5, self.x.now - 8 * S.JOUR, 100)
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
        self.assertFalse(dire("f", "objectif", montant=1))
        self.assertTrue(dire("g", "objectif", montant=6))
        self.r.grille.allumer(5, self.x.now, 100)
        self.r.grille.e["cases"]["BTC"]["cash"] = 4
        self.r.annoncer()
        self.r.annoncer()
        self.assertEqual(titres().count("🏆 Objectif atteint !"), 1)
        self.assertEqual(self.r.vue()["reel"]["btc0"]["partie"], self.r.grille.e["partie"])

    def test_bilan_du_soir_une_fois(self):
        self.x.now = self.x.now // S.JOUR * S.JOUR + 20 * H
        self.r.grille.allumer(5, self.x.now - 2 * S.JOUR, 100)
        self.r.annoncer()
        self.r.annoncer()
        self.assertEqual(sum(x["canal"] == "bilan" for x in self.r.e["notif"]["liste"]), 1)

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
        for k in ("buts", "alertes", "soldes", "mouvements", "soir", "grille", "donnees"):
            self.r.e.pop(k, None)
        self.r = self.robot(json.loads(json.dumps(self.r.e)))
        self.r.passage()
        self.assertEqual(self.r.probleme, "")
        json.dumps(self.r.vue(), allow_nan=False)

    def test_sans_cle(self):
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
