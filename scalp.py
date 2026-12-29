"""Le scalping : SuperTrend dit BUY ou SELL. Par défaut, c'est la personne qui appuie sur BUY.

Le bot n'achète que dans deux cas : la personne vient de toucher BUY, ou elle a allumé le mode Auto (éteint au départ, elle seule peut l'allumer).
En Auto, il achète au PROCHAIN passage en BUY, jamais à un BUY déjà là, puis recommence après chaque vente tant que c'est allumé. Il ne mise jamais
plus que la somme choisie, et ce que l'Auto a perdu n'est pas remis : au pire, l'Auto perd cette somme, pas plus.
Dans les deux cas, il faut que SuperTrend soit en BUY sur les prix de Revolut X, et que la Garde ne dise pas non. Un stop est posé tout de suite chez Revolut X, sur la ligne verte ; il monte avec elle, jamais l'inverse.
Une crypto utilisée par la grille n'est pas proposée : chacune garde ses ordres et sa crypto, sans se gêner.
"""
from decimal import Decimal

import garde
from compte import FINIS, GLISSE_MAX, ROUND_UP, SANS_OBJECTIF, Compte, _arrondi, _id, eu, fr, neuf
from prive import Refus
from revolutx import ErreurAPI

CRYPTOS = {"BTC": "Bitcoin", "ETH": "Ether", "SOL": "Solana", "XRP": "XRP", "BNB": "BNB", "LTC": "Litecoin"}
MINUTES = (5, 15, 30)
PERIODE, FACTEUR = 10, 3.0   # réglages habituels de SuperTrend
MIN, HISTOIRE = 1.0, 400     # € minimum ; bougies lues
FRAICHEUR = 5 * 60_000       # un appui sur BUY ne vaut plus rien après 5 minutes
GLISSE_VU = .01              # ni si le prix est monté de plus de 1 % depuis l'appui
AUTO_MINUTES = 15            # le mode Auto ne marche qu'avec ces bougies
AUTO_FRAIS = 45 * 60_000     # au-delà, un BUY est trop vieux pour l'Auto : il attend le suivant
RAPPEL, RAPPEL_DE = 90, 8    # Auto allumé : un rappel toutes les 90 minutes, de 8 h à minuit


def supertrend(b):
    """Bougies finies [t, o, h, l, c, …] -> [[sens, ligne], …]. Même calcul que l'indicateur : vraie amplitude moyenne de Wilder sur 10 bougies, × 3."""
    r, atr, somme, bas, haut, sens = [], None, 0.0, None, None, 1
    for i, (_, _, h, l, c, *_) in enumerate(b):
        avant = b[i - 1][4] if i else c
        v = max(h - l, abs(h - avant), abs(l - avant)) if i else h - l
        somme += v
        atr = somme / PERIODE if i == PERIODE - 1 else None if atr is None else atr + (v - atr) / PERIODE
        if atr is None:
            r.append(None)
            continue
        m, b1, h1 = (h + l) / 2, bas, haut
        bas, haut = m - FACTEUR * atr, m + FACTEUR * atr
        b1, h1 = bas if b1 is None else b1, haut if h1 is None else h1
        if avant > b1:
            bas = max(bas, b1)
        if avant < h1:
            haut = min(haut, h1)
        sens = 1 if sens < 0 and c > h1 else -1 if sens > 0 and c < b1 else sens
        r.append([sens, bas if sens > 0 else haut])
    return r


def lire(b, minutes, now):
    """Où en est SuperTrend à la dernière bougie finie. None si les prix manquent."""
    pas = minutes * 60_000
    if len(b) < 60 or now - b[-1][0] > 5 * pas:
        return None
    s = supertrend(b)
    n = len(s) - 1
    while n > PERIODE and s[n - 1][0] == s[-1][0]:
        n -= 1
    return {"sens": s[-1][0], "ligne": s[-1][1], "depuis": b[n][0] + pas, "prix": b[-1][4], "prix0": b[n][4]}


def reserve(grille):
    """Euros que la grille compte utiliser et qui ne sont pas déjà bloqués par ses ordres : le scalping n'y touche pas."""
    r = 0.0
    for c in grille.e["cases"].values():
        if grille.e["actif"] or c["etat"] != "repos":
            bloque = sum(float(x["ordre"]["q"]) * float(x["ordre"]["prix"]) for x in c["et"] if x["ordre"] and x["ordre"]["id"] and x["ordre"]["sens"] == "buy")
            r += max(0.0, c["cash"] - bloque)
    return r


def vide(now):
    return {**neuf(0, now, "scalp"), "minutes": 15}


class Scalp(Compte):
    _auto = None  # heure d'allumage de l'Auto qui vient d'acheter
    duree = None  # pas de vente à la montre : le stop et SuperTrend décident

    def bilan(self):
        return ""

    def occupe(self):
        """La crypto tenue, ou en cours d'achat."""
        p = self.e["position"] or self.e["intention"]
        return p["paire"].split("-")[0] if p else None

    # --- mode Auto
    def mise(self):
        """Ce que l'Auto peut miser : la somme choisie, moins ce qu'il a perdu en tout depuis qu'il est allumé. Jamais plus que la somme choisie."""
        a = self.e["auto"]
        return int(100 * min(a["somme"], a["somme"] + a["cum"]) + 1e-6) / 100

    def eteindre(self, raison):
        """Le bot peut éteindre l'Auto. Il ne l'allume jamais."""
        a = self.e.get("auto")
        if a:
            self.e["auto"] = None
            self.noter(f"Scalper : Auto éteint. {raison}", "alerte")
            self.prevenir("⏹️ Auto éteint", f"{raison} Rallume-le dans Scalper si tu veux continuer.", paire=f"{a['k']}-EUR")

    def a_prendre(self, lu, now):
        """Un BUY que l'Auto peut prendre : arrivé après l'allumage, pas déjà pris, et encore frais."""
        a = self.e["auto"]
        return lu["sens"] > 0 and lu["depuis"] > max(a["t"], a["vu"]) and now - lu["depuis"] <= AUTO_FRAIS

    def rappeler(self, now, heure):
        """`heure` : minutes depuis minuit, à Paris. Un rappel à 8 h, 9 h 30, 11 h… jusqu'à 23 h, seulement si l'Auto est allumé."""
        a, n = self.e.get("auto"), (heure - 60 * RAPPEL_DE) // RAPPEL
        if not a or n < 0:
            return
        debut = now - (heure - 60 * RAPPEL_DE - n * RAPPEL) * 60_000 - now % 60_000  # l'heure prévue de ce rappel
        if a.get("rappel", 0) >= debut or a["t"] > debut - 30 * 60_000:
            return
        a["rappel"] = now
        nom, p = CRYPTOS[a["k"]], self.e["position"]
        self.prevenir(f"🔁 Rappel : l'Auto est allumé sur {nom}", f"{a['n']} trade{'s' if a['n'] > 1 else ''} depuis que tu l'as allumé, {eu(a['cum'], True)}. "
                      + ("Un trade est en cours." if p else "J'attends le prochain BUY.") + " Pour l'éteindre : ACTI, Scalper.", paire=f"{a['k']}-EUR")

    def acheter(self, ident, k, minutes, somme, now, t, prix_t, i, lu, auto=None):
        e, paire = self.e, f"{k}-EUR"
        non = garde.refus(t, now, prix_t)
        if non:
            raise ValueError(f"{non}. Rien n'a été acheté")
        if not lu["ligne"] < t["bid"] * .999:
            raise ValueError("Le prix est déjà sur la ligne : rien n'a été acheté")
        prix_max = _arrondi(t["ask"] * (1 + GLISSE_MAX), i["pas_prix"], ROUND_UP)
        q = _arrondi(somme / float(prix_max), i["pas"])
        if float(q) < i["min"] or float(q) * t["bid"] < max(.1, i.get("min_devise") or 0) * 1.05:
            raise ValueError("Somme trop petite pour cette crypto")
        e["minutes"] = minutes
        e["intention"] = {"id": _id("scalp", ident), "paire": paire, "strategie": "supertrend", "score": None, "pour": [], "t": now, "ligne": lu["ligne"], "minutes": minutes,
                          "stop_rel": 0, "objectif_rel": SANS_OBJECTIF * 1e6, "prevu": t["ask"], "auto": auto}
        try:
            self.enregistrer()  # sauvegardé AVANT l'ordre
        except Exception as err:
            e["intention"] = None
            raise ValueError("Sauvegarde impossible : aucun ordre envoyé") from err
        try:
            a = self.c.acheter(e["intention"]["id"], paire, q, prix_max, {**i, "now": now})
        except Refus:
            e["intention"] = None
            raise
        if not a:
            e["intention"] = None
            raise ValueError("Aucun vendeur au bon prix : rien n'a été acheté")
        self._ouvrir(a, {**i, "now": now})

    def _ouvrir(self, a, i):
        n = self.e["intention"]
        n["stop_rel"], self._auto = max(.002, 1 - n["ligne"] / a["prix"]), n.get("auto")
        super()._ouvrir(a, i)
        if self.e["position"]:
            self.e["position"]["minutes"] = n["minutes"]

    def _proteger(self, p, i):
        p.setdefault("auto", self._auto)  # avant de poser le stop : s'il est refusé, la vente de secours doit être comptée
        bon = super()._proteger(p, i)
        if not bon and p.get("auto"):  # sans stop possible, recommencer tout seul serait dangereux
            self.eteindre("Le stop n'a pas pu être posé.")
        return bon

    def _cloturer(self, v):
        a, p = self.e.get("auto"), self.e["position"]
        if a and p.get("auto") == a["t"]:  # compté avant, pour être enregistré en même temps que la vente
            a["cum"], a["n"] = round(a["cum"] + (p["quantite"] * p["dernier"] if v["recu"] is None else v["recu"]) - p["paye"], 6), a["n"] + 1
        super()._cloturer(v)

    def suivre(self, now, prix, infos, lu):
        """À chaque passage : la ligne est montée, le stop monte ; SuperTrend dit SELL, on vend. `lu` peut manquer : le stop, lui, est chez Revolut X."""
        p = self.e["position"]
        if p and lu and not p.get("a_vendre"):
            bid = prix.get(p["paire"], {}).get("bid", 0)
            if lu["sens"] < 0:
                p["a_vendre"] = "SuperTrend est passé en SELL"
            elif p["stop"] * 1.001 < lu["ligne"] < bid * .999 and p.get("protection"):
                self._remonter(p, lu["ligne"])
        self.surveiller(now, prix, infos)

    def _remonter(self, p, ligne):
        """Retire l'ancien stop ; `surveiller` pose le nouveau aussitôt. Coupé entre les deux, le passage suivant le repose."""
        try:
            self.c.p.annuler(p["protection"])
        except Refus:
            return  # il vient de se déclencher : la suite le verra
        if self.c._suivre(p["protection"])["status"] == "cancelled":
            p["protection"], p["stop"] = None, ligne

    def vue(self, possibles, libre, now):
        e, p = self.e, self.e["position"]
        pos = None
        if p:
            pos = {**{x: p[x] for x in ("paye", "entree_prix", "stop", "entree", "quantite", "dernier")}, "k": p["paire"].split("-")[0], "minutes": p.get("minutes", 15), "protege": bool(p.get("protection")),
                   "vente": bool(p.get("a_vendre")), "auto": bool(p.get("auto")), "gain": p["quantite"] * p["dernier"] * (1 - p["taux"]) - p["paye"]}
        t, a = e["trades"], e.get("auto")
        return {"auto": a and {**{x: a[x] for x in ("k", "somme", "t", "vu", "cum", "n")}, "mise": self.mise(), "lu": a.get("lu")}, "possibles": possibles, "noms": CRYPTOS, "minutes": MINUTES, "min": MIN, "max": garde.PLAFOND, "libre": libre, "pos": pos, "cherche": self.occupe() if not p else None,
                "gagne": e["gagne"], "nb": len(t), "gagnants": sum(x["pnl"] > 0 for x in t),
                "trades": [{x: y[x] for x in ("paire", "entree", "sortie", "pnl", "paye", "motif")} for y in t[:-9:-1]]}
