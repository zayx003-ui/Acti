"""Un portefeuille du bot. La même classe sert à la simulation et au réel :
seul le « courtier » change (virtuel ou Revolut X)."""
import math
import time
import uuid
from decimal import ROUND_DOWN, ROUND_UP, Decimal

import strategie as S
from prive import Incertain, Refus
from revolutx import ErreurAPI

HEURE, JOUR = S.HEURE, S.JOUR
PLAFOND = 50.0        # € : le réel ne peut jamais engager plus, même par erreur de réglage
ECART_INDICE = 0.005  # le stop de Revolut X suit un prix indice : on exige qu'il soit proche
GLISSE_MAX = 0.003    # prix d'achat au pire 0,3 % au-dessus du meilleur vendeur
FINIS = {"filled", "cancelled", "rejected", "replaced"}


def _arrondi(x, pas, sens=ROUND_DOWN):
    pas = Decimal(str(pas))
    return (Decimal(repr(float(x))) / pas).to_integral_value(sens) * pas


# --- écriture des notifications. Ce qui est entre ‹ › est un montant à toi : masqué en mode discret.
def fr(x, d=2, signe=False):
    return f"{x:{'+' if signe else ''},.{d}f}".replace(",", " ").replace(".", ",")


def eu(x, signe=False):
    return "‹" + fr(x, 3 if 0.0005 <= abs(x) < 1 and abs(x * 100 - round(x * 100)) > .02 else 2, signe) + " €›"


def px(x):
    if 0 < x < .001:  # PEPE et compagnie : quatre chiffres utiles
        return fr(x, 3 - math.floor(math.log10(x))) + " €"
    return fr(x, 0 if x >= 1000 else 2 if x >= 1 else 5) + " €"


def pc(x, signe=True):
    return fr(x, 1, signe) + " %"


def _txt(d):
    return format(d, "f")


def _id(*morceaux):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "acti:" + ":".join(map(str, morceaux))))


class Virtuel:
    """Courtier de la simulation : vrais carnets et vraies bougies, argent inventé."""
    reel = False

    def __init__(self, client, frais):
        self.c, self.f = client, frais / 100

    def acheter(self, cid, paire, q, prix_max, infos):
        _, ventes = self.c.carnet(paire)
        reste, cout = float(q), 0.0
        for p, n in ventes:
            if p > float(prix_max) or reste <= 0:
                break
            x = min(reste, n)
            cout, reste = cout + x * p, reste - x
        fait = float(q) - reste
        if fait * float(prix_max) < 0.1:
            return None
        return {"quantite": fait * (1 - self.f), "paye": cout, "frais": cout * self.f, "prix": cout / fait}

    def retrouver_achat(self, cid, paire, depuis):
        return None

    def proteger(self, pos, infos):
        return "virtuelle"

    def verifier(self, pos, vu, now, infos):
        """Relit les bougies écoulées. Stop et objectif dans la même bougie : on compte le stop."""
        minutes = next(m for m in (1, 5, 15, 60) if (now - vu) / 60_000 / m < 900 or m == 60)
        pas = minutes * 60_000
        for t, o, h, l, _, _ in self.c.bougies(pos["paire"], vu - vu % pas, now, minutes):
            if t < vu:
                continue
            if l <= pos["stop"]:
                return self._vendu(pos, min(o, pos["stop"]) * 0.9995, "Stop-loss", t + pas)
            if h >= pos["objectif"]:
                return self._vendu(pos, max(o, pos["objectif"]) * 0.9995, "Objectif atteint", t + pas)
        bid = pos["dernier"]
        if bid <= pos["stop"] or bid >= pos["objectif"]:
            return self._vendu(pos, self._bid(pos), "Stop-loss" if bid <= pos["stop"] else "Objectif atteint", now)
        return None

    def _bid(self, pos):
        achats, _ = self.c.carnet(pos["paire"])
        reste, total = pos["quantite"], 0.0
        for p, n in achats:
            x = min(reste, n)
            total, reste = total + x * p, reste - x
            if reste <= 0:
                break
        return (total + reste * achats[-1][0] * 0.99) / pos["quantite"]

    def _vendu(self, pos, prix, motif, t):
        brut = pos["quantite"] * prix
        return {"recu": brut * (1 - self.f), "frais": brut * self.f, "prix": prix, "motif": motif, "t": t}

    def vendre(self, pos, motif, now, infos):
        return self._vendu(pos, self._bid(pos), motif, now)


class RevolutXReel:
    """Courtier réel. Chaque ordre porte un identifiant prévisible : on peut toujours le retrouver."""
    reel = True

    def __init__(self, prive, devise="EUR", attendre=time.sleep):
        self.p, self.devise, self.attendre = prive, devise, attendre

    # --- outils
    def _suivre(self, venue_id, essais=10):
        o = self.p.ordre(venue_id)
        for _ in range(essais):
            if o["status"] in FINIS:
                break
            self.attendre(1)
            o = self.p.ordre(venue_id)
        return o

    def _chercher(self, cid, paire, depuis):
        for o in self.p.ordres(paire, depuis - 300_000):
            if o.get("client_order_id") == cid:
                return self.p.ordre(o["id"])
        return None

    def _placer(self, cid, paire, sens, conf, depuis):
        """Place un ordre, ou retrouve celui qui porte déjà cet identifiant."""
        try:
            return self.p.ordre(self.p.placer(cid, paire, sens, conf)["venue_order_id"])
        except Refus as e:
            if "already been placed" not in str(e):
                raise
            o = self._chercher(cid, paire, depuis)
            if o is None:
                raise
            return o
        except Incertain:
            for _ in range(4):
                self.attendre(2)
                try:
                    o = self._chercher(cid, paire, depuis)
                except ErreurAPI:
                    continue
                if o:
                    return o
            raise

    @staticmethod
    def _montants(o):
        q = float(o.get("filled_quantity") or 0)
        brut = float(o.get("filled_amount") or 0) or q * float(o.get("average_fill_price") or o.get("price") or 0)
        return q, brut, float(o.get("total_fee") or 0), o.get("fee_currency") or ""

    def _achat(self, o, paire):
        q, paye, frais, dev = self._montants(o)
        if q <= 0:
            return None
        prix = paye / q
        en_crypto = dev == paire.split("-")[0]  # à l'achat, Revolut X prend ses frais en crypto
        return {"quantite": q - (frais if en_crypto else 0), "paye": paye + (0 if en_crypto else frais),
                "frais": frais * prix if en_crypto else frais, "prix": prix}

    # --- interface commune
    def acheter(self, cid, paire, q, prix_max, infos):
        if float(q) * float(prix_max) > PLAFOND:
            raise ErreurAPI("Montant au-dessus du plafond de sécurité")
        libre = self.p.soldes().get(self.devise, {}).get("libre", 0)
        if libre < float(q) * float(prix_max):
            raise ErreurAPI(f"Solde insuffisant sur Revolut X ({libre:.2f} {self.devise})")
        conf = {"limit": {"base_size": _txt(q), "price": _txt(prix_max), "time_in_force": "ioc",
                          "execution_instructions": ["allow_taker"]}}
        o = self._placer(cid, paire, "buy", conf, infos["now"])
        return self._fini(o, paire)

    def _fini(self, o, paire):
        o = self._suivre(o["id"])
        if o["status"] not in FINIS:  # un ordre immédiat ne doit jamais rester ouvert
            try:
                self.p.annuler(o["id"])
            except Refus:
                pass
            o = self._suivre(o["id"])
            if o["status"] not in FINIS:
                raise Incertain("État de l'achat inconnu")
        return self._achat(o, paire)

    def retrouver_achat(self, cid, paire, depuis):
        o = self._chercher(cid, paire, depuis)
        return self._fini(o, paire) if o else None

    def proteger(self, pos, infos):
        """Pose stop + objectif chez Revolut X et relit l'ordre. Lève une erreur si non confirmé."""
        voulu = _arrondi(pos["quantite"], infos["pas"])
        for _ in range(5):  # le solde peut mettre un instant à se mettre à jour
            q = min(voulu, _arrondi(self.p.soldes().get(pos["paire"].split("-")[0], {}).get("total", 0), infos["pas"]))
            if q == voulu:
                break
            self.attendre(1)
        if q <= 0:
            raise ErreurAPI("Aucune crypto à protéger")
        stop, but = _arrondi(pos["stop"], infos["pas_prix"]), _arrondi(pos["objectif"], infos["pas_prix"], ROUND_UP)
        for o in self.p.ordres(pos["paire"], infos["now"]):  # déjà posée lors d'un passage interrompu ?
            if o.get("client_order_id") in pos["protections"] and o["status"] not in FINIS:
                return o["id"]
        derniere = None
        for _ in range(3):
            cid = _id(pos["id"], "protection", len(pos["protections"]))
            pos["protections"].append(cid)
            try:
                o = self._placer(cid, pos["paire"], "sell", {"tpsl": {
                    "base_size": _txt(q), "take_profit": {"trigger_price": _txt(but)},
                    "stop_loss": {"trigger_price": _txt(stop)}}}, infos["now"])
                for _ in range(5):
                    if o["status"] != "pending_new":
                        break
                    self.attendre(1)
                    o = self.p.ordre(o["id"])
                bon = (o["status"] not in ("cancelled", "rejected", "pending_new")
                       and Decimal(o["quantity"]) == q
                       and Decimal((o.get("stop_loss") or {}).get("trigger_price", "0")) == stop
                       and Decimal((o.get("take_profit") or {}).get("trigger_price", "0")) == but)
                if bon:
                    return o["id"]
                derniere = ErreurAPI(f"Protection non conforme ({o['status']})")
                if o["status"] not in FINIS:
                    self.p.annuler(o["id"])
            except Refus as e:
                derniere = e
        raise derniere

    def _ventes(self, pos):
        """Ventes de cette position : celles du stop/objectif et celles du bot."""
        recu = frais = q = 0.0
        motif, t, parent = None, 0, None
        for r in self.p.ordres(pos["paire"], pos["entree"] - 60_000):
            if r.get("side") != "sell" or float(r.get("filled_quantity") or 0) <= 0:
                continue
            o = self.p.ordre(r["id"])
            cause = (o.get("triggered_by") or {}).get("reason")
            if o.get("client_order_id") not in pos["ventes"] + pos["protections"] and cause not in ("take_profit", "stop_loss"):
                continue
            n, brut, f, dev = self._montants(o)
            if brut <= 0:
                continue
            if o.get("type") == "tpsl":  # résumé de l'ordre déclenché : à ne pas compter deux fois
                parent = (n, brut, f if dev in (self.devise, "") else 0, int(o.get("updated_date") or 0))
                continue
            q, recu = q + n, recu + brut
            frais += f if dev in (self.devise, "") else 0
            t = max(t, int(o.get("updated_date") or 0))
            motif = {"take_profit": "Objectif atteint", "stop_loss": "Stop-loss"}.get(cause, motif)
        if not q and parent:
            q, recu, frais, t = parent
            proche_stop = abs(recu / q - pos["stop"]) < abs(recu / q - pos["objectif"])
            motif = "Stop-loss" if proche_stop else "Objectif atteint"
        return {"q": q, "recu": recu - frais, "frais": frais, "prix": recu / q if q else 0, "motif": motif, "t": t}

    def _solde(self, pos, infos, motif=None):
        """Vente complète ? (au grain de poussière près) -> résultat, sinon None"""
        v = self._ventes(pos)
        reste = pos["quantite"] - v["q"]
        if v["q"] <= 0 or reste * v["prix"] >= max(0.1, infos.get("min_devise") or 0) or reste > 0.05 * pos["quantite"]:
            return None
        return {**v, "motif": v["motif"] or motif or "Vente", "t": v["t"] or infos["now"]}

    def verifier(self, pos, vu, now, infos):
        o = self.p.ordre(pos["protection"]) if pos.get("protection") else None
        if o and o["status"] not in FINIS:
            return None
        fini = self._solde(pos, infos)
        if fini:
            return fini
        total = self.p.soldes().get(pos["paire"].split("-")[0], {}).get("total", 0)
        if total >= 0.95 * pos["quantite"]:
            pos["protection"] = None  # la crypto est là mais sans stop : l'appelant la protège tout de suite
            return None
        if o and o["status"] == "filled":
            raise ErreurAPI("Stop ou objectif déclenché, détail de la vente pas encore disponible")
        return {"recu": None, "frais": 0, "prix": None, "motif": "Vendue en dehors du bot", "t": now}

    def vendre(self, pos, motif, now, infos):
        if pos.get("protection"):  # libère la crypto bloquée par le stop
            try:
                self.p.annuler(pos["protection"])
            except Refus:
                pass  # déjà déclenchée ou annulée : l'état ci-dessous tranche
            if self._suivre(pos["protection"])["status"] not in FINIS:
                raise ErreurAPI("Le stop n'a pas pu être annulé : il reste en place")
            pos["protection"] = None
        for _ in range(4):
            fini = self._solde(pos, infos, motif)
            if fini:
                return fini
            base = self.p.soldes().get(pos["paire"].split("-")[0], {}).get("libre", 0)
            q = _arrondi(min(pos["quantite"] - self._ventes(pos)["q"], base), infos["pas"])
            if q <= 0:
                raise ErreurAPI("Crypto introuvable au moment de vendre")
            cid = _id(pos["id"], "vente", len(pos["ventes"]))
            pos["ventes"].append(cid)
            o = self._placer(cid, pos["paire"], "sell", {"market": {"base_size": _txt(q)}}, now)
            self._suivre(o["id"])
        raise ErreurAPI("Vente incomplète, nouvel essai au prochain passage")


def neuf(somme, now, partie=1):
    return {"somme": somme, "gagne": 0.0, "position": None, "intention": None, "trades": [], "courbe": [[now, somme]],
            "actif": False, "raison": "", "expire": None, "debut": now, "partie": partie, "vu": now}


class Compte:
    """Applique les règles à un portefeuille. `e` est son état, enregistré entre deux passages."""

    def __init__(self, nom, e, courtier, reglages, noter, prevenir, enregistrer=lambda: None):
        self.nom, self.e, self.c, self.r = nom, e, courtier, reglages
        self.noter, self.prevenir, self.enregistrer = noter, prevenir, enregistrer

    def valeur(self):
        p = self.e["position"]
        return self.e["somme"] + self.e["gagne"] + (p["quantite"] * p["dernier"] * (1 - p["taux"]) - p["paye"] if p else 0)

    def _trades(self):
        return [t for t in self.e["trades"] if t["partie"] == self.e["partie"]]

    def arreter(self, raison):
        if self.e["actif"]:
            self.e["actif"], self.e["raison"] = False, raison
            self.noter(f"{self.nom} arrêté : {raison}", "alerte")
            self.prevenir(f"🛑 {self.nom} : le bot n'achète plus", f"{raison[0].upper()}{raison[1:].rstrip('.')}. Il te reste {eu(self.valeur())}.", urgent=self.nom == "Réel")

    def interdits(self, now):
        """Pourquoi le bot n'a pas le droit d'acheter maintenant."""
        e, r, tr = self.e, [], self._trades()
        if not e["actif"]:
            r.append(e["raison"] or "Éteint")
        if e["position"] or e["intention"]:
            r.append("Une position est déjà ouverte")
        if sum(t["entree"] >= now - now % JOUR for t in tr) >= self.r["trades_jour"]:
            r.append("Nombre de trades du jour atteint")
        limite = self.r.get("perte_jour")
        if limite:
            jour = sum(t["pnl"] for t in tr if t["sortie"] >= now - now % JOUR)
            if jour <= -e["somme"] * limite / 100:
                r.append("Limite de perte du jour atteinte")
        if tr and tr[-1]["pnl"] < 0:
            n = next((i for i, t in enumerate(reversed(tr)) if t["pnl"] >= 0), len(tr))
            if now - tr[-1]["sortie"] < (24 if n >= 4 else 6) * HEURE:
                r.append(f"Repos après {n} perte{'s' if n > 1 else ''}")
        return r

    # --- vie d'une position
    def surveiller(self, now, prix, infos):
        """À chaque passage : retrouver, protéger, vendre si besoin, contrôler la perte totale."""
        e = self.e
        if e["expire"] and now >= e["expire"]:
            self.arreter("Durée maximale écoulée. Rallume-le si tu veux continuer.")
        if e["intention"]:
            self._reprendre(now, infos)
        p = e["position"]
        if p:
            i = {**infos[p["paire"]], "now": now}
            if p["paire"] in prix:
                p["dernier"] = prix[p["paire"]]["bid"]
            vendu = self.c.verifier(p, e["vu"], now, i)
            if vendu:
                self._cloturer(vendu)
            elif not p.get("protection"):
                self._proteger(p, i)
        p = e["position"]
        if p and (p.get("a_vendre") or now - p["entree"] > 96 * HEURE):
            self.vendre(p.get("a_vendre") or "Durée maximale atteinte (4 jours)", now, infos)
        e["vu"] = now
        v = self.valeur()
        if e["actif"] and v <= e["somme"] * (1 - self.r["perte_totale"] / 100):
            self.arreter(f"perte totale de {self.r['perte_totale']:g} % atteinte")
            if e["position"]:
                self.vendre("Perte totale atteinte", now, infos)
        self.pointer(now)

    def pointer(self, now):
        c = self.e["courbe"]
        c.append([now, round(self.valeur(), 6)])
        if len(c) > 3000:  # garde la forme de la courbe sans grossir sans fin
            self.e["courbe"] = c[:1500:2] + c[1500:]

    def acheter(self, d, prix, infos, now):
        """Renvoie None si l'achat est fait et protégé, sinon la raison du refus."""
        e, paire = self.e, d["paire"]
        i, t = {**infos[paire], "now": now}, prix[paire]
        milieu = (t["bid"] + t["ask"]) / 2
        if self.c.reel:
            if not t.get("indice"):
                return "Prix indice absent : le stop de Revolut X ne serait pas fiable"
            if abs(t["indice"] / milieu - 1) > ECART_INDICE:
                return "Prix Revolut X trop éloigné du marché mondial"
        if t["ask"] > d["prix"] * (1 + 0.5 * d["indicateurs"]["atr_pct"] / 100):
            return "Le prix s'est déjà trop éloigné du signal"
        budget = (min(self.valeur(), PLAFOND) if self.c.reel else self.valeur()) * self.r["part"] / 100
        if self.c.reel:
            budget = min(budget, self.c.p.soldes().get(self.c.devise, {}).get("libre", 0))
        prix_max = _arrondi(t["ask"] * (1 + GLISSE_MAX), i["pas_prix"], ROUND_UP)
        q = _arrondi(budget / float(prix_max), i["pas"])
        if q <= 0 or float(q) < i["min"] or float(q * prix_max) < max(0.1, i["min_devise"]):
            return "Somme trop petite pour cette crypto"
        e["intention"] = {"id": _id(self.nom, e["partie"], paire, d["bougie"]), "t": now, "paire": paire,
                          "stop_rel": d["stop_rel"], "objectif_rel": d["objectif_rel"], "strategie": d["strategie"],
                          "score": d["score"], "pour": d["pour"]}
        try:
            self.enregistrer()  # l'intention est sauvegardée AVANT l'ordre
        except Exception:
            e["intention"] = None
            return "Sauvegarde impossible : aucun ordre envoyé"
        try:
            a = self.c.acheter(e["intention"]["id"], paire, q, prix_max, i)
        except Incertain:
            self.noter(f"{self.nom} : réponse incertaine pour {paire}, je vérifie avant tout nouvel achat", "alerte")
            return "Réponse incertaine de Revolut X"
        except ErreurAPI:
            e["intention"] = None
            raise
        if not a:
            e["intention"] = None
            return "Aucun vendeur au bon prix"
        self._ouvrir(a, i)
        return None if e["position"] else "Achat annulé : stop impossible à poser"

    def _reprendre(self, now, infos):
        n = self.e["intention"]
        a = self.c.retrouver_achat(n["id"], n["paire"], n["t"])
        if a:
            self.noter(f"{self.nom} : achat {n['paire']} retrouvé après une coupure", "alerte")
            self._ouvrir(a, {**infos[n["paire"]], "now": now})
        elif now - n["t"] > 600_000:
            self.e["intention"] = None
            self.noter(f"{self.nom} : aucun achat {n['paire']} trouvé, rien n'a été dépensé")

    def _ouvrir(self, a, i):
        n, e = self.e["intention"], self.e
        p = e["position"] = {
            "id": n["id"], "paire": n["paire"], "strategie": n["strategie"], "score": n["score"], "pour": n["pour"],
            "entree": n["t"], "quantite": a["quantite"], "paye": a["paye"], "frais": a["frais"], "entree_prix": a["prix"],
            "dernier": a["prix"], "stop": a["prix"] * (1 - n["stop_rel"]), "objectif": a["prix"] * (1 + n["objectif_rel"]),
            "taux": a["frais"] / a["paye"] if a["paye"] else 0, "protection": None, "protections": [], "ventes": []}
        e["intention"] = None
        e["vu"] = i["now"]
        self.noter(f"{self.nom} : ACHAT {p['paire']}, {p['paye']:.2f} € à {p['entree_prix']:.6g}", "trade")
        if self._proteger(p, i):
            self.prevenir(f"🛒 {self.nom} : j'ai acheté {p['paire'].split('-')[0]}",
                          f"{eu(p['paye'])} misés à {px(p['entree_prix'])}. Je vends à {px(p['objectif'])} si ça monte ({pc(100 * n['objectif_rel'])}), "
                          f"ou à {px(p['stop'])} si ça baisse ({pc(-100 * n['stop_rel'])}).", genre="achat", paire=p["paire"])
        self.enregistrer()

    def _proteger(self, p, i):
        try:
            p["protection"] = self.c.proteger(p, i)
            return True
        except ErreurAPI as err:
            self.noter(f"{self.nom} : stop non confirmé ({err}). Je revends par sécurité.", "alerte")
            self.vendre("Stop impossible à poser", i["now"], {p["paire"]: i})
            return False

    def vendre(self, motif, now, infos):
        p = self.e["position"]
        if not p:
            return
        p["a_vendre"] = motif  # si la vente échoue, elle est retentée à chaque passage
        try:
            self._cloturer(self.c.vendre(p, motif, now, {**infos[p["paire"]], "now": now}))
        except ErreurAPI as err:
            self.noter(f"{self.nom} : vente {p['paire']} pas encore faite ({err})", "alerte")
            self.prevenir(f"⚠️ {self.nom} : vente de {p['paire'].split('-')[0]} pas encore faite",
                          "Je réessaie au prochain passage." + (" Vérifie dans l'appli Revolut X." if self.c.reel else ""), urgent=self.c.reel)
            if self.c.reel and not p.get("protection"):
                try:
                    p["protection"] = self.c.proteger(p, {**infos[p["paire"]], "now": now})
                except ErreurAPI:
                    self.noter(f"{self.nom} : {p['paire']} est SANS STOP. Vends-la dans l'appli Revolut X.", "alerte")

    def _cloturer(self, v):
        e, p = self.e, self.e["position"]
        inconnu = v["recu"] is None
        recu = p["quantite"] * p["dernier"] if inconnu else v["recu"]
        t = {k: p[k] for k in ("id", "paire", "strategie", "score", "entree", "quantite", "paye", "entree_prix", "stop", "objectif", "pour")}
        t.update(sortie=v["t"], sortie_prix=v["prix"], recu=recu, pnl=recu - p["paye"], frais=p["frais"] + v["frais"],
                 motif=v["motif"], estime=inconnu, partie=e["partie"])
        e["trades"] = (e["trades"] + [t])[-500:]
        e["gagne"] += t["pnl"]
        e["position"] = None
        self.noter(f"{self.nom} : VENTE {p['paire']}, {t['pnl']:+.3f} € net ({v['motif']})" + (" (estimation)" if inconnu else ""), "trade")
        h = (t["sortie"] - t["entree"]) / HEURE
        fin = {"Objectif atteint": "Objectif touché", "Stop-loss": "Le stop a coupé la perte" if t["pnl"] <= 0 else "Le stop a joué"}.get(v["motif"], v["motif"])
        self.prevenir(f"{'✅' if t['pnl'] > 0 else '🔻'} {self.nom} : {p['paire'].split('-')[0]} vendu, {'≈ ' if inconnu else ''}{pc(100 * t['pnl'] / t['paye'])}",
                      f"{fin} après {fr(h, 0) + ' h' if h >= 1 else 'moins d’une heure'}. Résultat : {eu(t['pnl'], True)}, frais compris. Tu en es à {eu(self.valeur())}.",
                      genre="gain" if t["pnl"] > 0 else "perte", paire=p["paire"])
        if inconnu:
            self.arreter("une position a été vendue en dehors du bot")
        self.enregistrer()
