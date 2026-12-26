"""Client des données PUBLIQUES de Revolut X (aucune clé, aucun ordre possible).

Doc : https://developer.revolut.com/docs/api/revolut-x-crypto-exchange
Limite officielle : 1 requête par seconde et par point d'accès public.
"""
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://revx.revolut.com/api"
HEURE = 3_600_000


class ErreurAPI(Exception):
    pass


def _nombre(x):
    """Texte -> nombre. Vide ou absent -> None (jamais de valeur inventée)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


class RevolutX:
    def __init__(self, base=BASE, pause=1.1, region="EEA"):
        self.base, self.pause, self.region = base, pause, region
        self._verrou = threading.Lock()
        self._dernier = 0.0

    def _get(self, chemin, **params):
        params = {k: v for k, v in params.items() if v is not None}
        params["region"] = self.region
        url = f"{self.base}{chemin}?{urllib.parse.urlencode(params, safe=',')}"
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "ACTI-simulation/1.0"})
        for essai in range(4):
            with self._verrou:
                attente = self._dernier + self.pause - time.monotonic()
                if attente > 0:
                    time.sleep(attente)
                self._dernier = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 429 and essai < 3:  # Retry-After est en millisecondes
                    ms = _nombre(e.headers.get("Retry-After")) or 2000
                    time.sleep(min(max(ms / 1000, 1), 60))
                    continue
                if e.code >= 500 and essai < 3:
                    time.sleep(2 ** essai)
                    continue
                detail = e.read()[:200].decode("utf-8", "replace")
                raise ErreurAPI(f"Revolut X a répondu {e.code} : {detail}") from e
            except (urllib.error.URLError, OSError, ValueError) as e:
                if essai < 2:
                    time.sleep(2 ** essai)
                    continue
                raise ErreurAPI(f"Connexion à Revolut X impossible : {e}") from e
        raise ErreurAPI("Revolut X : trop de requêtes, réessai plus tard")

    def paires(self):
        brut = self._get("/1.0/public/configuration/pairs")
        brut = brut.get("data", brut)
        lignes = brut.items() if isinstance(brut, dict) else ((f"{p['base']}/{p['quote']}", p) for p in brut)
        sortie = {}
        for nom, p in lignes:
            if not isinstance(p, dict) or p.get("status") != "active":
                continue
            sortie[nom.replace("/", "-")] = {
                "pas": p.get("base_step") or "0.00000001",
                "pas_prix": p.get("quote_step") or "0.01",
                "min": _nombre(p.get("min_order_size")) or 0.0,
                "min_devise": _nombre(p.get("min_order_size_quote")) or 0.0,
            }
        if not sortie:
            raise ErreurAPI("Liste des paires vide ou illisible")
        return sortie

    def prix(self, symboles):
        """-> (heure serveur en ms ou None, {paire: {bid, ask, ...}})"""
        r = self._get("/1.0/public/tickers", symbols=",".join(symboles))
        sortie = {}
        for t in r.get("data", []):
            bid, ask = _nombre(t.get("bid")), _nombre(t.get("ask"))
            if not bid or not ask or bid <= 0 or ask < bid:
                continue  # donnée incohérente : on l'ignore
            sortie[str(t.get("symbol", "")).replace("/", "-")] = {
                "bid": bid, "ask": ask,
                "indice": _nombre(t.get("index_price")),
                "var24": _nombre(t.get("price_change_24h")),
                "vol24": _nombre(t.get("quote_volume_24h")),
                "haut24": _nombre(t.get("high_24h")), "bas24": _nombre(t.get("low_24h")),
            }
        return _nombre((r.get("metadata") or {}).get("timestamp")), sortie

    def carnet(self, symbole, niveaux=50):
        d = self._get(f"/2.0/public/order-book/{symbole}", limit=niveaux).get("data", {})

        def cote(nom, inverse):
            n = [(_nombre(x.get("price")), _nombre(x.get("quantity"))) for x in d.get(nom, [])]
            return sorted(((p, q) for p, q in n if p and q and p > 0 and q > 0), reverse=inverse)
        achats, ventes = cote("bids", True), cote("asks", False)
        if not achats or not ventes or achats[0][0] > ventes[0][0]:
            raise ErreurAPI(f"Carnet {symbole} vide ou incohérent")
        return achats, ventes

    def bougies(self, symbole, depuis, jusqua, minutes=60):
        """Bougies [t, o, h, l, c, v] triées, sans doublon, clôturées avant `jusqua`."""
        pas = minutes * 60_000
        trouve = {}
        debut = depuis
        while debut < jusqua:
            fin = min(debut + 900 * pas, jusqua)
            r = self._get(f"/1.0/public/candles/{symbole}", interval=minutes, since=int(debut), until=int(fin))
            for b in r.get("data", []):
                v = [_nombre(b.get(k)) for k in ("start", "open", "high", "low", "close", "volume")]
                if None in v[:5]:
                    continue
                t, o, h, l, c = int(v[0]), *v[1:5]
                if l <= 0 or l > min(o, c) or h < max(o, c):
                    continue  # bougie impossible
                if depuis <= t and t + pas <= jusqua:
                    trouve[t] = [t, o, h, l, c, v[5] or 0.0]
            debut = fin
        return [trouve[t] for t in sorted(trouve)]
