"""Le bot en direct : vrais prix Revolut X, argent VIRTUEL uniquement.

Ce programme ne contient aucun code capable d'envoyer un ordre réel.
"""
import json
import sqlite3
import threading
import time
import uuid

import backtest as B
import strategie as S
from revolutx import ErreurAPI

HEURE, JOUR = S.HEURE, S.JOUR
UNIVERS = ["BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "DOGE", "LINK", "AVAX", "LTC", "DOT"]
HISTORIQUE = 120 * JOUR
SCHEMA = """
CREATE TABLE IF NOT EXISTS bougies(paire TEXT, t INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL, PRIMARY KEY(paire,t));
CREATE TABLE IF NOT EXISTS etat(cle TEXT PRIMARY KEY, valeur TEXT);
CREATE TABLE IF NOT EXISTS trades(id TEXT PRIMARY KEY, entree INTEGER, sortie INTEGER, pnl REAL, detail TEXT);
CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY, t INTEGER, paire TEXT, decision TEXT, score INTEGER, detail TEXT);
CREATE TABLE IF NOT EXISTS journal(n INTEGER PRIMARY KEY AUTOINCREMENT, t INTEGER, niveau TEXT, texte TEXT);
CREATE TABLE IF NOT EXISTS capital(t INTEGER PRIMARY KEY, v REAL);
"""


class Moteur:
    def __init__(self, client, base="acti.db", capital=1000.0, devise="EUR", horloge=None):
        self.client, self.devise = client, devise
        self._horloge = horloge or (lambda: time.time() * 1000)
        self.decalage = 0.0
        self.v = threading.RLock()
        self.db = sqlite3.connect(base, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.cfg = {**S.DEFAUT, **self._lire("cfg", {})}
        self.compte = self._lire("compte", None) or {
            "depart": capital, "cash": capital, "position": None, "plus_haut": capital,
            "mode": "actif", "raison": "", "vu": 0, "creation": self.maintenant()}
        self.paires, self.prix, self.derniers, self.series = {}, {}, {}, {}
        self.decisions = {}
        self.absentes = []
        self.prix_recus = 0          # heure du dernier prix valide
        self.heure_faite = self._lire("heure_faite", 0)
        self.reessai = 0
        self.erreur, self.etape = "", "Démarrage"
        self.test = {"etat": "vide"}
        self.stop = threading.Event()
        self.retard_max = 15 * 60_000     # au-delà, un signal est trop vieux pour acheter
        self.coupure_normale = 0          # pauses plus courtes : pas d'alerte (version GitHub)
        self._sauver()

    # ------------------------------------------------------------ stockage
    def maintenant(self):
        return int(self._horloge() + self.decalage)

    def _lire(self, cle, defaut):
        r = self.db.execute("SELECT valeur FROM etat WHERE cle=?", (cle,)).fetchone()
        return json.loads(r[0]) if r else defaut

    def _ecrire(self, cle, val):
        self.db.execute("INSERT OR REPLACE INTO etat VALUES(?,?)", (cle, json.dumps(val)))

    def _sauver(self):
        with self.v:
            self._ecrire("compte", self.compte)
            self._ecrire("cfg", self.cfg)
            self.db.commit()

    def noter(self, texte, niveau="info"):
        with self.v:
            self.db.execute("INSERT INTO journal(t,niveau,texte) VALUES(?,?,?)", (self.maintenant(), niveau, texte))
            self.db.commit()

    def trades(self, n=None):
        with self.v:
            r = self.db.execute("SELECT detail FROM trades ORDER BY sortie DESC LIMIT ?", (n or -1,)).fetchall()
        return [json.loads(x[0]) for x in r][::-1]

    # -------------------------------------------------------------- compte
    def valeur(self):
        """Capital total, position comptée au prix où on pourrait la vendre."""
        p = self.compte["position"]
        if not p:
            return self.compte["cash"]
        bid = self.prix.get(p["paire"], {}).get("bid") or p["dernier"]
        return self.compte["cash"] + p["quantite"] * bid * (1 - self.cfg["frais"] / 100)

    def _capital_a(self, t):
        r = self.db.execute("SELECT v FROM capital WHERE t<=? ORDER BY t DESC LIMIT 1", (t,)).fetchone()
        return r[0] if r else self.compte["depart"]

    def limites(self):
        with self.v:
            now = self.maintenant()
            return S.limites(now, self.valeur(), self.compte["plus_haut"], self._capital_a(now - now % JOUR),
                             self._capital_a(now - 7 * JOUR), self.trades(50), self.cfg)

    # ------------------------------------------------------------- marché
    def preparer(self):
        self.etape = "Lecture des paires disponibles"
        dispo = self.client.paires()
        noms = [f"{c}-{self.devise}" for c in UNIVERS]
        self.paires = {n: dispo[n] for n in noms if n in dispo}
        self.absentes = [n for n in noms if n not in dispo]
        if not self.paires:
            raise ErreurAPI(f"Aucune paire en {self.devise} disponible")
        self.lire_prix()
        for k, p in enumerate(self.paires, 1):
            self.etape = f"Téléchargement de l'historique : {p} ({k}/{len(self.paires)})"
            self.charger(p, self.maintenant() - HISTORIQUE)
            self.battement()
        self.etape = ""
        self.noter(f"Bot prêt : {len(self.paires)} cryptos surveillées, capital virtuel {self.valeur():.2f} {self.devise}")

    def charger(self, paire, depuis):
        """Complète l'historique stocké, au début comme à la fin."""
        now = self.maintenant()
        depuis -= depuis % HEURE
        with self.v:
            a, z = self.db.execute("SELECT MIN(t),MAX(t) FROM bougies WHERE paire=?", (paire,)).fetchone()
            vu = self._lire("debut:" + paire, None)
        plages = [(depuis, now)] if a is None else [(z + HEURE, now)]
        if a is not None and depuis < (vu if vu is not None else a):
            plages.append((depuis, a))
        for d, f in plages:
            if f - d < HEURE:
                continue
            b = self.client.bougies(paire, d, f)
            with self.v:
                self.db.executemany("INSERT OR REPLACE INTO bougies VALUES(?,?,?,?,?,?,?)", [(paire, *x) for x in b])
                self.db.commit()
        with self.v:
            self._ecrire("debut:" + paire, depuis if vu is None else min(vu, depuis))
            self.db.commit()

    def bougies(self, paire, depuis=0):
        with self.v:
            return [list(x) for x in self.db.execute(
                "SELECT t,o,h,l,c,v FROM bougies WHERE paire=? AND t>=? ORDER BY t", (paire, depuis))]

    def lire_prix(self):
        ts, prix = self.client.prix(list(self.paires))
        if ts:
            ecart = ts - self._horloge()
            if not self.prix_recus or abs(ecart - self.decalage) > 300_000 and ecart > self.decalage:
                self.decalage = ecart if abs(ecart) > 2000 else 0.0  # horloge du PC mal réglée
            if self.maintenant() - ts > 60_000:
                raise ErreurAPI("Prix périmés : aucun achat possible")
        prix = {p: v for p, v in prix.items() if p in self.paires}
        if not prix:
            raise ErreurAPI("Aucun prix reçu")
        with self.v:
            self.prix = prix
            self.prix_recus = self.maintenant()

    def prix_frais(self):
        return bool(self.prix_recus) and self.maintenant() - self.prix_recus < 60_000

    # ------------------------------------------------------ ordres virtuels
    @staticmethod
    def _parcourir(niveaux, quantite):
        """Prix moyen réel en consommant le carnet. (prix, quantité servie)"""
        reste, cout = quantite, 0.0
        for p, q in niveaux:
            x = min(reste, q)
            cout, reste = cout + x * p, reste - x
            if reste <= quantite * 1e-9:
                return cout / quantite, quantite
        servi = quantite - reste
        return (cout / servi if servi else 0.0), servi

    def acheter(self, paire, d):
        achats, ventes = self.client.carnet(paire)
        bid, ask = achats[0][0], ventes[0][0]
        spread = 100 * (ask - bid) / ((ask + bid) / 2)
        a = d["indicateurs"]["atr_pct"] / 100 * d["prix"]
        if spread > self.cfg["spread_max"]:
            return f"Spread trop large au moment d'acheter ({spread:.2f} %)"
        if ask > d["prix"] + 0.5 * a:
            return "Le prix s'est déjà trop éloigné du signal"
        with self.v:
            if self.compte["position"] or self.compte["mode"] != "actif":
                return "Achat annulé : bot en pause ou position déjà ouverte"
            lim = self.limites()
            if lim:
                return lim[0]
            f = self.cfg["frais"] / 100
            q = S.taille(self.valeur(), self.compte["cash"] / (1 + f), ask, d["stop_rel"],
                         S.cout_aller_retour(self.cfg, spread), self.cfg, self.paires[paire])
            if not q:
                return "Montant trop petit pour la plateforme"
            px, servi = self._parcourir(ventes, q)
            if servi < q:
                return "Pas assez de vendeurs dans le carnet"
            glisse = 100 * (px / ask - 1)
            if glisse > 2 * self.cfg["slippage"]:
                return f"Slippage trop élevé ({glisse:.2f} %)"
            cout = S.cout_aller_retour(self.cfg, spread)
            stop, obj = px * (1 - d["stop_rel"]), px * (1 + self.cfg["ratio_net"] * (d["stop_rel"] + cout) + cout)
            now = self.maintenant()
            self.compte["cash"] -= q * px * (1 + f)
            self.compte["position"] = {
                "id": str(uuid.uuid4()), "paire": paire, "strategie": d["strategie"], "score": d["score"],
                "entree": now, "entree_prix": px, "quantite": q, "stop": stop, "stop_initial": stop, "objectif": obj,
                "cout_rel": cout, "plus_haut": px, "dernier": bid, "slippage": glisse, "spread": spread,
                "pour": d["pour"], "contre": d["contre"], "frais": q * px * f}
            self.compte["vu"] = now
            self._sauver()
        self.noter(f"ACHAT virtuel {paire} : {q:.8g} à {px:.6g}, stop {stop:.6g}, objectif {obj:.6g} "
                   f"({S.NOMS[d['strategie']]}, score {d['score']})", "trade")
        return None

    def vendre(self, motif, prix_impose=None, quand=None):
        p = self.compte["position"]
        if not p:
            return
        glisse = None
        if prix_impose is None:
            achats, _ = self.client.carnet(p["paire"])
            px, servi = self._parcourir(achats, p["quantite"])
            if servi < p["quantite"]:  # carnet trop mince : le reste part 1 % plus bas
                reste = p["quantite"] - servi
                px = (px * servi + achats[-1][0] * 0.99 * reste) / p["quantite"]
            glisse = 100 * (1 - px / achats[0][0])
        else:
            px = prix_impose * (1 - self.cfg["slippage"] / 100)
        with self.v:
            if self.compte["position"] is not p:
                return  # déjà vendue par une autre demande
            f = self.cfg["frais"] / 100
            q, now = p["quantite"], int(quand or self.maintenant())
            brut = q * (px - p["entree_prix"])
            frais = p["frais"] + q * px * f
            t = {**p, "sortie": now, "sortie_prix": px, "motif": motif, "frais": frais, "pnl_brut": brut,
                 "pnl": brut - frais, "slippage_sortie": glisse}
            self.compte["cash"] += q * px * (1 - f)
            self.compte["position"] = None
            self.db.execute("INSERT INTO trades VALUES(?,?,?,?,?)", (t["id"], t["entree"], now, t["pnl"], json.dumps(t)))
            self._sauver()
        self.noter(f"VENTE virtuelle {p['paire']} à {px:.6g} : {t['pnl']:+.2f} {self.devise} net ({motif})", "trade")

    # ------------------------------------------------------- surveillance
    def _rattraper(self):
        """PC éteint ou coupure : relire les bougies manquées pour savoir si le stop a sauté."""
        p, vu, now = self.compte["position"], self.compte["vu"], self.maintenant()
        minutes = next(m for m in (1, 5, 15, 60) if (now - vu) / 60_000 / m < 900 or m == 60)
        pas = minutes * 60_000
        if now - vu > self.coupure_normale:
            self.noter(f"Coupure de {(now - vu) / 60_000:.0f} min : vérification de la position {p['paire']}", "alerte")
        for t, o, h, l, c, v in self.client.bougies(p["paire"], vu - vu % pas, now, minutes):
            if t < vu:
                continue
            if l <= p["stop"]:
                return self.vendre("Stop-loss pendant la coupure", min(o, p["stop"]), t + pas)
            if h >= p["objectif"]:
                return self.vendre("Objectif atteint pendant la coupure", max(o, p["objectif"]), t + pas)
            p["plus_haut"] = max(p["plus_haut"], h)

    def battement(self):
        """Toutes les quelques secondes : prix, stop, objectif, arrêt d'urgence."""
        self.lire_prix()
        with self.v:
            p, now = self.compte["position"], self.maintenant()
        if p:
            if now - self.compte["vu"] > 120_000:
                self._rattraper()
                p = self.compte["position"]
            t = self.prix.get(p["paire"]) if p else None
            if t:
                p["dernier"] = t["bid"]
                if self.compte["mode"] == "urgence":
                    p["a_fermer"] = "Arrêt d'urgence"
                elif t["bid"] <= p["stop"]:  # une fois touché, le stop reste déclenché même si le réseau coupe
                    p["a_fermer"] = "Stop suiveur" if p["stop"] > p["stop_initial"] else "Stop-loss"
                elif t["bid"] >= p["objectif"]:
                    p["a_fermer"] = "Objectif atteint"
                if p.get("a_fermer"):
                    self.vendre(p["a_fermer"])
                else:
                    p["plus_haut"] = max(p["plus_haut"], t["bid"])
        with self.v:
            if not p or self.prix.get(p["paire"]):
                self.compte["vu"] = now  # sans prix pour la position, on garde l'ancienne date
            v = self.valeur()
            self.compte["plus_haut"] = max(self.compte["plus_haut"], v)
            m = now - now % 300_000
            self.db.execute("INSERT OR REPLACE INTO capital VALUES(?,?)", (m, v))
            self._sauver()
            if self.compte["mode"] == "actif" and "DRAWDOWN" in self.limites():
                self._mode("pause", f"Baisse maximale de {self.cfg['drawdown_max']:g} % atteinte : reprise manuelle")

    # ----------------------------------------------------------- décisions
    def analyse_horaire(self):
        now = self.maintenant()
        attendue = now - now % HEURE - HEURE  # dernière bougie terminée
        if attendue <= self.heure_faite or now % HEURE < 15_000 or now < self.reessai:
            return
        fraiches = []
        for p in self.paires:
            self.charger(p, now - HISTORIQUE)
            b = self.bougies(p, now - HISTORIQUE)
            if b and b[-1][0] == attendue:
                fraiches.append(p)
                f = self.series[p] = S.analyser(b)
                f["trous"] = (b[-1][0] - b[0][0]) // HEURE + 1 - len(b)
            self.battement()
        if len(fraiches) < len(self.paires) and now % HEURE < 300_000:
            self.reessai = now + 45_000  # Revolut X n'a pas encore publié toutes les bougies
            return
        self.heure_faite = attendue
        btc = f"BTC-{self.devise}"
        t_btc = self.series[btc]["t1j"][-1] if btc in fraiches else None
        choix = []
        for p in self.paires:
            t = self.prix.get(p)
            if p not in fraiches or not t:
                d = {"decision": "BLOCKED", "score": 0, "strategie": None, "pour": [], "contre": [],
                     "blocages": ["Données périmées ou absentes"], "indicateurs": {}}
            else:
                f = self.series[p]
                spread = 100 * (t["ask"] - t["bid"]) / ((t["ask"] + t["bid"]) / 2)
                d = S.decider(f, len(f["t"]) - 1, self.cfg, spread, t_btc)
                d["prix"], d["spread"] = f["c"][-1], spread
                if f["trous"] > 0.02 * len(f["t"]):
                    d["blocages"].append(f"Historique incomplet ({f['trous']} heures manquantes)")
                    d["decision"] = "BLOCKED" if d["strategie"] else d["decision"]
            d.update(id=str(uuid.uuid4()), t=self.maintenant(), bougie=attendue, paire=p)
            if p == (self.compte["position"] or {}).get("paire"):
                d["decision"] = "HOLD"
            elif d["decision"] == "BUY":
                choix.append(d)
            self.decisions[p] = d
        self._suivre_position(fraiches)
        self._choisir(sorted(choix, key=lambda d: -d["score"]), now)
        with self.v:
            self.db.executemany("INSERT INTO decisions VALUES(?,?,?,?,?,?)", [
                (d["id"], d["t"], d["paire"], d["decision"], d["score"], json.dumps({**d, "reglages": self.cfg}))
                for d in self.decisions.values()])
            self.db.execute("DELETE FROM decisions WHERE t<?", (now - 180 * JOUR,))
            self._ecrire("heure_faite", attendue)
            self.db.commit()
        n = sum(d["decision"] == "BLOCKED" for d in self.decisions.values())
        self.noter(f"Analyse terminée : {len(self.decisions)} cryptos, {len(choix)} signal(s) d'achat, {n} bloquée(s)")

    def _suivre_position(self, fraiches):
        p = self.compte["position"]
        if not p or p["paire"] not in fraiches:
            return
        f = self.series[p["paire"]]
        motif = S.sortie_signal(f, len(f["t"]) - 1, p, self.maintenant(), self.cfg)
        if motif:
            p["a_fermer"] = motif  # exécuté au prochain battement, réessayé si le réseau tombe
            return
        with self.v:
            m = S.suivre(p, p["plus_haut"], f["atr"][-1], self.cfg)
            self._sauver()
        if m:
            self.noter(f"{m} : {p['paire']} à {p['stop']:.6g}")

    def _choisir(self, choix, now):
        for d in choix:
            if now % HEURE > self.retard_max:
                refus = "Signal trop ancien (analyse trop tard dans l'heure)"
            elif self.compte["mode"] != "actif":
                refus = "Bot en pause"
            elif self.compte["position"]:
                refus = "Une position est déjà ouverte"
            else:
                try:
                    refus = self.acheter(d["paire"], d)
                except ErreurAPI as e:
                    refus = f"Achat annulé : {e}"
            if refus:
                d["decision"], d["blocages"] = "BLOCKED", [refus]

    # ------------------------------------------------------------ commandes
    def _mode(self, mode, raison=""):
        with self.v:
            self.compte["mode"], self.compte["raison"] = mode, raison
            self._sauver()
        self.noter({"pause": "PAUSE", "actif": "REPRISE", "urgence": "ARRÊT D'URGENCE"}[mode] + (f" : {raison}" if raison else ""),
                   "info" if mode == "actif" else "alerte")

    def pause(self):
        if self.compte["mode"] == "actif":
            self._mode("pause", "demandée par toi")

    def reprendre(self):
        with self.v:
            if self.compte["mode"] == "urgence" and self.compte["position"]:
                raise ValueError("L'arrêt d'urgence n'a pas encore fini de vendre")
            if self.compte["mode"] == "actif":
                return
            if "DRAWDOWN" in self.limites():
                self.compte["plus_haut"] = self.valeur()  # nouveau point de départ, choisi à la main
            self._mode("actif", "demandée par toi")

    def urgence(self):
        """Bloque tout de suite ; la vente part ici, sinon au prochain battement."""
        self._mode("urgence", "demandé par toi")
        try:
            self.vendre("Arrêt d'urgence")
        except ErreurAPI as e:
            self.noter(f"Vente d'urgence retentée en continu : {e}", "alerte")

    def fermer(self):
        with self.v:
            if self.compte["position"]:
                self.compte["position"]["a_fermer"] = "Vente demandée par toi"

    def regler(self, nouveau):
        with self.v:
            cfg = dict(self.cfg)
            for k, x in nouveau.items():
                if k not in S.REGLAGES:
                    raise ValueError(f"Réglage inconnu : {k}")
                _, mini, maxi, nom, _ = S.REGLAGES[k]
                try:
                    x = float(x)
                except (TypeError, ValueError):
                    raise ValueError(f"{nom} : nombre attendu") from None
                if not mini <= x <= maxi:
                    raise ValueError(f"{nom} : entre {mini:g} et {maxi:g}")
                cfg[k] = int(x) if k in S.ENTIERS else x
            diff = [f"{S.REGLAGES[k][3]} : {self.cfg[k]:g} → {cfg[k]:g}" for k in cfg if cfg[k] != self.cfg[k]]
            self.cfg = cfg
            self._sauver()
        if diff:
            self.noter("Réglages modifiés. " + " ; ".join(diff))
        return diff

    def lancer_test(self, jours):
        jours = int(jours)
        if not 90 <= jours <= 1095:
            raise ValueError("Durée du test : entre 90 et 1095 jours")
        with self.v:
            if self.test["etat"] == "en cours":
                raise ValueError("Un test est déjà en cours")
            if not self.paires:
                raise ValueError("Attends la fin du démarrage")
            self.test = {"etat": "en cours", "texte": "Préparation"}
        threading.Thread(target=self._tester, args=(jours,), daemon=True).start()

    def _tester(self, jours):
        try:
            depuis = self.maintenant() - (jours + 53) * JOUR
            for k, p in enumerate(self.paires, 1):
                self.test = {"etat": "en cours", "texte": f"Téléchargement {p} ({k}/{len(self.paires)})"}
                self.charger(p, depuis)
            self.test = {"etat": "en cours", "texte": "Calcul"}
            r = B.rapport({p: self.bougies(p, depuis) for p in self.paires}, dict(self.cfg), self.compte["depart"])
            self.test = {"etat": "fini", "resultat": r, "jours": jours}
            self.noter(f"Test sur {jours} jours terminé : {r['lignes'][0]['rendement']:+.2f} %")
        except Exception as e:  # le test ne doit jamais arrêter le bot
            self.test = {"etat": "erreur", "texte": str(e)}

    # --------------------------------------------------------------- boucle
    def boucle(self, tick=5):
        attente, pret = tick, False
        while not self.stop.is_set():
            try:
                if not pret:
                    self.preparer()
                    pret = True
                self.battement()
                self.analyse_horaire()
                if self.erreur:
                    self.noter("Connexion rétablie")
                self.erreur, attente = "", tick
            except Exception as e:  # une panne ne tue pas le bot : il réessaie
                texte = str(e) if isinstance(e, ErreurAPI) else f"Erreur interne : {type(e).__name__} {e}"
                if texte != self.erreur:
                    self.noter(texte, "alerte")
                self.erreur, attente = texte, min(max(attente, 5) * 2, 60)
            self.stop.wait(attente)

    def etat(self):
        with self.v:
            now, v = self.maintenant(), self.valeur()
            p = dict(self.compte["position"]) if self.compte["position"] else None
            if p:
                bid = self.prix.get(p["paire"], {}).get("bid") or p["dernier"]
                f = self.cfg["frais"] / 100
                p["prix"] = bid
                p["pnl"] = p["quantite"] * (bid * (1 - f) - p["entree_prix"] * (1 + f))
            tr = self.trades()
            courbe = self.db.execute("SELECT t,v FROM capital ORDER BY t").fetchall()
            pas = max(1, len(courbe) // 500)
            journal = self.db.execute("SELECT t,niveau,texte FROM journal ORDER BY n DESC LIMIT 150").fetchall()
            if not self.decisions and self.heure_faite:
                for (d,) in self.db.execute("SELECT detail FROM decisions WHERE t>? ORDER BY t", (now - 2 * HEURE,)):
                    d = json.loads(d)
                    self.decisions[d["paire"]] = d
            b = B.bilan(tr, courbe or [(now, v)], self.compte["depart"])
            return {
                "now": now, "devise": self.devise, "mode": self.compte["mode"], "raison": self.compte["raison"],
                "etape": self.etape, "erreur": self.erreur, "frais_ok": self.prix_frais(), "prix_recus": self.prix_recus,
                "capital": v, "depart": self.compte["depart"], "cash": self.compte["cash"],
                "jour": v - self._capital_a(now - now % JOUR), "semaine": v - self._capital_a(now - 7 * JOUR),
                "baisse": 100 * (1 - v / max(v, self.compte["plus_haut"])), "position": p,
                "marche": [{"paire": x, **self.prix.get(x, {}), "d": self.decisions.get(x)} for x in self.paires],
                "absentes": self.absentes, "trades": tr[::-1][:200], "bilan": b,
                "frais_total": sum(t["frais"] for t in tr), "courbe": courbe[::pas] + courbe[-1:],
                "journal": journal, "limites": [x if x != "DRAWDOWN" else "Baisse maximale atteinte" for x in self.limites()],
                "prochaine": now - now % HEURE + HEURE, "cfg": self.cfg,
                "reglages": {k: list(x) for k, x in S.REGLAGES.items()}, "noms": S.NOMS, "test": self.test,
            }
