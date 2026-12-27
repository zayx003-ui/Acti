"""Un petit Revolut X inventé, pour la grille en argent virtuel. Il ne connaît ni clé, ni compte : rien ici ne peut envoyer un vrai ordre.

Il parle comme `prive.ComptePrive`, si bien que la grille virtuelle tourne avec exactement le même code que la vraie. Ses prix sont
les vrais : un ordre en attente est servi quand le prix l'a dépassé de la moitié de l'écart achat-vente, dans les bougies écoulées.
"""
import uuid

from prive import Refus

FINIS = ("filled", "cancelled", "rejected")


def neuf(somme, now):
    return {"soldes": {"EUR": [somme, 0.0]}, "ordres": {}, "vu": now}


class CompteVirtuel:
    def __init__(self, e, client, taker=0.09):
        self.e, self.client, self.taker, self.prix, self.now = e, client, taker / 100, {}, e["vu"]

    def _s(self, k):
        return self.e["soldes"].setdefault(k, [0.0, 0.0])

    def avancer(self, prix, now):
        """Rejoue ce qui s'est passé depuis le dernier passage."""
        self.prix, self.now, vu = prix, now, self.e["vu"]
        for paire in {o["paire"] for o in self.e["ordres"].values() if o["status"] == "new"}:
            t = prix.get(paire)
            if not t:
                continue
            m = next(m for m in (1, 5, 15, 60) if (now - vu) / 60_000 / m < 800 or m == 60)
            b = [x for x in self.client.bougies(paire, vu - vu % (m * 60_000), now, m) if x[0] >= vu]
            demi = (t["ask"] - t["bid"]) / (t["ask"] + t["bid"])
            for x in [*b, [now, 0, t["bid"], t["ask"], 0]]:  # le prix du moment compte aussi
                direct = x[0] == now
                for o in self.e["ordres"].values():
                    if o["status"] != "new" or o["paire"] != paire:
                        continue
                    limite = float(o["price"])
                    if o["side"] == "buy" and x[3] * (1 if direct else 1 + demi) < limite or o["side"] == "sell" and x[2] * (1 if direct else 1 - demi) > limite:
                        self._servir(o, limite, 0, x[0])
        self.e["vu"] = now
        self.e["ordres"] = {k: o for k, o in self.e["ordres"].items() if o["status"] == "new" or now - o["updated_date"] < 2 * 86_400_000}

    def _servir(self, o, prix, frais, t):
        base, q = o["paire"].split("-")[0], float(o["quantity"])
        brut = q * prix
        if o["bloque"]:
            self._s("EUR" if o["side"] == "buy" else base)[1] -= brut if o["side"] == "buy" else q
        else:
            self._s("EUR" if o["side"] == "buy" else base)[0] -= brut if o["side"] == "buy" else q
        if o["side"] == "buy":
            self._s(base)[0] += q * (1 - frais)
        else:
            self._s("EUR")[0] += brut * (1 - frais)
        o.update(status="filled", filled_quantity=str(q), filled_amount=str(brut), average_fill_price=str(prix), updated_date=t, bloque=False,
                 total_fee=str((q if o["side"] == "buy" else brut) * frais), fee_currency=base if o["side"] == "buy" else "EUR")

    # ------------------------------------------------------------ mêmes questions qu'au vrai compte
    def soldes(self):
        return {k: {"libre": a, "total": a + b} for k, (a, b) in self.e["soldes"].items()}

    def ordre(self, ident):
        return self.e["ordres"][ident]

    def ordres(self, paire, depuis):
        return [o for o in self.e["ordres"].values() if o["paire"] == paire]

    def _pages(self, chemin, params):
        return [o for o in self.ordres(params["symbols"], 0) if o["status"] == "new"]

    def placer(self, cid, paire, sens, conf):
        if any(o["client_order_id"] == cid for o in self.e["ordres"].values()):
            raise Refus(400, "Order with this client order id has already been placed")
        genre, x = next(iter(conf.items()))
        t, base = self.prix[paire], paire.split("-")[0]
        o = {"id": str(uuid.uuid4()), "client_order_id": cid, "paire": paire, "symbol": paire.replace("-", "/"), "side": sens, "type": genre, "quantity": x["base_size"], "price": x.get("price"),
             "status": "cancelled", "filled_quantity": "0", "updated_date": self.now, "bloque": False}
        q, marche = float(x["base_size"]), t["ask"] if sens == "buy" else t["bid"]
        limite = float(x.get("price") or marche)
        dispo, cout = self._s("EUR" if sens == "buy" else base), q * limite if sens == "buy" else q
        if dispo[0] < cout * (1 - 1e-9):
            raise Refus(400, "Insufficient balance")
        self.e["ordres"][o["id"]] = o
        if limite >= marche if sens == "buy" else limite <= marche:
            if "post_only" not in x.get("execution_instructions", []):
                self._servir(o, marche, self.taker, self.now)
        elif x.get("time_in_force") == "gtc":
            dispo[0] -= cout
            dispo[1] += cout
            o.update(status="new", bloque=True)
        return {"venue_order_id": o["id"], "state": o["status"]}

    def annuler(self, ident):
        o = self.e["ordres"][ident]
        if o["status"] != "new":
            raise Refus(400, "not active")
        base, q = o["paire"].split("-")[0], float(o["quantity"])
        s, n = self._s("EUR" if o["side"] == "buy" else base), q * float(o["price"]) if o["side"] == "buy" else q
        s[0] += n
        s[1] -= n
        o.update(status="cancelled", bloque=False, updated_date=self.now)
