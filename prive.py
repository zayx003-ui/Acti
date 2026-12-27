"""Accès au compte Revolut X : lecture du solde et ordres signés (Ed25519).

Règle d'or : un ordre n'est JAMAIS renvoyé à l'aveugle. En cas de doute, on
lève `Incertain` et l'appelant cherche l'ordre par son identifiant.
"""
import base64
import http.client
import json
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from revolutx import BASE, ErreurAPI


class Refus(ErreurAPI):
    """Revolut X a répondu « non » : l'action n'a pas eu lieu."""

    def __init__(self, code, message):
        super().__init__(f"Revolut X a refusé ({code}) : {message}")
        self.code = code


class Incertain(ErreurAPI):
    """Pas de réponse claire : l'ordre a peut-être été reçu."""


class ComptePrive:
    def __init__(self, cle_api, pem, base=BASE, decalage=lambda: 0, dormir=time.sleep):
        self.cle = cle_api.strip()
        cle = load_pem_private_key(pem.strip().replace("\\n", "\n").encode(), None)
        if not isinstance(cle, Ed25519PrivateKey):
            raise ValueError("la clé privée n'est pas au format Ed25519")
        self._prive, self.base, self._decalage = cle, base, decalage
        self._chemin = urllib.parse.urlsplit(base).path
        self._verrou, self._dormir = threading.Lock(), dormir

    def _appel(self, methode, chemin, params=None, corps=None):
        query = "&".join(f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in sorted((params or {}).items()))
        texte = json.dumps(corps, separators=(",", ":")) if corps is not None else ""
        lecture = methode == "GET"
        for essai in range(4 if lecture else 1):
            ts = str(int(time.time() * 1000 + self._decalage()))
            message = ts + methode + self._chemin + chemin + query + texte
            req = urllib.request.Request(
                self.base + chemin + ("?" + query if query else ""), data=texte.encode() if texte else None, method=methode,
                headers={"X-Revx-API-Key": self.cle, "X-Revx-Timestamp": ts, "Accept": "application/json",
                         "X-Revx-Signature": base64.b64encode(self._prive.sign(message.encode())).decode(),
                         "Content-Type": "application/json", "User-Agent": "ACTI/2.0"})
            try:
                with self._verrou:
                    self._dormir(0.12)
                    with urllib.request.urlopen(req, timeout=20) as r:
                        brut = r.read()
                return json.loads(brut) if brut else {}
            except urllib.error.HTTPError as e:
                try:
                    msg = json.loads(e.read()).get("message", "")
                except (ValueError, AttributeError, OSError):
                    msg = ""
                if lecture and (e.code == 429 or e.code >= 500) and essai < 3:
                    self._dormir(2 ** essai)
                    continue
                if e.code >= 500:
                    raise (ErreurAPI if lecture else Incertain)(f"Revolut X en panne ({e.code})") from e
                raise Refus(e.code, msg[:200]) from e
            except (urllib.error.URLError, http.client.HTTPException, socket.timeout, OSError, ValueError) as e:
                if lecture and essai < 3:
                    self._dormir(2 ** essai)
                    continue
                raise (ErreurAPI if lecture else Incertain)(f"Revolut X ne répond pas : {type(e).__name__}") from e
        raise ErreurAPI("Revolut X ne répond pas")

    # --- lecture
    def soldes(self):
        r = self._appel("GET", "/1.0/balances")
        r = r.get("data", []) if isinstance(r, dict) else r
        return {x["currency"]: {"libre": float(x["available"]), "total": float(x.get("total") or x["available"])} for x in r}

    def frais(self):
        """(maker, taker) en %, ou None si le barème est illisible."""
        for g in self._appel("GET", "/1.0/configuration/fees/tiers").get("data", []):
            if g.get("type") == "spot" and g.get("tiers"):
                n = g.get("current_tier") or 0
                t = next((x for x in g["tiers"] if x.get("tier") == n), g["tiers"][min(n, len(g["tiers"]) - 1)])
                return 100 * float(t["maker_fee"]), 100 * float(t["taker_fee"])
        return None

    def ordre(self, venue_id):
        return self._appel("GET", f"/1.0/orders/{venue_id}")["data"]

    def ordres(self, paire, depuis):
        """Tous les ordres de la paire, actifs puis terminés, depuis `depuis` (ms)."""
        actifs, fin = [], int(time.time() * 1000 + self._decalage())
        actifs += self._pages("/1.0/orders/active", {"symbols": paire})
        d = int(depuis)
        while d < fin:  # l'API limite chaque recherche à 7 jours
            z = min(d + 6 * 86_400_000, fin)
            actifs += self._pages("/1.0/orders/historical", {"symbols": paire, "start_date": d, "end_date": z})
            d = z
        return actifs

    def _pages(self, chemin, params):
        sortie, curseur = [], None
        for _ in range(20):
            r = self._appel("GET", chemin, {**params, **({"cursor": curseur} if curseur else {})})
            sortie += r.get("data", [])
            curseur = (r.get("metadata") or {}).get("next_cursor")
            if not curseur:
                break
        return sortie

    # --- écriture
    def placer(self, client_id, paire, sens, configuration):
        return self._appel("POST", "/1.0/orders", corps={
            "client_order_id": client_id, "symbol": paire, "side": sens, "order_configuration": configuration})["data"]

    def annuler(self, venue_id):
        self._appel("DELETE", f"/1.0/orders/{venue_id}")
