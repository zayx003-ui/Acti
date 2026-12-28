"""La grille en direct, contre un faux Revolut X qui tient de vrais comptes : euros, cryptos, ordres en attente."""
import json
import random
import unittest
from decimal import Decimal as D

import grille
import signaux
import labo_grille as L
import strategie as S
from revolutx import ErreurAPI
from test_robot import Base

J = S.JOUR


class Direct(Base):
    def setUp(self):
        super().setUp()
        self.x.soldes["EUR"][0] = D("10")
        self.r.regler({"somme": 5})
        self.n = {"BTC": 3, "ETH": 0}
        self.brancher()

    def brancher(self):
        g = self.r.grille
        g.decider = lambda now, lire: g.e.update(votes={k: {"jour": now // J, "n": n} for k, n in self.n.items()})
        return g

    @property
    def g(self):
        return self.r.grille

    def btc(self):
        return self.g.e["cases"]["BTC"]

    def dire(self, type_, **k):
        self.r.commander({"id": f"{type_}{self.x.now}{len(self.r.e['commandes'])}", "t": self.x.now, "type": type_, **k})
        return self.r.e["commandes"][-1]

    def allumer(self):
        c = self.dire("grille_on")
        self.assertTrue(c["ok"], c)
        self.a_part = self.total() - self.g.valeur()  # ce que la grille ne doit jamais toucher

    def tour(self, minutes=30):
        self.x.now += minutes * 60_000
        self.r.lire_prix()
        self.r.probleme = ""
        self.r.faire_grille()

    def actifs(self, sens=None):
        return [o for o in self.x.ordres.values() if o["status"] == "new" and (not sens or o["side"] == sens)]

    def total(self):
        """Ce que le compte vaut vraiment chez Revolut X, vendu au prix du moment."""
        v = sum(self.x.soldes["EUR"])
        for k in ("BTC", "ETH"):
            v += sum(self.x.soldes.get(k, [D(0), D(0)])) * self.x.px(f"{k}-EUR") * D("0.9998") * (1 - D("0.0009"))
        return float(v)

    def accord(self, delta=.002):  # au plus un grain (0,0005 €) par ouverture
        self.assertAlmostEqual(self.g.valeur() + self.a_part, self.total(), delta=delta)

    # ---------------------------------------------------------------- allumer
    def test_eteinte_tant_que_la_personne_ne_l_allume_pas(self):
        self.r.passage()
        self.assertEqual((self.r.probleme, self.achats(), self.g.e["actif"]), ("", [], False))
        self.assertTrue(self.g.oui("BTC"))  # le vote dit oui, mais rien n'est acheté

    def test_ancien_reel_allume_ne_devient_pas_une_grille_allumee(self):
        """L'accord donné pour l'ancienne règle ne vaut pas pour la grille."""
        e = json.loads(json.dumps(self.r.e))
        del e["grille"]
        e["reel"].update(actif=True, expire=self.x.now + 50 * J)
        e.update(sim={"x": 1}, lent={}, main={}, memoire=[], somme_sim=1000, buts={"sim": {"montant": 9, "t": None}, "reel": {"montant": 9, "t": None}})
        e["reglages"].update(stop=2, profil="equilibre", trades_jour=2, preuve=False)
        self.r = self.robot(e)
        self.r.lire_marche()
        self.brancher()
        self.r.passage()
        self.assertEqual((self.g.e["actif"], self.r.e["reel"]["actif"], self.achats()), (False, False, []))
        self.assertIn("remplace", self.r.e["notif"]["liste"][0]["titre"])
        self.assertFalse({"sim", "lent", "main", "memoire", "somme_sim"} & set(self.r.e))
        self.assertEqual(set(self.r.e["reglages"]), {"somme", "perte_totale", "cryptos", "grille", "rythme"})
        self.assertEqual(list(self.r.e["buts"]), ["reel"])
        self.assertNotIn("simul", json.dumps(self.r.vue(), ensure_ascii=False).lower())
        self.assertEqual(self.g.e["votes"], {k: {"jour": self.x.now // J, "n": n} for k, n in self.n.items()})

    def test_refus_d_allumer(self):
        self.r.e["reglages"]["somme"] = 2  # somme gardée de l'ancienne version
        self.assertIn("au moins 3,7", self.dire("grille_on")["texte"])
        self.r.regler({"somme": 11})
        self.assertIn("Pas possible", self.dire("grille_on")["texte"])
        self.r.regler({"somme": 5})
        self.r.prive = None
        self.assertIn("clé", self.dire("grille_on")["texte"])
        for t in ("reel_on", "sim_on", "main_achat"):  # boutons des anciennes pages
            self.assertFalse(self.dire(t)["ok"])
        self.assertFalse(self.dire("grille_prolonger")["ok"])
        self.assertEqual((self.g.e["actif"], self.achats()), (False, []))

    def test_vote_non_elle_attend(self):
        self.n["BTC"] = 1
        self.allumer()
        self.tour()
        self.assertEqual((self.achats(), self.g.valeur(), self.r.probleme), ([], 5, ""))
        self.n["BTC"] = 2
        self.tour()
        self.assertEqual(len(self.actifs()), 18)

    # ---------------------------------------------------------------- ouvrir
    def test_ouverture(self):
        self.allumer()
        self.tour()
        c = self.btc()
        self.assertEqual((len(self.actifs("buy")), len(self.actifs("sell")), self.r.probleme), (9, 9, ""))
        self.assertEqual({tuple(o["execution_instructions"]) for o in self.actifs()}, {("post_only",)})  # 0 % de frais
        prix = sorted(float(o["price"]) for o in self.actifs())
        for a, b in zip(prix, [*c["niv"][:9], *c["niv"][10:]]):
            self.assertAlmostEqual(a / b, 1, places=5)
        self.assertAlmostEqual(c["niv"][-1] / c["niv"][9], 1.04 ** 9, places=9)
        self.assertLessEqual(float(sum(D(o["quantity"]) * D(o["price"]) for o in self.actifs("buy"))), c["cash"])
        self.assertGreater(self.g.valeur(), 4.99)
        self.accord()
        self.tour()
        self.assertEqual(len(self.x.ordres), 19)  # rien de plus au passage suivant
        self.assertEqual([n["titre"] for n in self.r.e["notif"]["liste"]].count("🚀 Bitcoin : la grille est ouverte"), 1)
        json.dumps(self.r.vue(), allow_nan=False)

    def test_les_deux_cryptos(self):
        self.n["ETH"] = 3
        self.allumer()
        self.tour()
        self.assertEqual(len(self.actifs()), 36)
        self.accord()

    def test_marche_anormal_elle_attend(self):
        self.allumer()
        self.x.ecart = 1.02
        self.tour()
        self.assertEqual(self.achats(), [])
        self.assertIn("marché mondial", self.btc()["attend"])
        self.x.ecart = 1
        self.tour()
        self.assertEqual(len(self.actifs()), 18)

    def test_jamais_plus_que_la_somme(self):
        self.allumer()
        self.tour()
        niv = self.btc()["niv"]
        self.x.bouger("BTC-EUR", niv[0] * .97)  # tout est acheté, le stop du bas n'est pas atteint
        self.tour()
        self.assertEqual(sum(x["q"] > 0 for x in self.btc()["et"]), 18)
        self.assertGreaterEqual(float(sum(self.x.soldes["EUR"])), 7.49)  # 5 € jamais confiés + 2,50 € de l'Ether qui attend

    def test_minimum_en_crypto(self):
        """Revolut X fixe aussi un minimum en crypto : s'il est plus grand, la somme minimum suit, et rien n'est ouvert en dessous."""
        self.r.lire_marche()
        self.r.grille.prix_du_moment(self.r.prix)
        self.assertAlmostEqual(self.g.minimum(self.r.infos), 3.708, delta=.05)
        self.r.infos["BTC-EUR"]["min"] = .00001
        self.assertGreater(self.g.minimum(self.r.infos), 15)
        self.assertIn("Il faut au moins", self.dire("grille_on")["texte"])
        self.r.infos["BTC-EUR"]["min"] = 1e-8
        self.allumer()
        self.r.infos["BTC-EUR"]["min"] = .00001
        self.tour()
        self.assertEqual(self.achats(), [])
        self.assertIn("Somme trop petite", self.btc()["attend"])

    def test_plafond_dans_le_courtier(self):
        with self.assertRaises(ErreurAPI):
            self.g.c.acheter("x", "BTC-EUR", D(1), D(60), {"now": 0})
        with self.assertRaises(ValueError):
            self.r.regler({"somme": 51})

    # ---------------------------------------------------------------- étages
    def test_achat_puis_vente_un_etage_plus_haut(self):
        self.allumer()
        self.tour()
        c = self.btc()
        self.x.bouger("BTC-EUR", c["niv"][8] * .999)
        self.tour()
        self.assertTrue(c["et"][8]["q"])
        o = self.x.ordres[c["et"][8]["ordre"]["id"]]
        self.assertEqual(o["side"], "sell")
        self.assertAlmostEqual(float(o["price"]) / c["niv"][9], 1, places=5)
        self.accord()
        self.x.bouger("BTC-EUR", c["niv"][9] * 1.001)
        self.tour()
        t = self.g.e["trades"][-1]
        self.assertEqual((t["motif"], t["frais"]), ("Étage vendu", 0))
        self.assertAlmostEqual(t["pnl"] / t["paye"], .04, places=3)
        self.assertEqual(self.x.ordres[c["et"][8]["ordre"]["id"]]["side"], "buy")  # l'étage attend de nouveau
        self.assertEqual(len(self.actifs()), 18)
        self.accord()
        n = self.r.e["notif"]["liste"][-1]
        self.assertEqual((n["titre"], n["genre"]), ("💰 Bitcoin : 1 vente", "gain"))
        self.assertEqual([m[2] for m in self.r.vue()["grille"]["mvts"]], ["vente", "achat", "achat"])

    def test_ordre_annule_a_la_main_est_remis(self):
        self.allumer()
        self.tour()
        self.prive.annuler(self.btc()["et"][3]["ordre"]["id"])
        self.tour()
        self.assertEqual(len(self.actifs()), 18)
        self.accord()

    def test_sortie_par_le_haut_puis_nouvelle_grille(self):
        self.allumer()
        self.tour()
        haut = self.btc()["niv"][-1]
        self.x.bouger("BTC-EUR", haut * 1.01)
        self.tour()
        self.assertEqual(len(self.actifs()), 18)
        self.assertAlmostEqual(self.btc()["niv"][9] / (haut * 1.01), 1, places=3)
        self.assertGreater(self.g.valeur(), 5.2)
        self.accord()

    def test_sortie_par_le_bas_tout_est_vendu(self):
        self.r.regler({"perte_totale": 60})
        self.allumer()
        self.tour()
        bas = self.btc()["niv"][0]
        self.x.bouger("BTC-EUR", bas * .95)
        self.tour()
        self.assertEqual(self.g.e["trades"][-1]["motif"], "Prix sorti par le bas")
        self.assertAlmostEqual(self.btc()["niv"][9] / (bas * .95), 1, places=3)
        self.accord()

    # ---------------------------------------------------------------- fermer
    def test_vote_non_tout_est_vendu(self):
        self.allumer()
        self.tour()
        self.x.bouger("BTC-EUR", self.btc()["niv"][7] * .999)
        self.tour()
        self.n["BTC"] = 1
        self.tour()
        self.assertEqual((self.actifs(), self.btc()["etat"], self.g.e["actif"]), ([], "repos", True))
        self.assertLess(float(sum(self.x.soldes["BTC"])), 1e-6)
        self.assertAlmostEqual(float(sum(self.x.soldes["EUR"])), 5 + self.g.valeur(), places=3)
        self.assertIn("Le vote dit non", self.r.e["notif"]["liste"][-1]["texte"])

    def test_arret_par_la_personne(self):
        self.x.soldes["BTC"] = [D("0.5"), D(0)]  # sa propre crypto
        self.allumer()
        self.tour()
        self.assertTrue(self.dire("grille_off")["ok"])
        self.tour()
        self.assertEqual((self.actifs(), self.g.e["actif"], self.g.occupee()), ([], False, []))
        self.assertGreaterEqual(self.x.soldes["BTC"][0], D("0.5"))
        self.assertLess(self.x.soldes["BTC"][0], D("0.500001"))
        self.tour()
        self.assertEqual(self.actifs(), [])
        self.x.now += J
        self.allumer()  # et elle peut repartir
        self.assertEqual((self.g.e["partie"], self.g.valeur()), (3, 5))
        self.assertTrue(self.g.e["trades"])

    def test_urgence_et_perte_totale(self):
        self.allumer()
        self.tour()
        self.r.urgence()
        self.tour()
        self.assertEqual((self.actifs(), self.g.e["actif"]), ([], False))
        self.x.now += J
        self.r.regler({"perte_totale": 10})
        self.allumer()
        self.tour()
        self.x.bouger("BTC-EUR", self.btc()["niv"][0] * 1.001)
        self.tour()
        self.assertFalse(self.g.e["actif"])
        self.assertIn("Perte totale", self.g.e["raison"])
        self.assertEqual((self.actifs(), self.g.occupee()), ([], []))  # vendu dans le même passage
        self.assertTrue(self.r.e["notif"]["liste"][-1]["urgent"])

    def test_extinction_rappel_prolongation(self):
        self.allumer()
        self.tour()
        self.g.e["expire"] = self.x.now + 4 * J
        self.tour()
        self.tour()
        self.assertEqual(sum("5 jours" in n["titre"] for n in self.r.e["notif"]["liste"]), 1)
        self.assertTrue(self.dire("grille_prolonger")["ok"])
        self.assertEqual(self.g.e["expire"], self.x.now + 100 * J)
        self.g.e["expire"] = self.x.now
        self.tour()
        self.assertEqual((self.g.e["actif"], self.actifs()), (False, []))

    def test_vendue_ailleurs(self):
        self.allumer()
        self.tour()
        for o in self.actifs("sell"):
            self.prive.annuler(o["id"])
        self.x.soldes["BTC"] = [D(0), D(0)]
        self.n["BTC"] = 0
        self.tour()
        self.assertFalse(self.g.e["actif"])
        self.assertTrue(self.g.e["trades"][-1]["estime"])
        self.assertEqual(self.actifs(), [])

    # ---------------------------------------------------------------- pannes
    def test_reponse_perdue_au_depart(self):
        self.allumer()
        self.x.pannes.add("reponse_perdue")
        self.tour()
        self.assertEqual(len(self.actifs()), 18)
        self.accord()

    def test_arret_brutal_puis_reprise(self):
        """Le programme meurt après l'achat de départ, ou au milieu des ordres : la suite retrouve tout, sans rien doubler."""
        self.allumer()
        vrai, n = self.prive.placer, [0]
        for mort in (1, 5, 12):
            def placer(*a, mort=mort):
                n[0] += 1
                r = vrai(*a)
                if n[0] == mort:
                    raise KeyboardInterrupt
                return r
            n[0], self.prive.placer = 0, placer
            with self.assertRaises(KeyboardInterrupt):
                self.tour()
            self.prive.placer = vrai
            self.r = self.robot(json.loads(self.sauves[-1]))
            self.r.lire_marche()
            self.brancher()
            self.tour()
            self.assertEqual((len(self.actifs("buy")), len(self.actifs("sell"))), (9, 9), mort)
            self.accord()
            self.assertEqual(len([o for o in self.x.ordres.values() if o["type"] == "limit" and o["time_in_force"] == "ioc"]), 1 + (1, 5, 12).index(mort))
            self.dire("grille_off")
            self.tour()
            self.assertEqual((self.actifs(), self.g.occupee()), ([], []))
            self.x.now += J
            self.allumer()

    def test_sauvegarde_impossible_aucun_ordre(self):
        self.allumer()

        def echec():
            raise OSError
        bon, self.g.enregistrer = self.g.enregistrer, echec
        self.tour()
        self.assertEqual((self.achats(), self.btc()["etat"]), ([], "repos"))
        self.assertIn("Sauvegarde", self.r.probleme)
        self.g.enregistrer = bon
        self.tour()
        self.assertEqual(len(self.actifs()), 18)

    def test_euros_retires_pendant_la_grille(self):
        """La personne retire ses euros libres : l'achat refusé est signalé, le reste continue."""
        self.allumer()
        self.tour()
        c = self.btc()
        self.x.bouger("BTC-EUR", c["niv"][10] * 1.001)  # une vente
        self.x.soldes["EUR"][0] = D(0)
        self.tour()
        self.assertIn("refusé", self.r.probleme)
        self.assertEqual(len(self.actifs()), 17)
        self.x.soldes["EUR"][0] = D(5)
        self.tour()
        self.assertEqual((len(self.actifs()), self.r.probleme), (18, ""))

    def test_panne_totale_les_ordres_restent(self):
        self.allumer()
        self.tour()
        self.x.pannes.add("tout")
        with self.assertRaises(ErreurAPI):
            self.tour()
        self.x.pannes.clear()
        self.tour()
        self.assertEqual((len(self.actifs()), len(self.x.ordres)), (18, 19))

    def test_sans_cle_on_previent(self):
        self.allumer()
        self.tour()
        self.r = self.robot(json.loads(json.dumps(self.r.e)), prive=False)
        self.r.lire_marche()
        self.brancher()
        self.tour()
        self.assertIn("lé Revolut X absente", self.r.probleme)

    def test_pannes_au_hasard_les_comptes_restent_justes(self):
        """Réseau qui casse, réponses perdues, programme tué, prix qui bouge : aucun euro ne se perd ni ne se double."""
        for graine in range(4):
            r = random.Random(graine)
            self.x.ordres.clear()
            self.x.soldes = {"EUR": [D("10"), D(0)]}
            self.x.now += J
            self.x.hasard = None
            if self.g.e["actif"]:
                self.g.e["cases"] = {k: grille._case(2.5) for k in grille.CRYPTOS}
                self.g.arreter("suite")
            self.n = {"BTC": 3, "ETH": 3}
            self.r.regler({"perte_totale": 60})
            self.allumer()
            p = {k: float(self.x.px(k)) for k in ("BTC-EUR", "ETH-EUR")}
            for i in range(60):
                self.x.hasard = (lambda: r.random() < .06) if i < 55 else None
                for k in p:
                    p[k] *= 1 + r.gauss(0, .025)
                    self.x.bouger(k, p[k])
                if r.random() < .1:
                    self.n[r.choice(["BTC", "ETH"])] = r.choice([0, 3])
                if r.random() < .1:  # tué : on repart de la dernière sauvegarde
                    self.r = self.robot(json.loads(self.sauves[-1]))
                    self.r.lire_marche()
                    self.brancher()
                self.tour()
                if r.random() < .8:
                    self.sauves.append(json.dumps(self.r.e))
            self.assertEqual(self.r.probleme, "", graine)
            self.accord(.006)
            attendus = 18 * sum(c["etat"] == "marche" for c in self.g.e["cases"].values())
            self.assertEqual(len(self.actifs()), attendus, graine)
            self.n = {"BTC": 0, "ETH": 0}
            self.tour()
            self.tour()
            self.assertEqual(self.actifs(), [])
            self.accord(.006)

    # ---------------------------------------------------------------- choisir ses cryptos
    def test_trois_cryptos(self):
        self.x.b["XRP-EUR"] = [[z[0], *[y / 20000 for y in z[1:5]], z[5]] for z in self.x.b["BTC-EUR"]]
        avant = dict(grille.POSSIBLES), dict(grille.NOMS)
        self.addCleanup(lambda: (grille.POSSIBLES.clear(), grille.POSSIBLES.update(avant[0]), grille.NOMS.update(avant[1])))
        grille.POSSIBLES["XRP"] = grille.NOMS["XRP"] = "XRP"
        self.r.lire_marche()
        self.assertTrue(self.dire("regler", reglages={"grille": ["BTC", "ETH", "XRP", "PEPE", "DOGE"], "somme": 9})["ok"])
        self.assertEqual(self.r.e["reglages"]["grille"], ["BTC", "ETH", "XRP"])
        self.assertEqual({k: c["cash"] for k, c in self.g.e["cases"].items()}, {"BTC": 3, "ETH": 3, "XRP": 3})
        self.assertAlmostEqual(self.g.minimum(self.r.infos), 5.56, delta=.05)
        self.n = {"BTC": 3, "ETH": 3, "XRP": 2}
        self.allumer()
        self.tour()
        self.assertEqual((len(self.actifs()), self.r.probleme), (54, ""))
        self.assertFalse(self.dire("regler", reglages={"grille": ["BTC"]})["ok"])  # pas pendant qu'elle joue
        self.dire("grille_off")
        self.tour()
        v = self.g.valeur()
        self.assertTrue(self.dire("regler", reglages={"grille": ["ETH"]})["ok"])
        self.assertAlmostEqual(self.g.valeur(), v)  # le résultat de la partie finie reste affiché
        self.assertFalse(self.dire("regler", reglages={"grille": []})["ok"])
        self.r = self.robot(json.loads(json.dumps(self.r.e)))
        self.assertEqual(list(self.g.e["cases"]), ["ETH"])

    def test_guet_pour_le_telephone(self):
        self.assertEqual(self.g.guet(), [])
        self.allumer()
        self.tour()
        p, (g,) = self.r.prix["BTC-EUR"]["bid"], self.g.guet()  # le vote d'Ether dit non : rien à surveiller pour lui
        self.assertEqual((g["k"], g["n"], len(g["o"])), ("BTC", "Bitcoin", 18))
        self.assertTrue(all(x > p if s == "v" else x < p for s, x in g["o"]))
        self.assertEqual(sorted(x for _, x in g["o"]), sorted(float(o["price"]) for o in self.actifs()))
        self.assertAlmostEqual(g["d"] / p, 1, delta=.002)
        self.assertAlmostEqual(g["e"] + g["q"] * p * (1 - self.g.taker / 100) + self.g.e["cases"]["ETH"]["cash"], self.g.valeur(), places=6)

    def test_toute_la_somme_engagee_et_frais_reserves(self):
        """27/12/2026, en vrai : 5 € pile sur Revolut X, le Bitcoin s'ouvre, puis il manque un centime à l'Ether à chaque passage."""
        self.x.reserve, self.x.soldes["EUR"][0], self.n = D("0.008"), D("5"), {"BTC": 3, "ETH": 3}
        self.brancher()
        self.allumer()
        self.tour()
        self.assertEqual((self.r.probleme, len(self.actifs()), [c["etat"] for c in self.g.e["cases"].values()]), ("", 36, ["marche"] * 2))
        self.assertGreaterEqual(self.x.soldes["EUR"][0], 0)
        self.accord()
        for f in (.9, 1.05, .8, 1.2):  # aller-retours : jamais de solde insuffisant
            for p in ("BTC-EUR", "ETH-EUR"):
                self.x.bouger(p, float(self.x.px(p)) * f)
            self.tour()
            self.tour()
            self.assertEqual(self.r.probleme, "")
        self.dire("grille_off")
        self.tour()
        self.assertEqual(self.actifs(), [])
        self.accord(.006)

    # ---------------------------------------------------------------- commencer sans attendre le vote
    def elan(self, btc=40, eth=10):
        self.n = {"BTC": 0, "ETH": 1}
        g, chute = self.r.grille, {"BTC": btc, "ETH": eth}
        g.decider = lambda now, lire: g.e.update(votes={k: {"jour": now // J, "n": n, "chute": chute[k]} for k, n in self.n.items()})
        self.assertTrue(self.dire("grille_on", elan=True)["ok"])
        self.a_part = self.total() - self.g.valeur()
        self.tour()

    def test_sans_attendre_seulement_apres_une_grosse_chute(self):
        self.elan()
        self.assertEqual((self.r.probleme, self.btc()["etat"], self.btc()["elan"], self.g.e["cases"]["ETH"]["etat"], self.g.e["cases"]["ETH"]["elan"]), ("", "marche", 2, "repos", 1))
        self.accord()
        self.r = self.robot(json.loads(json.dumps(self.r.e)))
        self.assertEqual(self.r.vue()["grille"]["cases"]["BTC"]["elan"], 2)

    def test_sans_attendre_sortie_par_le_bas_on_n_insiste_pas(self):
        self.elan()
        self.x.bouger("BTC-EUR", self.btc()["niv"][0] * .95)
        self.tour()
        self.tour()
        self.assertEqual((self.btc()["etat"], self.btc()["elan"], self.btc()["motif"]), ("repos", 0, "Prix sorti par le bas"))
        self.assertEqual(self.actifs(), [])
        self.dire("grille_elan")
        self.assertEqual(self.btc()["elan"], 0)
        self.n["BTC"] = 2  # le vote dit oui : elle repart normalement
        self.tour()
        self.assertEqual(self.btc()["etat"], "marche")

    def test_sans_attendre_puis_le_vote_reprend_la_main(self):
        self.elan()
        self.n["BTC"] = 3
        self.tour()
        self.assertEqual((self.btc()["etat"], self.btc()["elan"]), ("marche", 0))
        self.n["BTC"] = 1
        self.tour()
        self.assertEqual((self.btc()["etat"], self.btc()["motif"]), ("repos", "Le vote dit non"))
        self.tour()
        self.assertEqual(self.btc()["etat"], "repos")

    def test_sans_attendre_grille_deja_allumee_et_refus(self):
        self.assertFalse(self.dire("grille_elan")["ok"])  # éteinte
        self.r.regler({"somme": 5, "rythme": "actif"})
        self.assertFalse(self.dire("grille_on", elan=True)["ok"])  # rythme calme seulement
        self.assertFalse(self.g.e["actif"])
        self.r.regler({"rythme": "calme"})
        self.n = {"BTC": 0, "ETH": 0}
        self.brancher()
        self.allumer()
        self.tour()
        self.assertEqual(self.achats(), [])  # sans le bouton, elle attend comme avant
        g = self.g
        g.decider = lambda now, lire: g.e.update(votes={k: {"jour": now // J, "n": 0, "chute": 35} for k in ("BTC", "ETH")})
        self.assertTrue(self.dire("grille_elan")["ok"])
        self.tour()
        self.assertEqual([c["etat"] for c in g.e["cases"].values()], ["marche", "marche"])
        self.assertFalse(self.dire("grille_elan")["ok"])  # déjà lancée

    # ---------------------------------------------------------------- plus de trades par jour
    def test_rythme_actif(self):
        self.assertFalse(self.dire("regler", reglages={"rythme": "vif"})["ok"])  # réservé à l'argent virtuel
        self.assertTrue(self.dire("regler", reglages={"rythme": "actif", "grille": ["BTC"], "somme": 10})["ok"])
        self.assertAlmostEqual(self.g.minimum(self.r.infos), 2.07, delta=.05)
        self.allumer()
        p = self.r.prix["BTC-EUR"]["bid"]
        self.tour()
        c = self.g.e["cases"]["BTC"]
        self.assertEqual((len(c["et"]), len(self.actifs()), self.r.probleme), (20, 20, ""))
        self.assertAlmostEqual(c["niv"][11] / c["niv"][10], 1.02)
        self.assertFalse(self.dire("regler", reglages={"rythme": "calme"})["ok"])  # pas pendant qu'elle joue
        self.x.bouger("BTC-EUR", p * 1.03)
        self.tour(2)
        self.assertEqual(sum(m[2] == "vente" for m in self.g.e["mvts"]), 1)
        self.r = self.robot(json.loads(json.dumps(self.r.e)))
        self.r.lire_marche()
        self.brancher()
        self.assertEqual((self.g.n, self.g.pas), (10, .02))
        self.x.bouger("BTC-EUR", p * .77)  # sortie par le bas : sous 20 % environ, tout est vendu
        self.tour()
        self.assertIn("Prix sorti par le bas", json.dumps(self.r.e["grille"], ensure_ascii=False))
        v = json.loads(json.dumps(self.r.vue(), allow_nan=False))["grille"]
        self.assertEqual((v["rythme"], v["n"], round(v["pas"]), sorted(v["rythmes"])), ("actif", 10, 2, ["actif", "calme"]))

    # ---------------------------------------------------------------- argent virtuel
    def test_pepe_virtuel_ne_touche_jamais_au_vrai_compte(self):
        now, r = self.x.now // signaux.PAS * signaux.PAS, random.Random(4)
        b, p = [], 4e-6
        for i in range(2600):
            o = p
            q = [p := p * (1 + r.gauss(0, .003)) for _ in range(5)]
            b.append([now + (i - 1500) * signaux.PAS, o, max(o, *q), min(o, *q), p, 1.0])
        lire, self.r.client.bougies = self.r.client.bougies, lambda k, a, z, m=60: [x for x in b if a <= x[0] and x[0] + signaux.PAS <= z] if (k, m) == ("PEPE-EUR", 15) else lire(k, a, z, m)
        self.r.prix["PEPE-EUR"] = {"bid": 4e-6 * .9995, "ask": 4e-6 * 1.0005}
        self.assertEqual((self.r.e["essai"]["genre"], self.r.e["essai"]["cash"]), ("signaux", 100))
        self.assertFalse(self.dire("essai_levier", levier=50)["ok"])
        self.assertTrue(self.dire("essai_levier", levier=10)["ok"])
        for i in range(500):
            self.x.now += 2 * signaux.PAS
            self.r.faire_essai()
        e = self.r.e["essai"]
        self.assertEqual(self.r.e["erreurs"], {})
        self.assertGreater(len(e["trades"]), 3)
        self.assertTrue(all(t["levier"] == 10 for t in e["trades"]))
        self.assertAlmostEqual(e["cash"], 100 + sum(t["pnl"] for t in e["trades"]) - (e["pos"] or {"frais": 0})["frais"], places=6)
        self.assertEqual((self.achats(), self.x.ordres, self.r.e["notif"]["liste"], self.g.e["mvts"]), ([], {}, [], []))
        v = json.loads(json.dumps(self.r.vue(), allow_nan=False))["essai"]
        self.assertEqual((v["crypto"], v["somme"], v["levier"], len(v["bou"])), ("PEPE", 100, 10, 64))
        self.assertTrue(self.dire("essai_neuf")["ok"])
        self.assertEqual((self.r.e["essai"]["cash"], self.r.e["essai"]["trades"], self.r.e["essai"]["levier"]), (100, [], 10))
        self.r.client.bougies = None
        self.r.faire_essai()  # une panne ici ne casse rien
        self.assertEqual(self.r.probleme, "")

    def test_signaux_stop_but_et_levier(self):
        plat = lambda i, h, l: [i * signaux.PAS, 100, h, l, 100]
        for sens, haut, bas, levier, raison, gain in ((1, 107, 100, 5, "But", 6), (1, 100, 96, 5, "Stop", -3), (-1, 104, 100, 5, "Stop", -3), (-1, 100, 93, 5, "But", 6), (1, 100, 94, 40, "Coupé par le levier", -2.375), (1, 107, 96, 5, "Stop", -3)):
            e = signaux.neuf(100, 0, levier)
            signaux.ouvrir(e, sens, 100, 100 - 3 * sens, 100 + 6 * sens, 0)
            signaux.avancer(e, [plat(0, haut, bas)])
            t, n = e["trades"][0], 20 * levier
            self.assertEqual(t["raison"], raison)
            self.assertAlmostEqual(t["pnl"], n * gain / 100 - 2 * n * signaux.FRAIS, delta=.02 * levier / 5)
        e = signaux.neuf(100, 0, 20)
        signaux.ouvrir(e, 1, 100, 97, 106, 0)
        self.assertEqual(signaux.pnl(e["pos"], 1, 0), -20)  # jamais plus que la mise

    def test_signal_ne_lit_pas_l_avenir(self):
        r, b, p = random.Random(8), [], 100.0
        for i in range(3000):
            o = p
            q = [p := p * (1 + r.gauss(0, .003)) for _ in range(5)]
            b.append([i * signaux.PAS, o, max(o, *q), min(o, *q), p])
        tout = signaux.analyser(b)
        self.assertGreater(sum(x["signal"] for x in tout), 2)
        for n in (300, 1555, 2801):
            self.assertEqual(signaux.analyser(b[:n]), tout[:n])

    # ---------------------------------------------------------------- mêmes règles que le Labo
    def test_meme_resultat_que_le_labo(self):
        """Même suite de prix, heure par heure : la grille en direct et celle du Labo finissent au même endroit."""
        for graine in (1, 2, 3):
            r = random.Random(graine)
            self.x.ordres.clear()
            self.x.soldes = {"EUR": [D("100"), D(0)]}
            self.x.now += J
            self.g.e.update(actif=False, cases={"BTC": grille._case(50)})
            self.r.regler({"somme": 50, "perte_totale": 60, "grille": ["BTC"]})
            p = 40000.0
            self.x.force["BTC-EUR"] = p
            self.allumer()
            self.tour()
            labo = L.Grille(.35, .04, "stop", .0002)
            labo.ouvrir(p)
            for _ in range(400):
                o, p = p, p * (1 + r.gauss(0, .018))
                labo.bougie(o, max(o, p), min(o, p), p)
                self.x.bouger("BTC-EUR", p)
                self.tour(1)
            ecart = self.g.valeur() / 50 - labo.valeur(p)  # en direct, une sortie par le bas se voit au passage suivant : un peu moins bien que le Labo, jamais mieux
            self.assertTrue(-.015 < ecart < .004, (graine, ecart))
            self.assertGreater(labo.ordres, 40)


class Vote(unittest.TestCase):
    @staticmethod
    def jours(n, f, fin=20000):
        return [[(fin - n + i) * J, f(i), f(i), f(i), f(i), 1.0] for i in range(n)]

    def test_detail_et_nombre(self):
        v = grille.voter(self.jours(300, lambda i: 100 + i))
        self.assertEqual((v["n"], [m[2] for m in v["moyennes"]], v["prix"]), (3, [True] * 3, 399))
        v = grille.voter(self.jours(300, lambda i: 400 - i))
        self.assertEqual(v["n"], 0)
        self.assertAlmostEqual(v["chute"], 100 * (1 - 101 / 160))  # sous le plus haut des 60 derniers jours
        v = grille.voter(self.jours(300, lambda i: 100 + i if i < 270 else 330 - (i - 270) / 2))
        self.assertEqual((v["n"], [m[2] for m in v["moyennes"]]), (1, [False, False, True]))

    def test_jours_manquants_pas_de_vote(self):
        b = self.jours(300, lambda i: 100 + i)
        self.assertTrue(grille.complete(b, 20000))
        self.assertFalse(grille.complete(b, 20001))  # il manque hier
        self.assertFalse(grille.complete(b[:100] + b[101:], 20000))
        self.assertFalse(grille.complete(b[-200:], 20000))
        self.assertFalse(grille.complete([], 20000))
        g = grille.Grille(grille.neuve(5, 0), {"perte_totale": 25}, None, lambda *a: None, lambda *a, **k: None, lambda: None)
        g.decider(20000 * J, lambda k: b if k == "BTC" else b[1:-1])
        self.assertEqual((list(g.e["votes"]), g.oui("BTC"), g.oui("ETH")), (["BTC"], True, False))  # l'une attend, l'autre continue
        g.decider(20000 * J, lambda k: b)
        self.assertTrue(g.oui("BTC") and g.oui("ETH"))
        vieux = {**grille.neuve(5, 0), "votes": {"jour": 20000, "BTC": {"n": 3}}}  # état de la toute première version
        self.assertEqual(grille.Grille(vieux, {"perte_totale": 25}, None, None, None, None).e["votes"], {})


if __name__ == "__main__":
    unittest.main()
