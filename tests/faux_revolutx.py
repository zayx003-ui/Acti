"""Faux Revolut X local : vérifie les signatures, tient un solde, exécute les ordres et tombe en panne sur demande."""
import base64
import json
import threading
import uuid
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

H = 3_600_000
FRAIS = D("0.0009")


class Bourse:
    def __init__(self, bougies, now, publique, eur="2.00"):
        self.b, self.now, self.cle = bougies, now, publique  # {paire: bougies}
        self.soldes = {"EUR": [D(eur), D(0)]}  # libre, bloqué
        self.ordres, self.force, self.pannes, self.recus = {}, {}, set(), []
        self.bloques = {}
        self.hasard = None  # fonction qui dit si cet appel tombe en panne

    def px(self, p):
        if p in self.force:
            return D(str(self.force[p]))
        x = self.b[p][(self.now - self.b[p][0][0]) // H]
        return D(str(round(x[1] + (x[4] - x[1]) * (self.now % H) / H, 2)))

    reserve = D(0)  # part bloquée en plus du prix d'un achat en attente (frais possibles)

    def _s(self, dev):
        return self.soldes.setdefault(dev, [D(0), D(0)])

    def _executer(self, o, q, prix):
        base = o["symbol"].split("/")[0]
        brut = (q * prix).quantize(D("0.00000001"))
        o.update(filled_quantity=str(q), leaves_quantity=str(D(o["quantity"]) - q), filled_amount=str(brut),
                 average_fill_price=str(prix), status="filled" if q == D(o["quantity"]) else "cancelled", updated_date=self.now)
        if o["side"] == "buy":
            f = (q * FRAIS).quantize(D("0.00000001"), "ROUND_UP")
            self._s("EUR")[0] -= brut
            self._s(base)[0] += q - f
            o.update(total_fee=str(f), fee_currency=base)
        else:
            f = (brut * FRAIS).quantize(D("0.00000001"), "ROUND_UP")
            self._s("EUR")[0] += brut - f
            o.update(total_fee=str(f), fee_currency="EUR")

    def placer(self, c):
        if any(o["client_order_id"] == c["client_order_id"] for o in self.ordres.values()):
            return 400, {"message": "Order with this client order id has already been placed"}
        p, sens, conf = c["symbol"], c["side"], c["order_configuration"]
        base, (genre, x) = p.split("-")[0], next(iter(conf.items()))
        o = {"id": str(uuid.uuid4()), "client_order_id": c["client_order_id"], "symbol": p.replace("-", "/"), "side": sens,
             "type": genre, "quantity": x["base_size"], "filled_quantity": "0", "leaves_quantity": x["base_size"], "status": "new",
             "time_in_force": x.get("time_in_force", "gtc"), "execution_instructions": [], "created_date": self.now, "updated_date": self.now}
        q, prix = D(x["base_size"]), self.px(p)
        if genre == "limit" and o["time_in_force"] == "gtc":
            return self._en_attente(o, x, q, prix, sens, base)
        if genre == "tpsl" and "refus_stop" in self.pannes:
            return 400, {"message": "TPSL not supported"}
        if sens == "sell":
            s = self._s(base)
            if s[0] < q:
                return 400, {"message": "Insufficient balance"}
            if genre == "tpsl":
                s[0] -= q
                s[1] += q
                if x.get("take_profit"):
                    o["take_profit"] = {**x["take_profit"], "type": "market"}
                o["stop_loss"] = {**x["stop_loss"], "type": "market"}
            else:
                s[0] -= q
                self._executer(o, q, prix * D("0.9998"))
        else:
            ask = prix * D("1.0002")
            if self._s("EUR")[0] < q * ask:
                return 400, {"message": "Insufficient balance"}
            if D(x["price"]) >= ask:
                part = D("0.6") if "partiel" in self.pannes else D(1)
                self._executer(o, (q * part).quantize(D("0.00000001")), ask)
            else:
                o["status"] = "cancelled"
        self.ordres[o["id"]] = o
        return 200, {"data": {"venue_order_id": o["id"], "client_order_id": o["client_order_id"], "state": o["status"]}}

    def _en_attente(self, o, x, q, prix, sens, base):
        """Ordre à cours limité qui reste dans le carnet. Il bloque les euros ou la crypto. 0 % de frais s'il attend."""
        if q * D(x["price"]) < D("0.1"):
            return 400, {"message": "Order size too small"}
        if "refus_ordres" in self.pannes:
            return 400, {"message": "Trading not allowed"}
        o["price"], o["execution_instructions"] = x["price"], x["execution_instructions"]
        limite, dev = D(x["price"]), "EUR" if sens == "buy" else base
        croise = limite >= prix * D("1.0002") if sens == "buy" else limite <= prix * D("0.9998")
        cout = self.bloques[o["id"]] = q * limite * (1 + self.reserve) if sens == "buy" else q
        if self._s(dev)[0] < cout:
            return 400, {"message": "Insufficient balance"}
        if croise and "post_only" in x["execution_instructions"]:
            o["status"] = "cancelled"
        elif croise:
            if sens == "sell":
                self._s(base)[0] -= q
            self._executer(o, q, prix * D("1.0002" if sens == "buy" else "0.9998"))
        else:
            self._s(dev)[0] -= cout
            self._s(dev)[1] += cout
        self.ordres[o["id"]] = o
        return 200, {"data": {"venue_order_id": o["id"], "client_order_id": o["client_order_id"], "state": o["status"]}}

    def passer_par(self, p, bas, haut):
        """Le prix visite cette fourchette : les ordres en attente dépassés de la moitié de l'écart sont servis, à leur prix, sans frais."""
        for o in list(self.ordres.values()):
            if o["type"] != "limit" or o["status"] != "new" or o["symbol"].replace("/", "-") != p:
                continue
            limite, q, base = D(o["price"]), D(o["quantity"]), p.split("-")[0]
            if o["side"] == "buy" and D(str(bas)) * D("1.0002") < limite:
                self._s("EUR")[1] -= self.bloques[o["id"]]
                self._s("EUR")[0] += self.bloques[o["id"]] - q * limite
                self._s(base)[0] += q
            elif o["side"] == "sell" and D(str(haut)) * D("0.9998") > limite:
                self._s(base)[1] -= q
                self._s("EUR")[0] += q * limite
            else:
                continue
            o.update(filled_quantity=str(q), leaves_quantity="0", filled_amount=str(q * limite), average_fill_price=str(limite), status="filled", total_fee="0", fee_currency="EUR", updated_date=self.now)

    def bouger(self, p, prix):
        """Change le prix et déclenche les stops/objectifs, comme la vraie plateforme."""
        avant = float(self.px(p))
        self.force[p] = prix
        self.passer_par(p, min(avant, prix), max(avant, prix))
        for o in list(self.ordres.values()):
            if o["type"] != "tpsl" or o["status"] != "new" or o["symbol"].replace("/", "-") != p:
                continue
            c = "take_profit" if o.get("take_profit") and prix >= float(o["take_profit"]["trigger_price"]) else \
                "stop_loss" if prix <= float(o["stop_loss"]["trigger_price"]) else None
            if c:
                q = D(o["quantity"])
                self._s(p.split("-")[0])[1] -= q
                e = {**o, "id": str(uuid.uuid4()), "client_order_id": str(uuid.uuid4()), "type": "market",
                     "triggered_by": {"reason": c, c: o[c]}, "created_date": self.now}
                e.pop("take_profit", None), e.pop("stop_loss")
                self._executer(e, q, D(str(prix)) * D("0.9998"))
                self.ordres[e["id"]] = e
                o.update(status="filled", updated_date=self.now)

    def servir(self, port=0):
        moi = self

        class R(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def rep(self, code, corps=None):
                x = b"" if corps is None else json.dumps(corps).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(x)))
                self.end_headers()
                self.wfile.write(x)

            def tout(self):
                u = urlsplit(self.path)
                corps = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                if moi.hasard and "/public/" not in u.path and moi.hasard():  # panne avant d'avoir rien fait
                    return self.rep(503, {"message": "down"})
                if "tout" in moi.pannes:
                    return self.rep(503, {"message": "down"})
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                if "/public/" in u.path:
                    return self.publique(u.path, q)
                try:
                    ts = self.headers["X-Revx-Timestamp"]
                    moi.cle.verify(base64.b64decode(self.headers["X-Revx-Signature"]),
                                   (ts + self.command + u.path + u.query + corps).encode())
                except Exception:
                    return self.rep(401, {"message": "Invalid signature"})
                f = u.path.split("/api/1.0/")[1]
                moi.recus.append((self.command, f, corps))
                if f == "balances":
                    return self.rep(200, [{"currency": k, "available": str(a), "reserved": str(b), "total": str(a + b)}
                                          for k, (a, b) in moi.soldes.items()])
                if f == "configuration/fees/tiers":
                    return self.rep(200, {"data": [{"type": "spot", "current_tier": None, "tiers": [
                        {"tier": 0, "maker_fee": "0", "taker_fee": "0.0009"}]}]})
                if f == "orders":
                    code, r = moi.placer(json.loads(corps))
                    genre = next(iter(json.loads(corps)["order_configuration"]))
                    if moi.hasard and moi.hasard():  # reçu, mais la réponse se perd
                        return self.rep(504, {"message": "timeout"})
                    if "reponse_perdue" in moi.pannes and genre == "limit":  # reçu et exécuté, mais la réponse n'arrive pas
                        moi.pannes.discard("reponse_perdue")
                        return self.rep(504, {"message": "timeout"})
                    return self.rep(code, r)
                if f in ("orders/active", "orders/historical"):
                    if "historique" in moi.pannes:
                        return self.rep(503, {"message": "down"})
                    act = f.endswith("active")
                    return self.rep(200, {"data": [o for o in moi.ordres.values() if (o["status"] == "new") == act
                                                   and o["symbol"].replace("/", "-") == q["symbols"]], "metadata": {}})
                o = moi.ordres.get(f.split("/")[1])
                if not o:
                    return self.rep(404, {"message": "not found"})
                if self.command == "DELETE":
                    if o["status"] != "new":
                        return self.rep(400, {"message": "not active"})
                    o["status"] = "cancelled"
                    achat = o["type"] == "limit" and o["side"] == "buy"
                    s, n = moi._s("EUR" if achat else o["symbol"].split("/")[0]), moi.bloques[o["id"]] if achat else D(o["quantity"])
                    s[0] += n
                    s[1] -= n
                    return self.rep(204)
                return self.rep(200, {"data": o})

            def publique(self, chemin, q):
                if chemin.endswith("/pairs"):
                    return self.rep(200, {p.replace("-", "/"): {"base_step": "0.00000001", "quote_step": "0.01", "min_order_size": "0.00000001",
                                                                "min_order_size_quote": "0.1", "status": "active"} for p in moi.b})
                if chemin.endswith("/tickers"):
                    return self.rep(200, {"data": [{"symbol": p.replace("-", "/"), "bid": str(moi.px(p) * D("0.9998")), "ask": str(moi.px(p) * D("1.0002")),
                                                    "index_price": str(moi.px(p) * D(str(getattr(moi, "ecart", 1))))} for p in q["symbols"].split(",")],
                                          "metadata": {"timestamp": moi.now}})
                p = chemin.split("/")[-1]
                if "/order-book/" in chemin:
                    x = moi.px(p)
                    return self.rep(200, {"data": {"asks": [{"price": str(x * D("1.0002")), "quantity": "50"}],
                                                   "bids": [{"price": str(x * D("0.9998")), "quantity": "50"}]}})
                a, z, pas = int(q["since"]), int(q["until"]), int(q["interval"]) * 60_000
                if pas == H:
                    d = [x for x in moi.b[p] if a <= x[0] <= z and x[0] <= moi.now]
                else:
                    d = [[t, *[float(moi.px(p))] * 4, 1] for t in range(a, min(z, moi.now), pas)]
                return self.rep(200, {"data": [dict(zip(("start", "open", "high", "low", "close", "volume"), x)) for x in d]})
            do_GET = do_POST = do_DELETE = tout
        s = ThreadingHTTPServer(("127.0.0.1", port), R)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.serveur = s
        return f"http://127.0.0.1:{s.server_address[1]}/api"
