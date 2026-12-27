"""La grille : Bitcoin, Ether et d'autres cryptos au choix, avec des ordres qui attendent jour et nuit chez Revolut X.

Mêmes règles que « labo_grille.py » : une zone de ± 35 % autour du prix, coupée en étages de 4 %. Chaque étage achète à son prix
et revend un étage plus haut. La grille d'une crypto n'est ouverte que si au moins deux moyennes sur trois (50, 100 et 200 jours)
disent oui, à la clôture de la veille. Sinon, ou si le prix sort par le bas, tout est annulé et vendu.

Sûretés : rien ne démarre sans l'accord de la personne. Chaque ordre porte un identifiant prévisible, calculé avant l'envoi : après
une coupure on retrouve l'ordre, on ne le renvoie jamais à l'aveugle. Seule la crypto achetée par la grille est vendue par elle.
"""
from decimal import Decimal

import garde
import labo_grille as L
import labo_idees as I
from compte import FINIS, GLISSE_MAX, JOUR, ROUND_UP, _arrondi, _id, _txt, eu, fr, pc
from prive import Refus
from revolutx import ErreurAPI

CRYPTOS = ("BTC", "ETH")   # au départ
# Les autres sont au choix : la grille, testée sur leur passé (`labo_grille.candidates`), a gagné au début et à la fin, avec une pire baisse sous 50 %.
# Celles que le propriétaire peut cocher. ADA, LINK, XLM et ALGO ont passé la règle de « labo_grille.candidates » (écrite avant le résultat).
# BNB la passait aussi, mais son écart achat-vente dépasse presque toujours la limite de la Garde.
POSSIBLES = {"BTC": "Bitcoin", "ETH": "Ether", "ADA": "Cardano", "LINK": "Chainlink", "XLM": "Stellar", "ALGO": "Algorand"}
NOMS = {**POSSIBLES, "PEPE": "Pepe"}
# Zone, taille d'un étage, et ordres par jour ouvert mesurés de 2018 à 2026 sur Bitcoin et Ether avec le vote. Pire baisse et gain (début, fin) du même test.
# « vif » ne sert qu'à l'essai en argent virtuel.
RYTHMES = {"calme": {"zone": 0.35, "pas": 0.04, "ordres": 1.6, "baisse": 28, "gain": [242, 58]},
           "actif": {"zone": 0.20, "pas": 0.02, "ordres": 5.7, "baisse": 31, "gain": [168, 64]},
           "vif": {"zone": 0.35, "pas": 0.02}}
AU_CHOIX = ("calme", "actif")
MINI = 0.10                # € : plus petit ordre accepté par Revolut X
OUI = 2                    # moyennes sur trois qui doivent dire oui
MOYENNES = (50, 100, 200)
# « Commencer sans attendre » (demandé par le propriétaire, testé le 27/12/2026) : au rythme calme seulement, et seulement si la crypto vaut
# au moins 30 % de moins que son plus haut des 60 derniers jours. Une sortie par le bas, ou un vote qui dit oui, rend la main au vote.
CHUTE = 30
MARGE = 1.01               # au plus un centième de la dernière crypto reste de côté
RAPPEL = 5 * JOUR          # on prévient avant l'extinction automatique


def _case(cash):
    return {"cash": cash, "etat": "repos", "motif": "", "attend": "", "n": 0, "nv": 0, "niv": [], "mise": 0.0, "et": [], "bid": 0.0, "depart": None, "vente": None, "debut": None, "avant": cash, "elan": 0}  # elan : 0 le vote décide, 1 veut commencer sans lui, 2 a commencé sans lui


def etages(rythme):
    """Étages au-dessus du départ, et autant en dessous."""
    return round(RYTHMES[rythme]["zone"] / RYTHMES[rythme]["pas"])


def neuve(somme, now, partie=0, cryptos=CRYPTOS, rythme="calme"):
    return {"actif": False, "rythme": rythme, "raison": "", "expire": None, "rappel": False, "somme": somme, "debut": now, "partie": partie, "trades": [], "mvts": [], "courbe": [[now, somme]],
            "ordres": 0, "votes": {}, "cases": {k: _case(somme / len(cryptos)) for k in cryptos}}


def complete(b, jour):
    """Tous les jours sont là, jusqu'à hier, et il y en a assez pour la moyenne la plus longue."""
    return bool(b) and b[-1][0] == (jour - 1) * JOUR and len(b) >= L.CHAUFFE and b[-1][0] - b[0][0] == (len(b) - 1) * JOUR


def voter(b):
    """Le vote à la clôture de la veille, avec le détail à montrer. `b` : bougies d'un jour, sans trou."""
    b = [x[:5] for x in b]
    c = [x[4] for x in b]
    detail = []
    for m in MOYENNES:
        moy = I.moyenne(c, m)
        detail.append([m, float(f"{moy[-1]:.6g}"), I.au_dessus(c, moy)[-1] > 0])
    return {"n": L.votes(b)[b[-1][0] // JOUR], "prix": c[-1], "moyennes": detail, "chute": 100 * (1 - c[-1] / max(c[-60:]))}


class Grille:
    nom = "La grille"

    def __init__(self, e, reglages, courtier, noter, prevenir, enregistrer, taker=0.09, vote=True):
        """`vote` faux : la grille joue tout le temps, sans regarder la tendance (essai en argent virtuel seulement)."""
        self.e, self.r, self.c, self.taker, self.vote = e, reglages, courtier, taker, vote
        if "jour" in e["votes"]:  # première version : un seul jour pour toutes
            e["votes"] = {}
        e.setdefault("rythme", "calme")
        self.noter, self.prevenir, self.enregistrer = noter, prevenir, enregistrer
        self.faits, self.bids = [], {k: c["bid"] for k, c in e["cases"].items()}

    # ------------------------------------------------------------ état
    @property
    def pas(self):
        return RYTHMES[self.e["rythme"]]["pas"]

    @property
    def n(self):
        return etages(self.e["rythme"])

    def valeur_case(self, c):
        return c["cash"] + sum(x["q"] for x in c["et"]) * c["bid"] * (1 - self.taker / 100)

    def valeur(self):
        return sum(self.valeur_case(c) for c in self.e["cases"].values())

    def occupee(self):
        """Tient encore quelque chose, ou a des ordres chez Revolut X."""
        return [k for k, c in self.e["cases"].items() if c["etat"] != "repos"]

    def oui(self, k):
        return not self.vote or self.e["votes"].get(k, {}).get("n", 0) >= OUI

    def plancher(self, k, i, rythme=None):
        """Plus petit ordre accepté pour cette crypto, en euros. Le minimum et l'arrondi en crypto pèsent surtout sur l'étage le plus haut."""
        rythme = rythme or self.e["rythme"]
        haut = self.bids.get(k, 0) * (1 + RYTHMES[rythme]["pas"]) ** etages(rythme)
        return max(MINI, i.get("min_devise") or 0, (i.get("min") or 0) * haut) + float(i.get("pas") or 0) * haut

    def minimum(self, infos=None, cryptos=None):
        """Somme la plus petite possible : un ordre minimum par étage, avec un peu de marge. L'argent est partagé à parts égales."""
        l = cryptos or list(self.e["cases"])
        return max(self.plancher(k, (infos or {}).get(f"{k}-EUR", {})) for k in l) * 1.03 * 2 * self.n * len(l)

    def choisir(self, cryptos, somme=None, rythme=None):
        """Grille éteinte seulement : change les cryptos, le rythme, ou la somme si elle n'a encore jamais joué."""
        self.e["rythme"] = rythme or self.e["rythme"]
        e, total = self.e, self.valeur() if somme is None or self.e["trades"] else somme
        if somme is not None and not e["trades"]:
            e.update(somme=somme, courbe=[[e["courbe"][0][0], somme]])
        e["cases"] = {k: {**_case(total / len(cryptos)), **{x: e["cases"][k][x] for x in ("n", "nv", "bid") if k in e["cases"]}} for k in cryptos}

    def allumer(self, somme, now, duree, elan=False):
        e = self.e
        e.update(actif=True, raison="", expire=now + duree * JOUR, rappel=False, somme=somme, debut=now, partie=e["partie"] + 1, courbe=[[now, somme]])
        e["cases"] = {k: {**_case(somme / len(e["cases"])), "bid": c["bid"], "n": c["n"], "nv": c["nv"], "elan": int(elan)} for k, c in e["cases"].items()}

    def arreter(self, raison):
        """N'achète plus. Ce qui est ouvert est annulé et vendu au même passage."""
        if self.e["actif"]:
            self.e["actif"], self.e["raison"] = False, raison
            self.noter(f"Grille arrêtée : {raison}", "alerte")

    def prix_du_moment(self, prix):
        self.bids = {p.split("-")[0]: t["bid"] for p, t in prix.items()}
        for k, c in self.e["cases"].items():
            if f"{k}-EUR" in prix:
                c["bid"] = prix[f"{k}-EUR"]["bid"]

    # ------------------------------------------------------------ vote, une fois par jour
    def decider(self, now, lire_jours):
        """Chaque crypto vote pour elle-même. S'il manque un jour à l'une, elle garde son vote d'avant et les autres continuent."""
        v, jour, souci = self.e["votes"], now // JOUR, None
        for k in self.e["cases"]:
            if v.get(k, {}).get("jour") == jour and "chute" in v[k]:
                continue
            try:
                b = lire_jours(k)
            except Exception as err:
                souci = souci or err
                continue
            if not complete(b, jour):
                continue
            avant, v[k] = v.get(k, {}).get("n"), {"jour": jour, **voter(b)}
            if avant is None or (avant >= OUI) != (v[k]["n"] >= OUI):
                self.noter(f"Vote {NOMS[k]} : {v[k]['n']} sur 3, {'oui' if v[k]['n'] >= OUI else 'non'}")
                if avant is not None and v[k]["n"] >= OUI and self.e["actif"]:
                    self.prevenir(f"🗳️ {NOMS[k]} : le vote dit oui", "J'ouvre sa grille.", paire=f"{k}-EUR")
        if souci:
            raise souci

    # ------------------------------------------------------------ un passage
    def passer(self, now, prix, prix_t, infos, lire_jours):
        """Relève ce qui s'est passé, puis remet les ordres en place. -> première erreur, s'il y en a une."""
        e, souci, self.faits = self.e, None, []
        self.prix_du_moment(prix)
        try:
            if self.vote:
                self.decider(now, lire_jours)
        except Exception as err:
            souci = err
        if e["actif"] and e["expire"] and now >= e["expire"]:
            self.arreter("Durée maximale écoulée")
        elif e["actif"] and e["expire"] and not e["rappel"] and now >= e["expire"] - RAPPEL:
            e["rappel"] = True
            self.prevenir("⏳ La grille s'éteint dans 5 jours", "Ce jour-là, tout sera vendu. Ouvre ACTI pour prolonger si tu veux continuer.")
        for tour in range(2):
            for k in list(e["cases"]):
                try:
                    self._passer_case(k, now, prix, prix_t, infos)
                except Exception as err:
                    souci = souci or err
            if not e["actif"] or self.valeur() > e["somme"] * (1 - self.r["perte_totale"] / 100):
                break
            self.arreter(f"Perte totale de {self.r['perte_totale']:g} % atteinte")  # et on repasse, pour tout vendre maintenant
        if e["actif"] or self.occupee() or self.faits:
            self.pointer(now)
        self._raconter()
        return souci

    def pointer(self, now):
        c = self.e["courbe"]
        c.append([now, round(self.valeur(), 6)])
        if len(c) > 3000:  # garde la forme de la courbe sans grossir sans fin
            self.e["courbe"] = c[:1500:2] + c[1500:]

    def _passer_case(self, k, now, prix, prix_t, infos):
        c, paire = self.e["cases"][k], f"{k}-EUR"
        c["attend"] = ""
        if self.vote and self.oui(k):
            c["elan"] = 0  # le vote dit oui : c'est lui qui décide, maintenant
        elan = c.get("elan") == 2 or c.get("elan") == 1 and self.e["votes"].get(k, {}).get("chute", 0) >= CHUTE
        veut = self.e["actif"] and (self.oui(k) or elan)
        if c["etat"] == "repos" and not veut:
            return
        if not self.c:
            raise ErreurAPI("clé Revolut X absente alors que la grille est ouverte")
        if paire not in prix or paire not in infos:
            raise ErreurAPI(f"prix {k} absent")
        t, i = prix[paire], {**infos[paire], "now": now}
        if c["etat"] == "ouvre":
            self._reprendre_depart(k, c, paire, i)
        if c["etat"] == "marche":
            self._relever(k, c, paire, now)
            motif = (self.e["raison"] or "Arrêt") if not self.e["actif"] else "Le vote dit non" if not veut else \
                "Prix sorti par le bas" if t["bid"] < c["niv"][0] * (1 - self.pas) else \
                "Prix sorti par le haut" if t["bid"] > c["niv"][-1] and not any(x["q"] for x in c["et"]) else ""
            if motif:
                c["etat"], c["motif"] = "ferme", motif
                if motif == "Prix sorti par le bas" and c.get("elan"):
                    c["elan"], veut = 0, False  # une perte coupée : on n'insiste pas, le vote décidera
        if c["etat"] == "ferme":
            self._fermer(k, c, paire, i, t, now)
        if c["etat"] == "repos" and veut:
            self._ouvrir(k, c, paire, i, t, prix_t, now)
        if c["etat"] == "marche":
            self._completer(k, c, paire, i, t, now)

    # ------------------------------------------------------------ ouvrir
    def _ouvrir(self, k, c, paire, i, t, prix_t, now):
        e = self.e
        if self.vote and e["votes"].get(k, {}).get("jour") != now // JOUR:
            c["attend"] = "Vote du jour pas encore lu"
            return
        c["attend"] = garde.refus(t, now, prix_t) or ""
        if c["attend"]:
            return
        libres = [x for x in e["cases"].values() if x["etat"] == "repos"]
        if len(libres) == len(e["cases"]):  # rien d'ouvert : on repart à parts égales, comme dans le test
            total = sum(x["cash"] for x in libres)
            for x in libres:
                x["cash"] = total / len(libres)
        libre = self.c.p.soldes().get("EUR", {}).get("libre", 0)
        # Pour chaque achat en attente, Revolut X réserve un peu plus que son prix (les frais possibles). Quand toute la somme est engagée,
        # il manque alors un centime à la dernière crypto : on garde cette marge au lieu de rester bloqué.
        c["mise"] = min(c["cash"], libre / MARGE) / (2 * self.n) if libre >= .98 * c["cash"] else c["cash"] / (2 * self.n)
        if c["mise"] < self.plancher(k, i) * 1.01:
            c["attend"] = f"Somme trop petite : il faut {fr(self.plancher(k, i) * 1.03 * 2 * self.n)} € par crypto"
            return
        if libre < .98 * c["cash"]:
            raise ErreurAPI(f"il manque {fr(c['cash'] - libre)} € libres sur Revolut X pour ouvrir la grille")
        milieu = (t["bid"] + t["ask"]) / 2
        c["niv"] = [milieu * (1 + self.pas) ** j for j in range(-self.n, self.n + 1)]
        c["et"] = [{"q": 0.0, "paye": 0.0, "t": now, "s": 0, "ordre": None} for _ in range(2 * self.n)]
        c["n"] += 1
        prix_max = _arrondi(t["ask"] * (1 + GLISSE_MAX), i["pas_prix"], ROUND_UP)
        c["depart"] = {"cid": _id("grille", e["debut"], paire, c["n"], "depart"), "q": _txt(_arrondi(self.n * c["mise"] / float(prix_max), i["pas"])), "prix": _txt(prix_max), "t": now}
        c.update(etat="ouvre", motif="", debut=now, avant=c["cash"])
        try:
            self.enregistrer()  # sauvegardé AVANT le premier ordre
        except Exception as err:
            self._refermer_vide(c)
            raise ErreurAPI("Sauvegarde impossible : aucun ordre envoyé") from err
        try:
            a = self.c.acheter(c["depart"]["cid"], paire, _arrondi(c["depart"]["q"], i["pas"]), _arrondi(c["depart"]["prix"], i["pas_prix"]), i)
        except Refus:
            self._refermer_vide(c)
            raise
        self._remplir(k, c, a, i)

    @staticmethod
    def _refermer_vide(c):
        c.update(etat="repos", niv=[], et=[], depart=None)

    def _reprendre_depart(self, k, c, paire, i):
        """Le programme s'est arrêté pendant l'achat de départ : on le cherche, on n'en refait jamais un autre."""
        a = self.c.retrouver_achat(c["depart"]["cid"], paire, c["depart"]["t"])
        if a:
            self.noter(f"Grille {NOMS[k]} : achat de départ retrouvé après une coupure", "alerte")
            self._remplir(k, c, a, i)
        elif i["now"] - c["depart"]["t"] > 600_000:
            self._refermer_vide(c)
            self.noter(f"Grille {NOMS[k]} : aucun achat de départ trouvé, rien n'a été dépensé")
        else:
            raise ErreurAPI("achat de départ encore incertain, je vérifie au prochain passage")

    def _remplir(self, k, c, a, i):
        """Répartit l'achat de départ entre les étages du haut, en quantités rondes : aucune poussière ne reste de côté."""
        if not a:
            self._refermer_vide(c)
            c["attend"] = "Aucun vendeur au bon prix, nouvel essai au prochain passage"
            return
        pleins, now, pas = max(1, min(self.n, round(a["paye"] / c["mise"]))), i["now"], Decimal(str(i["pas"]))
        parts, reste = divmod(int(_arrondi(a["quantite"], i["pas"]) / pas), pleins)
        for j, x in enumerate(c["et"][self.n:self.n + pleins]):
            q = float((parts + (j < reste)) * pas)
            x.update(q=q, paye=a["paye"] * q / a["quantite"], t=now)
        c["cash"] -= a["paye"]
        c.update(etat="marche", depart=None, elan=2 if c.get("elan") else 0)
        self.e["ordres"] += 1
        self._mvt(now, k, "achat", a["prix"], a["paye"])
        self.faits.append((k, "ouverte", None))
        self.noter(f"Grille {NOMS[k]} ouverte : {a['paye']:.2f} € achetés à {a['prix']:.6g}", "trade")

    # ------------------------------------------------------------ relever les ordres servis
    def _relever(self, k, c, paire, now):
        attendus = [(n, x) for n, x in enumerate(c["et"]) if x["ordre"] and x["ordre"]["id"]]
        if not attendus:
            return
        actifs = {o["id"] for o in self.c.p._pages("/1.0/orders/active", {"symbols": paire})}
        for n, x in attendus:
            if x["ordre"]["id"] in actifs:
                continue
            o = self.c.p.ordre(x["ordre"]["id"])
            if o["status"] in FINIS:
                self._compter(k, c, n, o, now)

    def _compter(self, k, c, n, o, now):
        """Un ordre est terminé (servi, ou annulé en partie servi) : on met l'étage à jour avec les vrais montants."""
        x, paire = c["et"][n], f"{k}-EUR"
        ordre, x["ordre"], t = x["ordre"], None, int(o.get("updated_date") or now)
        if ordre["sens"] == "buy":
            a = self.c._achat(o, paire)
            if a:
                x.update(q=x["q"] + a["quantite"], paye=x["paye"] + a["paye"], t=t)
                c["cash"] -= a["paye"]
                self.e["ordres"] += 1
                self._mvt(t, k, "achat", a["prix"], a["paye"])
                self.faits.append((k, "achat", None))
            return
        q, brut, frais, dev = self.c._montants(o)
        if q <= 0:
            return
        frais = frais if dev in ("EUR", "") else 0
        part = 1.0 if q >= 0.99999 * float(ordre["q"]) else q / x["q"]
        cout = x["paye"] * part
        c["cash"] += brut - frais
        self._trade(k, ordre["cid"], x["t"], t, q, cout, brut, frais, "Étage vendu", c["niv"][n + 1])
        x.update(q=0.0 if part == 1 else x["q"] - q, paye=x["paye"] - cout)
        self.e["ordres"] += 1

    def _mvt(self, t, k, sens, prix, montant, gain=None):
        self.e["mvts"] = (self.e["mvts"] + [[t, k, sens, float(f"{prix:.7g}"), round(montant, 5), None if gain is None else round(gain, 6)]])[-300:]

    def _trade(self, k, ident, entree, sortie, q, paye, brut, frais, motif, objectif=None):
        pnl = brut - frais - paye
        self.e["trades"] = (self.e["trades"] + [{
            "id": ident, "paire": f"{k}-EUR", "strategie": "grille", "entree": entree, "sortie": sortie, "quantite": q, "paye": paye, "entree_prix": paye / q, "sortie_prix": brut / q,
            "recu": brut - frais, "pnl": pnl, "frais": frais, "motif": motif, "objectif": objectif, "estime": False, "partie": self.e["partie"]}])[-1500:]
        self._mvt(sortie, k, "vente", brut / q, brut - frais, pnl)
        self.faits.append((k, "vente", pnl))

    # ------------------------------------------------------------ remettre les ordres
    def _completer(self, k, c, paire, i, t, now):
        """Un ordre par étage : vente un étage plus haut s'il est plein, achat à son prix s'il est vide."""
        mini, plan, perdus = max(MINI, i.get("min_devise") or 0), [], []
        for n, x in enumerate(c["et"]):
            if x["ordre"]:
                if not x["ordre"]["id"]:
                    perdus.append(n)
                continue
            if x["q"] * c["niv"][n + 1] >= mini:
                sens, prix = "sell", _arrondi(c["niv"][n + 1], i["pas_prix"], ROUND_UP)
                q = _arrondi(x["q"], i["pas"])
            else:
                sens, prix = "buy", _arrondi(c["niv"][n], i["pas_prix"])
                q = _arrondi((c["mise"] - x["paye"]) / float(prix), i["pas"])
            if float(q * prix) < mini or float(q) < i["min"]:
                continue
            x["s"] += 1
            x["ordre"] = {"cid": _id("grille", self.e["debut"], paire, c["n"], n, x["s"]), "sens": sens, "q": _txt(q), "prix": _txt(prix), "id": None, "t": now}
            plan.append(n)
        if perdus:  # réponse perdue la dernière fois : l'ordre est-il arrivé ?
            la = {o.get("client_order_id"): o["id"] for o in self.c.p.ordres(paire, min(c["et"][n]["ordre"]["t"] for n in perdus) - 300_000)}
            for n in perdus:
                c["et"][n]["ordre"]["id"] = la.get(c["et"][n]["ordre"]["cid"])
        if plan:
            try:
                self.enregistrer()
            except Exception as err:
                for n in plan:
                    c["et"][n]["ordre"], c["et"][n]["s"] = None, c["et"][n]["s"] - 1
                raise ErreurAPI("Sauvegarde impossible : aucun ordre envoyé") from err
        souci = None
        for n in perdus + plan:
            if not c["et"][n]["ordre"]["id"]:
                try:
                    self._envoyer(c["et"][n], paire, t)
                except Refus as err:  # un étage refusé n'empêche pas de poser les autres
                    souci = souci or err
        if souci:
            raise souci

    def _envoyer(self, x, paire, t):
        o = x["ordre"]
        croise = float(o["prix"]) >= t["ask"] if o["sens"] == "buy" else float(o["prix"]) <= t["bid"]  # déjà meilleur que voulu : servi tout de suite
        conf = {"limit": {"base_size": o["q"], "price": o["prix"], "time_in_force": "gtc", "execution_instructions": ["allow_taker" if croise else "post_only"]}}
        try:
            o["id"] = self.c.p.placer(o["cid"], paire, o["sens"], conf)["venue_order_id"]
        except Refus as err:
            if "already been placed" in str(err):
                trouve = self.c._chercher(o["cid"], paire, o["t"])
                if trouve:
                    o["id"] = trouve["id"]
                    return
            x["ordre"] = None
            raise

    # ------------------------------------------------------------ fermer
    def _fermer(self, k, c, paire, i, t, now):
        """Annule tous les ordres, compte ce qui a été servi entre-temps, puis vend. Interrompu, il reprend au passage suivant."""
        for n, x in enumerate(c["et"]):
            o = x["ordre"]
            if not o:
                continue
            if not o["id"]:
                trouve = self.c._chercher(o["cid"], paire, o["t"])
                if not trouve:
                    x["ordre"] = None  # jamais arrivé chez Revolut X
                    continue
                o["id"] = trouve["id"]
            try:
                self.c.p.annuler(o["id"])
            except Refus:
                pass  # déjà servi ou annulé : l'état ci-dessous tranche
            d = self.c._suivre(o["id"])
            if d["status"] not in FINIS:
                raise ErreurAPI("un ordre n'est pas encore annulé, je réessaie au prochain passage")
            self._compter(k, c, n, d, now)
        mini = max(MINI, i.get("min_devise") or 0)
        for _ in range(4):
            q, paye = sum(x["q"] for x in c["et"]), sum(x["paye"] for x in c["et"])
            if not c["vente"]:
                if q * t["bid"] < mini:
                    break
                libre = self.c.p.soldes().get(k, {}).get("libre", 0)
                v = _arrondi(min(q, libre), i["pas"])
                if float(v) * t["bid"] < mini:
                    self._vendue_ailleurs(k, c, q, paye, t, now)
                    break
                c["nv"] += 1
                c["vente"] = {"cid": _id("grille", self.e["debut"], paire, "vente", c["nv"]), "q": _txt(v), "t": now}
            o = self.c._suivre(self.c._placer(c["vente"]["cid"], paire, "sell", {"market": {"base_size": c["vente"]["q"]}}, c["vente"]["t"])["id"])
            if o["status"] not in FINIS:
                raise ErreurAPI("vente pas encore confirmée, je vérifie au prochain passage")
            fait, brut, frais, dev = self.c._montants(o)
            cid, c["vente"] = c["vente"]["cid"], None
            if fait <= 0:
                continue
            frais, part = frais if dev in ("EUR", "") else 0, 1.0 if (q - fait) * t["bid"] < mini else fait / q
            c["cash"] += brut - frais
            self._trade(k, cid, min((x["t"] for x in c["et"] if x["q"]), default=now), int(o.get("updated_date") or now), fait, paye * part, brut, frais, c["motif"])
            self.e["ordres"] += 1
            for x in c["et"]:
                x["q"], x["paye"] = x["q"] * (1 - part), x["paye"] * (1 - part)
        else:
            raise ErreurAPI("vente incomplète, je réessaie au prochain passage")
        self.faits.append((k, "fermee", (c["motif"], c["cash"] - c["avant"])))
        self.noter(f"Grille {NOMS[k]} fermée : {c['motif']}", "trade")
        c.update(etat="repos", niv=[], et=[], debut=None)

    def _vendue_ailleurs(self, k, c, q, paye, t, now):
        """La crypto n'est plus là : la personne l'a vendue elle-même. On l'écrit comme une estimation et on s'arrête."""
        brut = q * t["bid"]
        self._trade(k, _id("grille", "ailleurs", now, k), now, now, q, paye, brut, brut * self.taker / 100, "Vendue en dehors du bot")
        self.e["trades"][-1]["estime"] = True
        c["cash"] += brut * (1 - self.taker / 100)
        c["motif"] = "Vendue en dehors du bot"
        for x in c["et"]:
            x["q"] = x["paye"] = 0.0
        self.arreter("De la crypto a été vendue en dehors du bot")

    # ------------------------------------------------------------ prévenir, une fois par passage et par crypto
    def _raconter(self):
        s = lambda n, m: f"{n} {m}{'s' if n > 1 else ''}"
        for k in self.e["cases"]:
            l = [(f, v) for x, f, v in self.faits if x == k]
            if not l:
                continue
            nom, fin = NOMS[k], next((v for f, v in l if f == "fermee"), None)
            ou = f"Tu en es à {eu(self.valeur())}."
            if fin:
                self.prevenir(f"{'✅' if fin[1] > 0 else '🔻'} {nom} : tout est vendu", f"{fin[0]}. Résultat de cette grille : {eu(fin[1], True)}, frais compris. {ou}", genre="gain" if fin[1] > 0 else "perte",
                              paire=f"{k}-EUR", urgent=not self.e["actif"])
            if any(f == "ouverte" for f, _ in l):
                self.prevenir(f"🚀 {nom} : la grille est ouverte", f"{self.n} étages achetés au prix du moment, {self.n} ordres d'achat plus bas. Chaque étage est revendu {pc(100 * self.pas)} plus haut.", genre="achat", paire=f"{k}-EUR")
            elif not fin:
                a, v = sum(f == "achat" for f, _ in l), [x for f, x in l if f == "vente"]
                titre = " et ".join(x for x in (s(a, "achat") if a else "", s(len(v), "vente") if v else "") if x)
                self.prevenir(f"{'💰' if v else '🛒'} {nom} : {titre}", (f"Gain des ventes : {eu(sum(v), True)}. " if v else "Revente prévue un étage plus haut. ") + ou, genre="gain" if v and sum(v) > 0 else "achat", paire=f"{k}-EUR")
        self.faits = []

    # ------------------------------------------------------------ pour la page
    def vue(self, infos=None):
        e = self.e
        cases = {}
        for k, c in e["cases"].items():
            cases[k] = {"etat": c["etat"], "attend": c["attend"], "motif": c["motif"], "bid": c["bid"], "valeur": self.valeur_case(c), "debut": c["debut"], "elan": c.get("elan", 0), "q": sum(x["q"] for x in c["et"]), "gain": self.valeur_case(c) - c["avant"] if c["et"] else None,
                        "niveaux": [float(f"{x:.7g}") for x in c["niv"]], "etages": [{"plein": x["q"] > 0, "ordre": x["ordre"]["sens"] if x["ordre"] and x["ordre"]["id"] else None} for x in c["et"]]}
        return {"cases": cases, "votes": e["votes"], "oui": OUI, "chute": CHUTE, "n": self.n, "pas": 100 * self.pas, "zone": 100 * RYTHMES[e["rythme"]]["zone"], "mvts": e["mvts"][::-1][:80], "ordres": e["ordres"], "minimum": self.minimum(infos), "noms": NOMS,
                "rythme": e["rythme"], "possibles": self.minis(infos, e["rythme"]),
                "rythmes": {r: {**RYTHMES[r], "pas": 100 * RYTHMES[r]["pas"], "n": etages(r), "mini": self.minis(infos, r)} for r in AU_CHOIX} if self.vote else {}}

    def guet(self):
        """Pour le suivi en direct sur le téléphone : les ordres qui attendent, [["v" ou "a", prix], …], le prix de départ (d), ce qu'on tient (q) et les euros restants (e)."""
        r = []
        for k, c in self.e["cases"].items():
            o = [["v" if x["ordre"]["sens"] == "sell" else "a", float(x["ordre"]["prix"])] for x in c["et"] if x["ordre"] and x["ordre"]["id"]]
            if c["etat"] == "marche" and o:
                r.append({"k": k, "n": NOMS[k], "o": o, "d": c["niv"][self.n], "b": c["niv"][0] * (1 - self.pas), "h": c["niv"][-1], "q": sum(x["q"] for x in c["et"]), "e": c["cash"]})
        return r

    def minis(self, infos, rythme):
        """Somme minimum pour chaque crypto que le propriétaire peut cocher."""
        return {k: self.plancher(k, (infos or {}).get(f"{k}-EUR", {}), rythme) * 1.03 * 2 * etages(rythme) for k in POSSIBLES if not infos or f"{k}-EUR" in infos} if self.vote else {}
