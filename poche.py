"""Fin du Mode actif et du Mode lent, retirés le 27/12/2026 à la demande du propriétaire.

Plus rien ne s'achète ici. Ce fichier reste pour une seule raison : si un de ces modes tenait encore quelque chose
en réel au moment du retrait, on ne l'abandonne pas. Son stop est relu à chaque passage, jusqu'à la vente.
"""
from compte import Compte
from revolutx import ErreurAPI

NOMS = {"actif": "Mode actif", "lent": "Mode lent"}
RETIRE = "Mode retiré de l'appli"


class Case(Compte):
    """Une crypto, une petite somme."""

    def __init__(self, nom, e, courtier, noter, prevenir, enregistrer, duree):
        super().__init__(nom, e, courtier, {"part": 100, "perte_totale": 99, "trades_jour": 6, "perte_jour": None}, noter, prevenir, enregistrer)
        self.duree = duree

    def arreter(self, raison):
        self.e["actif"], self.e["raison"] = False, raison

    def pointer(self, now):
        self.e["courbe"] = []


class Poches:
    def __init__(self, e, reel, noter, prevenir, enregistrer):
        self.e, self.courtier = e.setdefault("poches", {}), reel
        self.noter, self.prevenir, self.enregistrer = noter, prevenir, enregistrer

    def retirer(self):
        """Une fois : l'argent inventé disparaît, le réel n'achète plus. Une position réelle garde son stop."""
        for k in [k for k in self.e if k.endswith(".sim")]:
            del self.e[k]
        for k, p in self.e.items():
            if p["actif"]:
                p["actif"], p["raison"] = False, RETIRE
                for c in p["cases"].values():
                    c["actif"], c["raison"] = False, RETIRE
                suite = "Ce qu'il tient garde son stop. Tu peux le vendre depuis l'accueil." if self.tient(k) else "Il ne tenait rien."
                self.noter(f"{NOMS[k.split('.')[0]]} réel arrêté : {RETIRE.lower()}", "alerte")
                self.prevenir(f"{NOMS[k.split('.')[0]]} réel : arrêté", f"Le mode est retiré de l'appli. {suite}")

    def cases(self, k):
        nom = f"{NOMS[k.split('.')[0]]} réel"
        return [Case(nom, c, self.courtier, self.noter, self.prevenir, self.enregistrer, 96 if k.startswith("actif") else None) for c in self.e[k]["cases"].values()]

    def tient(self, k):
        return any(c["position"] or c["intention"] for c in self.e[k]["cases"].values())

    def restes(self):
        return [k for k in self.e if k.endswith(".reel") and self.tient(k)]

    def reel_occupe(self):
        return next((NOMS[k.split(".")[0]] for k in self.restes()), None)

    def vendre(self, raison):
        for k in self.restes():
            for c in self.e[k]["cases"].values():
                if c["position"]:
                    c["position"]["a_vendre"] = raison

    def surveiller(self, now, prix, infos, ventes=False):
        """Relit chaque position qui reste. -> première erreur, s'il y en a une."""
        souci = None
        for k in self.restes():
            if not self.courtier:
                return "clé absente alors qu'une position réelle est ouverte"
            for c in self.cases(k):
                if ventes and not (c.e["position"] or {}).get("a_vendre"):
                    continue
                try:
                    c.surveiller(now, prix, infos)
                except Exception as err:
                    self.noter(f"{c.nom} : {err if isinstance(err, ErreurAPI) else type(err).__name__}", "alerte")
                    souci = souci or f"{c.nom} : position pas contrôlée"
        return souci

    def vue(self):
        r = []
        for k in self.restes():
            for c in self.e[k]["cases"].values():
                p = c["position"]
                if p:
                    r.append({"mode": NOMS[k.split(".")[0]], **{x: p[x] for x in ("paire", "paye", "entree_prix", "stop")}, "protege": bool(p.get("protection")),
                              "vente": bool(p.get("a_vendre")), "gain": p["quantite"] * p["dernier"] * (1 - p["taux"]) - p["paye"]})
        return r
