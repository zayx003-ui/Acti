"""Mode actif et Mode lent, en argent inventé ou en réel. Chaque crypto a sa petite case, avec le même moteur d'ordres que le bot.

Actif : achète de petits creux sur plusieurs cryptos, objectif et stop serrés, posés chez Revolut X dès l'achat.
Lent  : Bitcoin et Ether, une décision par jour (moyenne de 100 jours), avec un stop de secours large.
Le réel est toujours livré éteint : seule la personne l'allume. Un seul programme réel à la fois.
"""
import garde
import labo_actif as A
import labo_lent as L
import strategie as S
from compte import Compte, eu, neuf
from revolutx import ErreurAPI

HEURE, JOUR = S.HEURE, S.JOUR
MAX_REEL = 5.0       # € : ces modes sont un essai, le réel ne peut pas aller plus haut
SIM = 100.0
DUREE_REEL = 100     # jours
LOIN = 1e18          # « pas d'objectif »
MODES = {
    "actif": {"nom": "Mode actif", "paires": ["BTC", "ETH", "SOL", "XRP"], "perte": 25, "variante": "large", "ecart": 0.20},
    "lent": {"nom": "Mode lent", "paires": ["BTC", "ETH"], "perte": 40, "stop": 0.20}}
GENRES = {"sim": "simulation", "reel": "réel"}


class Case(Compte):
    """Une crypto, une petite somme. Les arrêts sont annoncés par la poche, pas par chaque case."""

    def __init__(self, nom, e, courtier, noter, prevenir, enregistrer, duree):
        super().__init__(nom, e, courtier, {"part": 100, "perte_totale": 99, "trades_jour": 6, "perte_jour": None}, noter, prevenir, enregistrer)
        self.duree = duree

    def arreter(self, raison):
        self.e["actif"], self.e["raison"] = False, raison

    def pointer(self, now):
        self.e["courbe"] = []


class Poches:
    def __init__(self, e, sim, reel, noter, prevenir, enregistrer):
        self.racine, self.e = e, e.setdefault("poches", {})
        self.courtiers = {"sim": sim, "reel": reel}
        self.noter, self.prevenir, self.enregistrer = noter, prevenir, enregistrer

    # --- état
    def poche(self, mode, genre):
        return self.e.get(f"{mode}.{genre}")

    def cases(self, mode, genre):
        p = self.poche(mode, genre)
        if not p:
            return []
        v = A.VARIANTES[MODES[mode]["variante"]] if mode == "actif" else None
        return [Case(f"{MODES[mode]['nom']} {GENRES[genre]}", c, self.courtiers[genre], self.noter, self.prevenir, self.enregistrer, v[4] if v else None) for c in p["cases"].values()]

    def valeur(self, mode, genre):
        return sum(c.valeur() for c in self.cases(mode, genre))

    def tient(self, mode, genre):
        p = self.poche(mode, genre)
        return bool(p and any(c["position"] or c["intention"] for c in p["cases"].values()))

    def reel_occupe(self):
        """Nom du mode réel qui tourne ou qui tient encore quelque chose."""
        return next((MODES[m]["nom"] for m in MODES if (self.poche(m, "reel") or {}).get("actif") or self.tient(m, "reel")), None)

    def paires_utiles(self):
        return {f"{x}-EUR" for m in MODES for g in GENRES if (self.poche(m, g) or {}).get("actif") or self.tient(m, g) for x in MODES[m]["paires"]}

    # --- boutons
    def allumer(self, mode, genre, somme, prix, infos, now):
        if mode not in MODES or genre not in GENRES:
            raise ValueError("Mode inconnu")
        a, z = (1, MAX_REEL) if genre == "reel" else (10, 100_000)
        if isinstance(somme, bool) or not isinstance(somme, (int, float)) or not a <= somme <= z:
            raise ValueError(f"Somme : entre {a:g} et {z:g} €")
        ancien = self.poche(mode, genre)
        if ancien and ancien["actif"]:
            raise ValueError("Ce mode est déjà allumé")
        if self.tient(mode, genre):  # il tient encore quelque chose : on reprend sans rien remettre à zéro
            ancien.update(actif=True, raison="", expire=now + DUREE_REEL * JOUR if genre == "reel" else None)
            self._propager(ancien)
            return ancien
        if genre == "reel":
            if not self.courtiers["reel"]:
                raise ValueError("La clé Revolut X n'est pas configurée")
            libre = self.courtiers["reel"].p.soldes().get("EUR", {}).get("libre", 0)
            if libre < somme:
                raise ValueError(f"Il y a {libre:.2f} € libres sur Revolut X pour {somme:g} € demandés".replace(".", ","))
        possibles = [f"{x}-EUR" for x in MODES[mode]["paires"] if f"{x}-EUR" in prix and f"{x}-EUR" in infos]
        mini = lambda p: 1.1 * max(0.1, infos[p]["min_devise"], infos[p]["min"] * prix[p]["ask"])
        n = next((k for k in range(len(possibles), 0, -1) if sum(mini(p) <= somme / k for p in possibles) >= k), 0)
        if not n:
            raise ValueError("Somme trop petite : Revolut X refuserait les ordres")
        choix = [p for p in possibles if mini(p) <= somme / n][:n]
        tour = (ancien or {}).get("tour", 0) + 1
        p = self.e[f"{mode}.{genre}"] = {
            "actif": True, "raison": "", "somme": float(somme), "debut": now, "tour": tour, "jour": 0, "courbe": [[now, float(somme)]],
            "expire": now + DUREE_REEL * JOUR if genre == "reel" else None, "vieux": ((ancien or {}).get("vieux", []) + [t for c in (ancien or {"cases": {}})["cases"].values() for t in c["trades"]])[-200:],
            "cases": {x: {**neuf(somme / n, now, tour), "bloque": False} for x in choix}}
        self._propager(p)
        return p

    @staticmethod
    def _propager(p):
        for c in p["cases"].values():
            c["actif"], c["raison"] = p["actif"], p["raison"]

    def eteindre(self, mode, genre, raison, vendre=False):
        p = self.poche(mode, genre)
        if not p:
            return
        p["actif"], p["raison"] = False, raison
        self._propager(p)
        if vendre:
            for c in p["cases"].values():
                if c["position"]:
                    c["position"]["a_vendre"] = raison

    def eteindre_reel(self, raison, vendre):
        for m in MODES:
            if self.poche(m, "reel"):
                self.eteindre(m, "reel", raison, vendre)

    # --- à chaque passage
    def surveiller(self, now, prix, infos, ventes=False):
        """Relit chaque position. -> première erreur en réel, s'il y en a une."""
        souci = None
        for m in MODES:
            for g in GENRES:
                p = self.poche(m, g)
                if not p or not (p["actif"] or self.tient(m, g)):
                    continue
                if g == "reel" and not self.courtiers["reel"]:
                    souci = souci or "clé absente alors qu'un mode réel est allumé"
                    continue
                for c in self.cases(m, g):
                    if ventes and not (c.e["position"] or {}).get("a_vendre"):
                        continue
                    try:
                        c.surveiller(now, prix, infos)
                    except Exception as err:
                        self.noter(f"{c.nom} : {err if isinstance(err, ErreurAPI) else type(err).__name__}", "alerte")
                        if g == "reel":
                            souci = souci or f"{c.nom} : position pas contrôlée"
                if ventes:
                    continue
                dehors = next((c["raison"] for c in p["cases"].values() if p["actif"] and not c["actif"]), None)
                v = self.valeur(m, g)
                if dehors:
                    self._stopper(m, g, dehors, False, v)
                elif p["actif"] and p["expire"] and now >= p["expire"]:
                    self._stopper(m, g, "Fin des 100 jours. Rallume-le si tu veux continuer.", False, v)
                elif p["actif"] and v <= p["somme"] * (1 - MODES[m]["perte"] / 100):
                    self._stopper(m, g, f"Perte de {MODES[m]['perte']} % atteinte", True, v)
                p["courbe"].append([now, round(v, 5)])
                if len(p["courbe"]) > 1500:
                    p["courbe"] = p["courbe"][:700:2] + p["courbe"][700:]
        return souci

    def _stopper(self, m, g, raison, vendre, v):
        self.eteindre(m, g, raison, vendre)
        nom = f"{MODES[m]['nom']} {GENRES[g]}"
        self.noter(f"{nom} arrêté : {raison}", "alerte")
        self.prevenir(f"🛑 {nom} : arrêté", f"{raison.rstrip('.')}. Il restait {eu(v)}.", urgent=g == "reel")

    def _acheter(self, c, paire, stop, objectif, f_prix, atr, bougie, prix, infos, now, vu, douteux, genre, pour):
        if genre == "reel" and not self.courtiers["reel"]:
            return "Clé absente"
        if douteux:
            return douteux[0]
        x, limite = prix[paire], MODES["actif"]["ecart"] if objectif < 1 else None
        if limite and 100 * (x["ask"] / x["bid"] - 1) > limite:
            return "Écart achat-vente trop grand pour ce mode"
        non = garde.interdits(c.e, c.r, c._trades(), now)
        if non:
            return non[0]
        t = c.e["trades"]
        if t and now - t[-1]["sortie"] < 900_000:  # laisse à Revolut X le temps de clore la vente d'avant
            return "Vente trop récente"
        d = {"paire": paire, "bougie": bougie, "prix": f_prix, "stop_rel": stop, "objectif_rel": objectif, "strategie": genre, "score": 0, "pour": pour, "indicateurs": {"atr_pct": atr}}
        return c.acheter(d, prix, infos, now, vu)

    def actif(self, series, donnees, cible, prix, infos, now, vu):
        """Une fois par heure, juste après l'analyse."""
        creux, but, stop, filtre, _ = A.VARIANTES[MODES["actif"]["variante"]]
        btc = series.get("BTC-EUR")
        if not btc or now % HEURE > 40 * 60_000:
            return
        for g in GENRES:
            p = self.poche("actif", g)
            if not p or not p["actif"] or p.get("heure") == cible:
                continue
            p["heure"] = cible
            for paire, c in zip(p["cases"], self.cases("actif", g)):
                f = series.get(paire)
                if not f or f["t"][-1] != cible or paire not in prix or c.e["position"] or c.e["intention"]:
                    continue
                i = len(f["t"]) - 1
                if A.signal(f, i, btc["t1j"][-1], creux, filtre):
                    self._essai(c, paire, stop, but, f["c"][i], 100 * f["atr"][i] / f["c"][i], cible, prix, infos, now, vu, donnees.get(paire), g, ["Petit creux qui remonte", "Aucune tendance en chute"])

    def lent(self, jours, prix, infos, now, vu):
        """Une fois par jour. `jours(crypto)` = bougies quotidiennes terminées."""
        jour = now // JOUR
        for g in GENRES:
            p = self.poche("lent", g)
            if not p or p["jour"] == jour or not (p["actif"] or self.tient("lent", g)):
                continue
            b = {x: jours(x.split("-")[0]) for x in p["cases"]}
            if any(not x or x[-1][0] != (jour - 1) * JOUR or len(x) < 150 or x[-1][0] - x[0][0] != (len(x) - 1) * JOUR for x in b.values()):
                return  # un jour manque : on ne décide pas
            fini = True
            for paire, c in zip(p["cases"], self.cases("lent", g)):
                veut = L.positions(b[paire], "moyenne", 100, False)[-1] > 0
                if not veut:
                    c.e["bloque"] = False
                    if c.e["position"]:
                        c.vendre("La hausse est finie", now, infos)
                elif not c.e["position"] and not c.e["intention"] and p["actif"]:
                    if c.e["trades"] and c.e["trades"][-1]["motif"] == "Stop-loss" and not c.e.get("vu_stop") == c.e["trades"][-1]["id"]:
                        c.e["bloque"], c.e["vu_stop"] = True, c.e["trades"][-1]["id"]
                    if c.e["bloque"]:
                        continue  # stop touché : on attend que la règle sorte, puis revienne
                    non = self._essai(c, paire, MODES["lent"]["stop"], LOIN, prix[paire]["ask"], 5, jour * JOUR, prix, infos, now, vu, None, g, ["Au-dessus de sa moyenne de 100 jours"])
                    fini = fini and not non
            if fini or now % JOUR > 6 * HEURE:  # un refus passager : on réessaie jusqu'à 6 h, puis on attend demain
                p["jour"] = jour

    def _essai(self, c, *a):
        try:
            non = self._acheter(c, *a)
        except Exception as err:
            non = str(err) if isinstance(err, ErreurAPI) else type(err).__name__
        if non:
            self.noter(f"{c.nom} : pas d'achat {a[0].split('-')[0]} ({non})")
        return non

    # --- page
    def vue(self, prix):
        s = {"max_reel": MAX_REEL, "sim": SIM, "liste": {}}
        for m, x in MODES.items():
            for g in GENRES:
                p = self.poche(m, g)
                if not p:
                    continue
                cs, pas = p["cases"].values(), max(1, len(p["courbe"]) // 250)
                tr = sorted(p["vieux"] + [t for c in cs for t in c["trades"]], key=lambda t: -t["sortie"])
                ici = [t for c in cs for t in c["trades"]]
                s["liste"][f"{m}.{g}"] = {
                    **{k: p[k] for k in ("actif", "raison", "somme", "debut", "expire", "jour")}, "valeur": self.valeur(m, g), "paires": list(p["cases"]), "perte": x["perte"],
                    "courbe": p["courbe"][::pas] + p["courbe"][-1:], "nb": len(ici), "gagnants": sum(t["pnl"] > 0 for t in ici), "frais": sum(t["frais"] for t in ici),
                    "pos": [{**{k: c["position"][k] for k in ("paire", "entree", "paye", "entree_prix", "stop")}, "objectif": c["position"]["objectif"] if c["position"]["objectif"] < 1e15 else None,
                             "protege": bool(c["position"].get("protection")), "gain": c["position"]["quantite"] * c["position"]["dernier"] * (1 - c["position"]["taux"]) - c["position"]["paye"]} for c in cs if c["position"]],
                    "trades": [{k: t[k] for k in ("paire", "sortie", "pnl", "paye", "motif")} for t in tr[:40]]}
        return s
