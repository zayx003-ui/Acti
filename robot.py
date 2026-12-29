"""Un passage du bot sur GitHub : la grille, en vrai argent, et tout ce que montre la page.

python robot.py ETAT_CHIFFRE DOSSIER_SITE
Tout ce qui sort d'ici est chiffré avec le secret ACTI_MDP. Les journaux de GitHub
étant publics, on n'y écrit jamais de montant, de position ni de message d'erreur détaillé.
"""
import base64
import gzip
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

import actus
import controle
import grille
import ia
import poche
import scalp
import strategie as S
from compte import PLAFOND, Compte, RevolutXReel, eu, fr, neuf, pc, px
from prive import ComptePrive
from revolutx import BASE, ErreurAPI, RevolutX

HEURE, JOUR = S.HEURE, S.JOUR
CLASSIQUES = ["BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "DOGE", "LINK", "AVAX", "LTC", "DOT"]
# Ajoutées le 26/12/2026 parmi les paires en euros les plus échangées de Revolut X. Le bot n'achète que Bitcoin et Ether : le reste est montré.
UNIVERS = CLASSIQUES + ["SUI", "HYPE", "NEAR", "PEPE", "AAVE", "ENA", "ICP", "ALGO", "XLM", "BCH", "ONDO", "FET", "HBAR",
                        "TON", "DASH", "STX", "INJ", "ATOM", "UNI", "APT", "ARB", "POL", "RENDER", "TIA", "TRX", "VVV", "STRK",
                        "SPX", "ETC", "TRUMP", "MAGIC"]  # les 4 dernières le 27/12/2026 : sur 23 restantes, les seules avec un écart et des échanges corrects
TOUR = 3  # une crypto seulement surveillée est réanalysée toutes les 3 heures, chacune son tour
TOURS, MINI = 600_000, 14
APK = 13  # version de l'appli Android attendue par la page (voir Principale.VERSION)
NTFY = "https://ntfy.sh"
PAGE = "https://zayx003-ui.github.io/Acti/"
DUREE_REEL = 100  # jours avant extinction automatique du réel
FORT = 8  # % en 24 h : au-delà, on prévient
BORNES = {"somme": (4, PLAFOND, "Somme"), "perte_totale": (10, 60, "Perte totale")}
DEPART = {"somme": 5, "perte_totale": 25, "cryptos": list(CLASSIQUES), "grille": list(grille.CRYPTOS), "rythme": "calme"}
FOLLE = "PEPE"  # scalping en argent virtuel : tout se passe dans la page, jamais ici
NOTE = {**S.DEFAUT, **S.PROFILS["equilibre"]}  # réglage unique de la note sur 100, qui n'est plus qu'une information


# ------------------------------------------------------------- chiffrement
def cle_de(mdp, sel):
    return PBKDF2HMAC(SHA256(), 32, sel, TOURS).derive(mdp.encode())


class Coffre:
    """Une seule dérivation de clé par passage ; un nouveau nonce à chaque message."""

    def __init__(self, mdp):
        self.mdp, self.sel = mdp, os.urandom(16)
        self._cles = {}

    def _cle(self, sel):
        if sel not in self._cles:
            self._cles[sel] = cle_de(self.mdp, sel)
        return self._cles[sel]

    def fermer(self, clair, usage):
        iv = os.urandom(12)
        return self.sel + iv + AESGCM(self._cle(self.sel)).encrypt(iv, clair, usage)

    def ouvrir(self, bloc, usage):
        return AESGCM(self._cle(bloc[:16])).decrypt(bloc[16:28], bloc[28:], usage)


b64 = lambda x: base64.b64encode(x).decode()


class Cede(Exception):
    """Quelqu'un attend : on arrête de lire de simples informations."""


def attend_derriere():
    """Un autre passage attend-il que celui-ci finisse ? Au moindre doute, non."""
    depot, cle = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_TOKEN")
    if not depot or not cle:
        return False
    try:
        q = urllib.request.Request(f"https://api.github.com/repos/{depot}/actions/workflows/bot.yml/runs?event=workflow_dispatch&per_page=5",
                                   headers={"Authorization": "Bearer " + cle, "Accept": "application/vnd.github+json", "User-Agent": "ACTI/2.0"})
        with urllib.request.urlopen(q, timeout=5) as r:
            return any(x["status"] in ("pending", "queued") for x in json.load(r)["workflow_runs"])
    except Exception:
        return False


class Robot:
    def __init__(self, etat, client, prive=None, horloge=None, attendre=time.sleep, enregistrer=lambda e: None):
        self._horloge = horloge or (lambda: time.time() * 1000)
        self.decalage = 0
        self.client, self.attendre = client, attendre
        now = self.now()
        self.e = etat or {
            "version": 3, "reglages": dict(DEPART), "decisions": {}, "heure_faite": 0, "journal": [], "commandes": [],
            "notif": {"cle": b64(os.urandom(32)), "n": 0, "liste": []}, "semaine": "", "reel": neuf(DEPART["somme"], now), "solde": None, "taker": S.DEFAUT["frais"], "erreurs": {}}
        self.prix, self.infos, self.series, self.probleme, self.dispo, self.brut = {}, {}, {}, "", {}, {}
        self.file_attente, self._cede, self._vu_file, self._infos_t = lambda: False, False, -1e9, 0
        self.prix_t = None
        self.passe = {}  # bougies horaires déjà lues aux passages d'avant : {paire: [début demandé, bougies]}
        sauver = lambda: enregistrer(self.e)
        self.prive = prive
        courtier = RevolutXReel(prive, attendre=attendre) if prive else None
        self.agitation = {}
        self._migrer(now)
        self.ancien = Compte("Ancienne règle", self.e["reel"], courtier, self.e["reglages"], self.noter, self.prevenir, sauver)
        self.poches = poche.Poches(self.e, courtier, self.noter, self.prevenir, sauver)
        self.poches.retirer()
        self.grille = grille.Grille(self.e["grille"], self.e["reglages"], courtier, self.noter, self.prevenir, sauver, self.e["taker"])
        self.scalp = scalp.Scalp("Scalping", self.e.setdefault("scalp", scalp.vide(now)), courtier, self.e["reglages"], self.noter, self.prevenir, sauver)

    def _migrer(self, now):
        """27/12/2026 : plus d'argent inventé, et la grille remplace l'ancienne règle. Elle reste éteinte tant que la personne ne l'allume pas."""
        e = self.e
        if "sim" in e:  # Pépite ne rajeunit pas : on garde seulement le nombre de trades vécus
            e["vecu"] = len(e["sim"].get("trades") or [])
        for k in ("sim", "somme_sim", "lent", "main", "memoire", "signaux", "attentes", "test", "but", "preuve_libre", "essai"):
            e.pop(k, None)
        e.get("buts", {}).pop("sim", None)
        e["reglages"] = {k: v for k, v in {**DEPART, **e["reglages"]}.items() if k in DEPART}
        e["reglages"]["grille"] = [k for k in grille.POSSIBLES if k in e["reglages"]["grille"]] or list(grille.CRYPTOS)
        e["reglages"]["perte_totale"] = max(e["reglages"]["perte_totale"], BORNES["perte_totale"][0])
        if "grille" not in e:
            e["grille"] = grille.neuve(e["reglages"]["somme"], now, e["reel"]["partie"], e["reglages"]["grille"], e["reglages"]["rythme"])
            if e["reel"]["actif"]:
                e["reel"].update(actif=False, raison="Remplacée par la grille")
                self.noter("L'ancienne règle n'achète plus : la grille la remplace. Elle attend que tu l'allumes.", "alerte")
                self.prevenir("🔁 La grille remplace l'ancienne règle", "Elle joue avec ton vrai argent. Elle est éteinte : elle ne fera rien tant que tu ne l'allumes pas.")

    def now(self):
        return int(self._horloge() + self.decalage)

    def noter(self, texte, niveau="info"):
        self.e["journal"] = ([[self.now(), niveau, texte]] + self.e["journal"])[:300]

    def nuit(self):
        """Vrai entre 22 h et 8 h si le silence est demandé : le message arrive, mais sans bruit."""
        h = datetime.fromtimestamp(self.now() / 1000, ZoneInfo("Europe/Paris")).hour
        return bool(self.e.get("silence")) and (h >= 22 or h < 8)

    def prevenir(self, titre, texte, canal="bot", urgent=False, genre="info", paire=None):
        clair, cache = (lambda x: re.sub("[‹›]", "", x)), (lambda x: re.sub("‹.*?›", "•••", x))
        n = self.e["notif"]
        n["n"] += 1
        n["liste"] = (n["liste"] + [{"n": n["n"], "t": self.now(), "titre": clair(titre), "texte": clair(texte), "canal": canal, "urgent": urgent,
                                    "genre": genre, "k": paire.split("-")[0] if paire else None, "muet": self.nuit() and not urgent, "courbe": self._petite(paire),
                                    "discret": [cache(titre), cache(texte)]}])[-30:]

    def _petite(self, paire):
        """Prix des 48 dernières heures, pour dessiner la courbe dans la notification. Données publiques."""
        c = [v for v in (self.e.get("courbes", {}).get(paire) or {}).get("c", [])[-48:] if v]
        return c[::2] if len(c) > 10 else None

    def panne(self, ou, err):
        """Note une panne, une seule fois toutes les 6 h pour le même message."""
        texte = str(err) if isinstance(err, (ErreurAPI, ValueError)) else f"erreur interne {type(err).__name__}: {err}"
        self.e["erreurs"] = {k: t for k, t in self.e["erreurs"].items() if self.now() - t < 6 * HEURE}
        if ou + texte not in self.e["erreurs"]:
            self.e["erreurs"][ou + texte] = self.now()
            self.noter(f"{ou} : {texte}", "alerte")
        return texte

    # --------------------------------------------------------------- réglages
    def regler(self, n):
        r = dict(self.e["reglages"])
        for k, (a, z, nom) in BORNES.items():
            if k in n:
                x = n[k]
                if isinstance(x, bool) or not isinstance(x, (int, float)) or not a <= x <= z:
                    raise ValueError(f"{nom} : entre {a:g} et {z:g}")
                r[k] = round(float(x), 2)
        if "cryptos" in n:
            r["cryptos"] = [c for c in UNIVERS if c in n["cryptos"]]
            if not r["cryptos"]:
                raise ValueError("Choisis au moins une crypto")
        if "grille" in n:
            r["grille"] = [c for c in grille.POSSIBLES if c in n["grille"]]
            if not r["grille"]:
                raise ValueError("Il faut au moins une crypto dans la grille")
        if "rythme" in n:
            if n["rythme"] not in grille.AU_CHOIX:
                raise ValueError("Rythme inconnu")
            r["rythme"] = n["rythme"]
        g, avant = self.grille, self.e["reglages"]
        if self.scalp.occupe() in r["grille"]:
            raise ValueError(f"Tu scalpes {scalp.CRYPTOS[self.scalp.occupe()]} en ce moment. Vends d'abord, puis ajoute-la à la grille")
        if self._auto_k() in r["grille"]:
            raise ValueError(f"L'Auto du Scalper utilise {scalp.CRYPTOS[self._auto_k()]}. Éteins-le d'abord, puis ajoute-la à la grille")
        if any(r[k] != avant[k] for k in ("somme", "grille", "rythme")):
            if g.e["actif"] or g.occupee():
                raise ValueError("Arrête d'abord la grille pour changer sa somme, ses cryptos ou son rythme")
            g.choisir(r["grille"], r["somme"], r["rythme"])
        self.e["reglages"].update(r)
        self.noter("Réglages enregistrés")
        return "Réglages enregistrés"

    # -------------------------------------------------------------- commandes
    def commander(self, c):
        """Ordres venus de la page. Chaque commande ne sert qu'une fois, pendant 30 minutes."""
        if any(x["id"] == c["id"] for x in self.e["commandes"]):
            return
        try:
            if abs(self.now() - c["t"]) > 1_800_000:
                raise ValueError("Commande trop ancienne, recommence")
            ok, texte = True, getattr(self, "_c_" + c["type"], self._inconnue)(c)
        except (ValueError, KeyError, TypeError, ErreurAPI) as err:
            ok, texte = False, str(err)
        self.e["commandes"] = (self.e["commandes"] + [{"id": c["id"], "t": self.now(), "ok": ok, "texte": texte, "type": str(c["type"])[:20]}])[-80:]

    def _inconnue(self, c):
        raise ValueError("Commande inconnue")

    def _c_regler(self, c):
        return self.regler(c["reglages"])

    def _c_grille_on(self, c):
        """Seule façon d'allumer le vrai argent. La page demande le mot de passe juste avant."""
        g, somme = self.grille, self.e["reglages"]["somme"]
        if g.e["actif"]:
            raise ValueError("La grille est déjà allumée")
        if g.occupee():
            raise ValueError("La grille finit de vendre. Réessaie dans quelques minutes")
        if self.ancien.e["position"] or self.ancien.e["intention"] or self.poches.reel_occupe():
            raise ValueError("L'ancienne règle tient encore de la crypto. Vends-la d'abord, depuis l'accueil")
        if self.scalp.occupe() in g.e["cases"]:
            raise ValueError("Tu scalpes une crypto de la grille. Vends d'abord")
        if self._auto_k() in g.e["cases"]:
            raise ValueError("L'Auto du Scalper utilise une crypto de la grille. Éteins-le d'abord")
        if not self.prive:
            raise ValueError("La clé Revolut X n'est pas encore configurée")
        if not self.infos:
            self.lire_marche()
        g.prix_du_moment(self.prix)
        if somme < g.minimum(self.infos):
            raise ValueError(f"Il faut au moins {fr(g.minimum(self.infos))} € : un ordre minimum par étage. Change la somme dans Réglages")
        libre = self.lire_solde()
        if libre < somme:
            raise ValueError(f"Pas possible : {fr(libre)} € disponibles sur Revolut X pour {fr(somme)} € demandés")
        elan = c.get("elan") is True
        if elan and g.e["rythme"] != "calme":
            raise ValueError("Commencer sans attendre : seulement avec environ 2 trades par jour")
        g.allumer(somme, self.now(), DUREE_REEL, elan)
        self.noter(f"Grille allumée pour {DUREE_REEL} jours", "trade")
        self.prevenir(f"🟢 La grille est allumée pour {DUREE_REEL} jours", f"Elle joue avec {eu(somme)} au maximum. Tu peux tout arrêter quand tu veux.")
        return "La grille est allumée, elle commence sans attendre" if elan else "La grille est allumée"

    def _c_grille_elan(self, c):
        """Grille déjà allumée, qui attend le vote : elle peut commencer tout de suite. La page demande le mot de passe juste avant."""
        g = self.grille
        if not g.e["actif"]:
            raise ValueError("La grille est éteinte. Allume-la d'abord")
        if g.e["rythme"] != "calme":
            raise ValueError("Commencer sans attendre : seulement avec environ 2 trades par jour")
        l = [k for k, x in g.e["cases"].items() if x["etat"] == "repos" and not g.oui(k) and x["motif"] != "Prix sorti par le bas"]
        if not l:
            raise ValueError("Rien à lancer : la grille joue déjà, ou elle vient de couper une perte et attend le vote")
        for k in l:
            g.e["cases"][k]["elan"] = 1
        self.noter("La grille commence sans attendre le vote", "trade")
        return "La grille commence sans attendre"

    def _c_grille_prolonger(self, c):
        """Repousse l'extinction. N'allume jamais une grille éteinte."""
        if not self.grille.e["actif"]:
            raise ValueError("La grille est éteinte : il n'y a rien à prolonger")
        self.grille.e.update(expire=self.now() + DUREE_REEL * JOUR, rappel=False)
        self.noter(f"Grille prolongée de {DUREE_REEL} jours", "trade")
        return f"La grille est prolongée de {DUREE_REEL} jours"

    # ---- scalping : la personne appuie, le bot exécute
    def scalpables(self):
        return [k for k in scalp.CRYPTOS if k not in self.grille.e["cases"] and k not in self.e["reglages"]["grille"] and (not self.infos or f"{k}-EUR" in self.infos)]

    def _supertrend(self, k, minutes):
        now = self.now()
        return scalp.lire(self.client.bougies(f"{k}-EUR", now - scalp.HISTOIRE * minutes * 60_000, now, minutes), minutes, now)

    def _c_scalp_buy(self, c):
        """La personne vient d'appuyer sur BUY, et de confirmer."""
        k, m, somme, vu, sc = c["k"], c["m"], c["somme"], c["vu"], self.scalp
        nombre = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
        if k not in scalp.CRYPTOS or not nombre(m) or m not in scalp.MINUTES:
            raise ValueError("Crypto ou durée inconnue")
        if not nombre(somme) or not scalp.MIN <= somme <= PLAFOND:
            raise ValueError(f"Somme : entre {scalp.MIN:g} et {PLAFOND:g} €")
        if k not in self.scalpables():
            raise ValueError(f"{scalp.CRYPTOS[k]} est utilisé par la grille : choisis une autre crypto")
        if self.now() - c["t"] > scalp.FRAICHEUR:
            raise ValueError("Trop tard : plus de 5 minutes depuis ton appui. Rien n'a été acheté")
        if not self.prive:
            raise ValueError("La clé Revolut X n'est pas encore configurée")
        if sc.occupe():
            raise ValueError("Tu as déjà un scalp en cours. Vends-le d'abord")
        if any(x["paire"] == f"{k}-EUR" for x in self._restes()):
            raise ValueError("L'ancienne règle tient encore cette crypto")
        self.lire_marche()
        if f"{k}-EUR" not in self.prix:
            raise ValueError("Prix absent en ce moment. Rien n'a été acheté")
        lu, t = self._supertrend(k, int(m)), self.prix[f"{k}-EUR"]
        if not lu:
            raise ValueError("Bougies de Revolut X incomplètes. Rien n'a été acheté")
        if lu["sens"] < 0:
            raise ValueError("Sur Revolut X, SuperTrend est en SELL. Rien n'a été acheté")
        if nombre(vu) and vu > 0 and t["ask"] > vu * (1 + scalp.GLISSE_VU):
            raise ValueError("Le prix est monté de plus de 1 % depuis ton appui. Rien n'a été acheté")
        libre = self.lire_solde() - scalp.reserve(self.grille)
        if libre < somme:
            raise ValueError(f"Pas possible : {fr(max(0, libre))} € disponibles en dehors de la grille. Ajoute de l'argent sur Revolut X ou choisis moins")
        self.lire_prix()
        if sc.e.get("auto"):  # l'Auto ne reprendra pas ce même BUY après la vente
            sc.e["auto"]["vu"] = max(sc.e["auto"]["vu"], lu["depuis"])
        sc.acheter(c["id"], k, int(m), float(somme), self.now(), self.prix[f"{k}-EUR"], self.prix_t, self.infos[f"{k}-EUR"], lu)
        if not sc.e["position"]:
            raise ValueError("Le stop n'a pas pu être posé : j'ai revendu par sécurité")
        return f"{scalp.CRYPTOS[k]} acheté, stop posé"

    def _c_scalp_sell(self, c):
        p = self.scalp.e["position"]
        if not p:
            raise ValueError("Aucun scalp en cours")
        p["a_vendre"] = "Vendu par toi"
        return "Vente demandée"

    # ---- scalping, mode Auto : la personne l'allume, le bot attend le PROCHAIN BUY, et recommence après chaque vente
    def _auto_k(self):
        return (self.scalp.e.get("auto") or {}).get("k")

    def _c_scalp_auto_on(self, c):
        """Seule façon d'allumer l'Auto. La page demande le mot de passe juste avant."""
        k, somme, sc = c["k"], c["somme"], self.scalp
        if k not in scalp.CRYPTOS or c["m"] != scalp.AUTO_MINUTES or isinstance(c["m"], bool):
            raise ValueError(f"L'Auto marche seulement avec les bougies de {scalp.AUTO_MINUTES} minutes")
        if isinstance(somme, bool) or not isinstance(somme, (int, float)) or not scalp.MIN <= somme <= PLAFOND:
            raise ValueError(f"Somme : entre {scalp.MIN:g} et {PLAFOND:g} €")
        if self.now() - c["t"] > scalp.FRAICHEUR:
            raise ValueError("Trop tard : plus de 5 minutes depuis ton appui. L'Auto n'est pas allumé")
        if sc.e.get("auto"):
            raise ValueError("L'Auto est déjà allumé. Éteins-le d'abord pour changer")
        if not self.prive:
            raise ValueError("La clé Revolut X n'est pas encore configurée")
        if not self.infos:
            self.lire_marche()
        if k not in self.scalpables():
            raise ValueError(f"{scalp.CRYPTOS[k]} est utilisé par la grille : choisis une autre crypto")
        if sc.occupe() not in (None, k):
            raise ValueError(f"Tu scalpes {scalp.CRYPTOS[sc.occupe()]} en ce moment. Vends d'abord, ou mets l'Auto sur elle")
        if not sc.occupe():
            libre = self.lire_solde() - scalp.reserve(self.grille)
            if libre < somme:
                raise ValueError(f"Pas possible : {fr(max(0, libre))} € disponibles en dehors de la grille. Ajoute de l'argent sur Revolut X ou choisis moins")
        sc.e["auto"] = {"k": k, "somme": round(float(somme), 2), "t": self.now(), "vu": 0, "cum": 0.0, "n": 0, "essai": 0, "rappel": 0}
        self.noter(f"Scalper : Auto allumé par toi sur {scalp.CRYPTOS[k]}, {fr(somme)} € par trade au maximum", "trade")
        self.prevenir(f"🔁 Auto allumé sur {scalp.CRYPTOS[k]}", f"J'attends le prochain BUY, avec {eu(somme)} au maximum. Il continue tant que tu ne l'éteins pas.", paire=f"{k}-EUR")
        return f"Auto allumé sur {scalp.CRYPTOS[k]}. J'attends le prochain BUY"

    def _c_scalp_auto_off(self, c):
        if not self.scalp.e.get("auto"):
            return "L'Auto est déjà éteint"
        self.scalp.e["auto"] = None
        self.noter("Scalper : Auto éteint par toi", "trade")
        return "Auto éteint. Ton trade en cours est toujours suivi : je vends au SELL ou au stop" if self.scalp.occupe() else "Auto éteint. Plus rien ne s'achète tout seul"

    def faire_auto(self):
        """Achète au passage en BUY arrivé APRÈS l'allumage. Un même BUY n'est jamais pris deux fois."""
        sc = self.scalp
        a = sc.e.get("auto")
        if not a or sc.occupe() or not self.prive:
            return
        k = a["k"]
        paire, nom = f"{k}-EUR", scalp.CRYPTOS[k]
        if k in self.grille.e["cases"] or k in self.e["reglages"]["grille"]:
            return sc.eteindre(f"{nom} est maintenant utilisé par ta grille.")
        if sc.mise() < scalp.MIN:
            return sc.eteindre(f"L'Auto a perdu presque toute la somme que tu lui avais donnée : il reste {eu(max(0, sc.mise()))}.")
        try:
            if paire not in self.infos or paire not in self.prix or any(x["paire"] == paire for x in self._restes()):
                return
            lu = self._supertrend(k, scalp.AUTO_MINUTES)
            if lu:  # l'écran montre ce que Revolut X dit vraiment : son graphique peut venir d'ailleurs
                a["lu"] = [lu["sens"], lu["depuis"], self.now()]
            if not lu or not sc.a_prendre(lu, self.now()):
                return
            self.lire_prix()
            t = self.prix[paire]
            if t["ask"] > lu["prix0"] * (1 + scalp.GLISSE_VU):
                raise ValueError("Auto : le prix est déjà monté de plus de 1 % depuis le BUY. J'attends")
            libre, mise = self.lire_solde() - scalp.reserve(self.grille), sc.mise()
            if libre < scalp.MIN or libre < .5 * mise:
                a["vu"] = lu["depuis"]
                self.noter(f"Scalper : BUY {nom} laissé passer, pas assez d'euros libres", "alerte")
                self.prevenir(f"⚠️ Auto : BUY {nom} laissé passer", f"Il n'y a que {eu(max(0, libre))} libres sur Revolut X, en dehors de ta grille. J'attends le prochain.", paire=paire)
                return
            avant, a["vu"], a["essai"] = a["vu"], lu["depuis"], a["essai"] + 1
            try:
                sc.acheter(f"auto:{k}:{lu['depuis']}:{a['essai']}", k, scalp.AUTO_MINUTES, min(mise, int(100 * libre) / 100), self.now(), t, self.prix_t, self.infos[paire], lu, a["t"])
            except ValueError:  # aucun ordre n'est passé : le même BUY peut être retenté tant qu'il est frais
                a["vu"] = avant
                raise
        except Exception as err:
            self.panne("Scalper, Auto", err)

    def faire_scalp(self):
        """Suit le scalp en cours. N'achète jamais."""
        s = self.scalp
        if not s.occupe():
            return
        if not self.prive:
            self.probleme = self.panne("Scalping", ErreurAPI("clé absente alors qu'un scalp est ouvert"))
            return
        lu = None
        if s.e["position"]:
            try:
                lu = self._supertrend(s.occupe(), s.e["position"].get("minutes", 15))
            except Exception as err:
                self.panne("Scalping, bougies", err)
        try:
            s.suivre(self.now(), self.prix, self.infos, lu)
        except Exception as err:
            texte = self.probleme = self.panne("Scalping", err)
            if s.e["position"] and f"averti:{texte}" not in self.e["erreurs"]:
                self.e["erreurs"][f"averti:{texte}"] = self.now()
                self.prevenir("⚠️ Scalping : regarde Revolut X", "Je n'arrive pas à contrôler ton scalp. Vérifie qu'il a bien un stop.", urgent=True)

    def _c_grille_off(self, c):
        if not self.grille.e["actif"] and not self.grille.occupee():
            return "La grille est déjà éteinte"
        self.grille.arreter("Arrêtée par toi")
        return "Grille arrêtée : ses ordres sont annulés et sa crypto est vendue"

    def _c_reste_vendre(self, c):
        """Vend ce que l'ancienne règle, ou les anciens modes, tenaient encore."""
        self.poches.vendre("Vente demandée par toi")
        if self.ancien.e["position"]:
            self.ancien.e["position"]["a_vendre"] = "Vente demandée par toi"
        return "Vente demandée"

    def _c_objectif(self, c):
        x, k, buts, somme = c["montant"], "reel", self.e.setdefault("buts", {}), self.grille.e["somme"]
        if x is None:
            buts.pop(k, None)
            return "Objectif retiré"
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not somme < x <= 100 * somme:
            raise ValueError(f"L'objectif doit être au-dessus de {somme:g} € et sous {100 * somme:g} €")
        buts[k] = {"montant": round(float(x), 2), "t": None}
        return "Objectif enregistré"

    def _c_alerte(self, c):
        x, p, liste, genre = c["prix"], c["paire"], self.e.setdefault("alertes", []), c.get("genre", "prix")
        if genre in ("pct", "note"):  # variation sur 24 h, ou note du bot
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not (1 <= x <= (50 if genre == "pct" else 100)):
                raise ValueError("Entre 1 et 50 %" if genre == "pct" else "Note entre 1 et 100")
            if p not in [f"{u}-EUR" for u in UNIVERS]:
                raise ValueError("Crypto inconnue")
            if len(liste) >= 20:
                raise ValueError("20 alertes au maximum")
            liste.append({"id": c["id"], "paire": p, "prix": float(x), "sens": genre, "genre": genre, "t": self.now()})
            return "Alerte enregistrée"
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 < x < 1e9:
            raise ValueError("Prix illisible")
        if p not in [f"{u}-EUR" for u in UNIVERS]:
            raise ValueError("Crypto inconnue")
        if len(liste) >= 20:
            raise ValueError("20 alertes au maximum")
        # comparé au prix que l'écran montrait, sinon au prix du dernier passage
        vu = c.get("vu") if isinstance(c.get("vu"), (int, float)) and c.get("vu") else (self.e.get("courbes", {}).get(p) or {"c": [None]})["c"][-1]
        if not vu:
            raise ValueError("Prix actuel inconnu, réessaie au prochain passage")
        liste.append({"id": c["id"], "paire": p, "prix": float(x), "sens": "haut" if x > vu else "bas", "t": self.now()})
        return "Alerte enregistrée"

    def _c_alerte_off(self, c):
        self.e["alertes"] = [a for a in self.e.get("alertes", []) if a["id"] != c["alerte"]]
        return "Alerte retirée"

    def _c_silence(self, c):
        self.e["silence"] = bool(c["actif"])
        return "Silence de 22 h à 8 h activé, sauf urgence" if self.e["silence"] else "Silence la nuit coupé"

    def _surveiller_poches(self, ventes=False):
        souci = self.poches.surveiller(self.now(), self.prix, self.infos, ventes)
        if souci:
            self.probleme = souci
            if f"averti:{souci}" not in self.e["erreurs"]:
                self.e["erreurs"][f"averti:{souci}"] = self.now()
                self.prevenir("⚠️ Réel : regarde Revolut X", "Je n'arrive pas à contrôler une position. Vérifie qu'elle a bien un stop.", urgent=True)

    def _c_ntfy(self, c):
        """Notifications par ntfy. Le nom du canal est secret : quiconque le connaît peut lire les messages."""
        mode, n = c["mode"], self.e.get("ntfy") or {"mode": "off"}
        if mode not in ("off", "discret", "complet"):
            raise ValueError("Choix inconnu")
        if mode != "off" and n["mode"] == "off":
            n = {"sujet": "acti-" + secrets.token_hex(20), "vu": self.e["notif"]["n"]}
        self.e["ntfy"] = {**n, "mode": mode, "erreur": None}
        if mode == "off":
            return "ntfy est éteint"
        self.prevenir("👋 ACTI est relié", "Tu sauras ici quand le bot achète, vend ou s'arrête.")
        return "ntfy est allumé"

    def _c_ntfy_essai(self, c):
        self.prevenir("🔔 Essai réussi", "Tes notifications arrivent bien.")
        return "Essai envoyé"

    def envoyer_ntfy(self, base=NTFY):
        """Envoie les nouvelles notifications. Une panne ici ne doit jamais gêner le bot."""
        n = self.e.get("ntfy")
        if not n or not n.get("sujet"):
            return
        appel = lambda corps=None, chemin="": urllib.request.urlopen(urllib.request.Request(
            base + "/" + chemin, data=json.dumps(corps).encode() if corps else None, headers={"User-Agent": "ACTI/2.0"}), timeout=10).close()
        try:
            if n["mode"] == "off":  # retire l'alerte « ne tourne plus » déjà programmée
                appel(chemin=f"{n['sujet']}/veille/delete")
                n["sujet"] = None
                return
            for m in [m for m in self.e["notif"]["liste"] if m["n"] > n["vu"]][-10:]:
                titre, texte = m.get("discret") or ["ACTI", "Ouvre l'appli pour voir."] if n["mode"] == "discret" else (m["titre"], m["texte"])
                appel({"topic": n["sujet"], "title": titre, "message": texte, "click": PAGE, "priority": 4 if m.get("urgent") else 1 if m.get("muet") else 3,
                       **({"icon": f"{PAGE}logos/{m['k'].lower()}.png"} if m.get("k") in UNIVERS else {})})
                n["vu"] = m["n"]
            # Programmée dans 90 minutes, repoussée à chaque passage : elle ne part que si le bot s'arrête.
            appel({"topic": n["sujet"], "title": "😴 Le bot s'est endormi", "message": "Aucun passage depuis 1 h 30. Ouvre ACTI et touche « Vérifier maintenant ».",
                   "click": PAGE, "delay": "90min", "sequence_id": "veille", "priority": 4})
            n["erreur"], n["t"] = None, self.now()
        except urllib.error.HTTPError as err:
            n["erreur"] = "ntfy est saturé, nouvel essai au prochain passage" if err.code == 429 else f"ntfy a refusé (code {err.code})"
        except (OSError, ValueError):
            n["erreur"] = "ntfy ne répond pas, nouvel essai au prochain passage"

    def _c_passage(self, c):
        return "Vérification faite"

    def urgence(self):
        self._c_grille_off(None)
        self._c_reste_vendre(None)
        self.scalp.e["auto"] = None
        if self.scalp.e["position"]:
            self._c_scalp_sell(None)

    # ---------------------------------------------------------------- marché
    def lire_solde(self):
        s = self.prive.soldes()
        eur, avoirs = s.get("EUR", {"libre": 0.0, "total": 0.0}), []
        autres = {k: v["total"] for k, v in s.items() if k != "EUR" and v["total"] > 0}
        prix, inconnus = dict(self.prix), [f"{k}-EUR" for k in autres if f"{k}-EUR" in self.dispo and f"{k}-EUR" not in self.prix]
        if inconnus:
            try:
                prix.update(self.client.prix(inconnus)[1])
            except ErreurAPI:
                pass  # valeur affichée comme inconnue, jamais inventée
        for k, q in autres.items():
            bid = prix.get(f"{k}-EUR", {}).get("bid")
            avoirs.append({"c": k, "q": q, "v": q * bid if bid else None})
        avoirs.sort(key=lambda a: -(a["v"] or 0))
        connu = eur["total"] + sum(a["v"] or 0 for a in avoirs)
        self.e["solde"] = {"eur": eur["libre"], "eur_total": eur["total"], "t": self.now(), "avoirs": avoirs, "total": connu,
                           "partiel": any(a["v"] is None for a in avoirs)}
        if not self.e["solde"]["partiel"] and self.prix:  # un total incomplet dessinerait une fausse baisse
            h = self.e.setdefault("soldes", [])
            if h and self.now() - h[-1][0] < 20 * 60_000:
                h.pop()
            h.append([self.now(), round(connu, 4)])
            if len(h) > 2000:
                self.e["soldes"] = h[:1000:2] + h[1000:]
        return eur["libre"]

    def lire_marche(self):
        dispo = self.dispo = self.client.paires()
        self.infos = {f"{c}-EUR": dispo[f"{c}-EUR"] for c in UNIVERS if f"{c}-EUR" in dispo}
        self.lire_prix()

    def lire_prix(self):
        ts, prix = self.client.prix(list(self.infos))
        if ts and abs(ts - self._horloge()) > 60_000:
            raise ErreurAPI("Prix périmés ou horloge décalée : aucun achat")
        self.prix, self.prix_t = {p: v for p, v in prix.items() if p in self.infos}, self.now()
        if not self.prix:
            raise ErreurAPI("Aucun prix reçu")

    def ceder(self):
        """Vrai s'il faut écourter les simples informations : quelqu'un attend derrière, ou elles durent depuis plus d'une minute."""
        t = time.monotonic()
        self._infos_t = self._infos_t or t
        if not self._cede and t - self._vu_file >= 3:
            self._vu_file = t
            self._cede = t - self._infos_t > 60 or bool(self.file_attente())
        return self._cede

    def analyser(self):
        """Une fois par heure : tendance et note de chaque crypto. Des informations seulement : rien n'est acheté ici."""
        now = self.now()
        cible = now - now % HEURE - HEURE
        courbes = self.e.setdefault("courbes", {})
        if self.e["heure_faite"] >= cible:
            if not courbes:  # premier passage de cette version : juste de quoi dessiner l'écran Marché
                for p in self.infos:
                    self._courbe(p, self.client.bougies(p, cible - 170 * HEURE, self.now()))
            return
        choisies = [p for p in self.infos if p == "BTC-EUR" or p.split("-")[0] in self.e["reglages"]["cryptos"]]
        if now - cible - HEURE < 20 * 60_000:  # Revolut X publie ses bougies en retard : on repassera, au lieu de faire attendre les ordres et les boutons
            retard = False
            for p in choisies:  # ce qui est lu est gardé : le passage suivant ne redemande que ce qui manque
                if self.ceder():
                    return
                b = self._bougies(p, cible)
                retard = retard or not b or b[-1][0] < cible
            if retard:
                return
        try:
            self._analyser_lot(choisies, cible, 1)
        except Cede:  # rien n'est perdu : ce qui est lu est gardé, la suite au prochain passage
            return
        self.e["heure_faite"] = cible
        try:  # les autres cryptos : ensuite, et sans pouvoir gêner la suite
            autres = [p for p in self.infos if p not in choisies]
            self._analyser_lot([p for k, p in enumerate(autres) if p not in self.e["decisions"] or (cible // HEURE + k) % TOUR == 0], cible, 1)
        except Cede:
            return
        except Exception as err:
            self.panne("Cryptos surveillées", err)
        self.noter(f"Analyse : {len(self.infos)} cryptos")

    def _bougies(self, p, cible):
        """120 jours de bougies horaires. Le passé ne change pas : on ne redemande que les deux derniers jours, et on vérifie
        qu'ils collent avec ce qui était gardé. Chacune son tour, une crypto est relue en entier."""
        debut, (de, b) = cible - 120 * JOUR, self.passe.get(p, (None, []))
        lues = self.e.get("lues") or {}
        if lues.get("t") != cible:
            lues = self.e["lues"] = {"t": cible, "p": []}
        if p in lues["p"] and b and b[-1][0] == cible:  # déjà lue et vérifiée, par ce passage ou par un passage écourté
            return b
        entier = list(self.infos).index(p) == cible // HEURE % len(self.infos) if p in self.infos else True
        if not b or entier or de > debut or b[-1][0] < cible - 30 * JOUR:
            b = self.client.bougies(p, debut, self.now())
        else:
            neuf_, garde_ = self.client.bougies(p, b[-1][0] - 2 * JOUR, self.now()), {x[0]: x for x in b}
            if not neuf_ or any(x[0] in garde_ and abs(garde_[x[0]][4] / x[4] - 1) > 1e-6 for x in neuf_):
                b = self.client.bougies(p, debut, self.now())
            else:
                garde_.update((x[0], x) for x in neuf_)
                b = [garde_[t] for t in sorted(garde_) if t >= debut]
        self.passe[p] = [debut, b]
        if b and b[-1][0] == cible:
            lues["p"].append(p)
        return b

    def reprendre_passe(self, brut):
        """Bougies gardées en ligne (prix publics). Au moindre doute, on les oublie : elles seront relues en entier."""
        for p, (de, l) in (brut or {}).items():
            try:
                b = [[int(x[0]), *(float(v) for v in x[1:])] for x in l]
                bon = all(len(x) == 6 and all(0 < v < 1e12 for v in x[1:5]) and x[5] >= 0 and x[0] % HEURE == 0 for x in b)
                if b and bon and all(a[0] < z[0] for a, z in zip(b, b[1:])):
                    self.passe[p] = [int(de), b]
            except (TypeError, ValueError, IndexError):
                continue

    def _analyser_lot(self, paires, cible, essais):
        """Tendance et note de chaque paire."""
        if not paires:
            return
        absentes = list(paires)
        for k in range(essais):
            for p in list(absentes):
                if self.ceder():
                    raise Cede
                b = self._bougies(p, cible)
                if b and b[-1][0] == cible:
                    self.series[p], self.brut[p] = S.analyser(b), b
                    absentes.remove(p)
                self._courbe(p, b)
            if not absentes or k and "BTC-EUR" not in absentes and len(absentes) <= len(paires) / 4:
                break  # quelques cryptos sans aucun échange dans l'heure : inutile de faire attendre tout le monde
            if k < essais - 1:
                self.attendre(30)  # Revolut X publie parfois ses bougies avec un peu de retard
        self.lire_prix()
        btc = self.series.get("BTC-EUR")
        for p in paires:
            t = self.prix.get(p)
            douteux = controle.controler(self.brut.get(p), cible, t) if t else ["Prix actuel absent"]
            self.e.setdefault("donnees", {})[p] = douteux
            if p not in self.series or not t:
                d = {"decision": "BLOCKED", "score": 0, "strategie": None, "pour": [], "contre": [],
                     "blocages": douteux or ["Données périmées ou absentes"], "indicateurs": {}}
            else:
                f = self.series[p]
                spread = 100 * (t["ask"] - t["bid"]) / ((t["ask"] + t["bid"]) / 2)
                d = S.decider(f, len(f["t"]) - 1, NOTE, spread, btc["t1j"][-1] if btc else None)
                d["prix"] = f["c"][-1]
                if douteux:
                    d["blocages"] = douteux + d["blocages"]
            d.update(paire=p, bougie=cible)
            self.e["decisions"][p] = d

    def _courbe(self, p, b):
        """Prix de clôture des 7 derniers jours, heure par heure, sans trou."""
        if not b:
            return
        prix, c, v = {x[0]: x[4] for x in b}, [], None
        for k in range(168, -1, -1):
            v = prix.get(b[-1][0] - k * HEURE, v)
            c.append(v)
        self.e["courbes"][p] = {"t": b[-1][0] + HEURE, "c": [x and float(f"{x:.6g}") for x in c]}

    # ----------------------------------------------------------------- passage
    def passage(self, presse=False):
        """`presse` : quelqu'un attend devant l'écran. L'analyse de l'heure et les actualités attendront le prochain passage."""
        presse = presse and self.e["heure_faite"] >= self.now() - 4 * HEURE
        self.lire_marche()
        if self.prive:
            try:
                self.lire_solde()
                f = self.prive.frais()
                if f:
                    self.e["taker"] = self.grille.taker = f[1]
            except Exception as err:
                self.e["solde"] = {"erreur": self.panne("Compte Revolut X", err), "t": self.now()}
        self._surveiller()
        self._surveiller_poches()
        self.faire_grille()
        self.faire_scalp()
        self.faire_auto()
        h = datetime.fromtimestamp(self.now() / 1000, ZoneInfo("Europe/Paris"))
        self.scalp.rappeler(self.now(), 60 * h.hour + h.minute)
        if not presse:
            t = time.monotonic()
            self.analyser()
            print(f"::notice::Analyse : {time.monotonic() - t:.0f} s{', écourtée' if self._cede else ''}")
        self.resumer()
        self.annoncer()
        if not presse:
            self.lire_actus()
        if self.prive:
            try:
                self.lire_solde()
            except ErreurAPI:
                pass

    def faire_grille(self):
        g, jour = self.grille, self.now() // JOUR
        souci = g.passer(self.now(), self.prix, self.prix_t, self.infos, lambda k: self.client.bougies(f"{k}-EUR", (jour - 365) * JOUR, self.now(), 1440))
        ok = all(g.e["votes"].get(k, {}).get("jour") == jour for k in g.e["cases"])
        vote = ", ".join(f"{grille.NOMS[k]} {g.e['votes'][k]['n']} sur 3" for k in g.e["cases"] if k in g.e["votes"])
        print("::notice::Plus petits ordres acceptés : " + ", ".join(f"{k} {self.infos[k + '-EUR']['min']:g} et {self.infos[k + '-EUR']['min_devise']:g} €, pas de {self.infos[k + '-EUR']['pas']} et {self.infos[k + '-EUR']['pas_prix']} €"
                                                                      for k in (*grille.POSSIBLES, FOLLE) if f"{k}-EUR" in self.infos) + f". Somme minimum : {g.minimum(self.infos):.2f} €")
        print(f"::notice::Vote du jour : {vote or 'aucun'}{'' if ok else ' (pas encore complet)'}")  # calculé sur des prix publics. Jamais d'ordre ni de montant ici
        if souci:
            texte = self.panne("Grille", souci)
            if g.e["actif"] or g.occupee():
                self.probleme = texte[0].upper() + texte[1:]
                if g.occupee() and f"averti:{texte}" not in self.e["erreurs"]:
                    self.e["erreurs"][f"averti:{texte}"] = self.now()
                    self.prevenir("⚠️ La grille a un souci", f"{texte[0].upper()}{texte[1:]}. Je réessaie au prochain passage.", urgent=not g.e["actif"])

    def lire_actus(self):
        """Une fois par heure. Une panne ici ne gêne jamais le bot."""
        a = self.e.get("actus") or {"t": 0, "l": []}
        if self.now() - a["t"] < 55 * 60_000 and self.e.get("agenda") or not os.environ.get("ACTI_PAGE"):
            return
        try:
            a["l"] = actus.chercher() or a["l"]
            print(f"::notice::Actualités : {len(a['l'])} titres")
        except Exception as err:
            print(f"::notice::Actualités indisponibles ({type(err).__name__} {getattr(err, 'code', '')})")
        a["t"] = self.now()
        self.e["actus"] = a
        g = self.e.get("agenda") or {"t": 0, "l": []}
        if self.now() - g["t"] > 6 * HEURE:  # ce calendrier demande peu d'appels
            try:
                g["l"] = actus.chercher_agenda()
                g["ok"] = True
                print(f"::notice::Calendrier : {len(g['l'])} rendez-vous")
            except Exception as err:
                g["ok"] = False
                print(f"::notice::Calendrier indisponible ({type(err).__name__} {getattr(err, 'code', '')})")
            g["t"] = self.now()
            self.e["agenda"] = g

    def _surveiller(self):
        """Ce que l'ancienne règle tenait encore garde son stop, jusqu'à la vente."""
        c = self.ancien
        if not c.e["position"] and not c.e["intention"]:
            return
        if not self.prive:
            self.probleme = self.panne("Réel", ErreurAPI("clé absente alors qu'une position est ouverte"))
            return
        try:
            c.surveiller(self.now(), self.prix, self.infos)
        except Exception as err:
            texte = self.probleme = self.panne(c.nom, err)
            if c.e["position"] and f"averti:{texte}" not in self.e["erreurs"]:
                self.e["erreurs"][f"averti:{texte}"] = self.now()
                self.prevenir("⚠️ Réel : regarde Revolut X", "Je n'arrive pas à contrôler ta position. Vérifie qu'elle a bien un stop.", urgent=True)

    def graphes(self, ancien=lambda nom: None, presse=False):
        """Bougies 1 h, 4 h et 1 jour pour la page Graphiques. Données publiques, donc non chiffrées."""
        now, sortie, jours = self.now(), {}, {}
        cible = now - now % HEURE - HEURE
        propre = lambda b: [[x[0], *(float(f"{v:.7g}") for v in x[1:])] for x in b]
        for p in self.infos:
            nom = p.split("-")[0]
            g = ancien(nom)
            suivie = nom in self.e["reglages"]["cryptos"]
            presse = presse or self.ceder()
            try:
                if not g or not g["h"] or not presse and g["h"][-1][0] < (cible if suivie else cible - (TOUR - 1) * HEURE):
                    b = self.brut.get(p)  # déjà téléchargées pour l'analyse : rien à redemander
                    hier = (now // JOUR - 1) * JOUR
                    g = {"h": propre(b[-600:] if b else self.client.bougies(p, cible - 599 * HEURE, now)),
                         "q": propre([z for z in S.agreger(b, 4) if z[0] >= (now // JOUR - 100) * JOUR and z[0] + 4 * HEURE <= now] if b
                                     else self.client.bougies(p, (now // JOUR - 100) * JOUR, now, 240)),
                         "j": g["j"] if g and g["j"] and g["j"][-1][0] == hier  # une fois par jour suffit
                         else propre(self.client.bougies(p, (now // JOUR - 365) * JOUR, now, 1440))}
            except ErreurAPI as err:
                self.panne("Graphiques", err)
            if g:
                sortie[nom], jours[nom] = g, g["j"][-120:]
                self.agitation[nom] = agitation([x[4] for x in g["h"]])
        return {**sortie, "jour": jours}

    def _var24(self, p):
        """Variation sur 24 h en %, ou None si une des deux valeurs manque."""
        c, bid = (self.e.get("courbes", {}).get(p) or {}).get("c") or [], self.prix.get(p, {}).get("bid")
        return 100 * (bid / c[-25] - 1) if bid and len(c) >= 25 and c[-25] else None

    def _sur24(self, p):
        v = self._var24(p)
        return "" if v is None else f", {pc(v)} sur 24 h"

    def annoncer(self):
        """Repère Bitcoin, alertes de prix, fortes variations, objectif et bilan du soir."""
        now, e = self.now(), self.e
        btc, h = self.prix.get("BTC-EUR", {}).get("bid"), e.get("courbes", {}).get("BTC-EUR")
        g, r = self.grille, self.grille.e.get("btc0")
        if btc and g.e["actif"] and (not r or r["partie"] != g.e["partie"]):  # prix du Bitcoin au départ, pour comparer
            k = -1 - round((h["t"] - g.e["debut"]) / HEURE) if h and g.e["debut"] < h["t"] else None
            passe = h["c"][k] if k is not None and -k <= len(h["c"]) else None
            g.e["btc0"] = {"partie": g.e["partie"], "prix": passe or btc, "t": g.e["debut"] if passe else now}
        reste = []
        for a in e.get("alertes", []):
            bid = self.prix.get(a["paire"], {}).get("bid")
            if a.get("genre") in ("pct", "note"):
                nom, v = a["paire"].split("-")[0], self._var24(a["paire"])
                note = (e["decisions"].get(a["paire"]) or {}).get("score")
                if a["genre"] == "pct" and v is not None and abs(v) >= a["prix"]:
                    self.prevenir(f"🎯 {nom} : {pc(v)} en 24 h", f"Tu voulais être prévenu à partir de {a['prix']:g} %. Il est à {px(bid) if bid else 'un prix inconnu'}.", "marche", genre="alerte", paire=a["paire"])
                elif a["genre"] == "note" and note is not None and note >= a["prix"]:
                    self.prevenir(f"🎯 {nom} : note {note} sur 100", "Une bonne note n'est pas une chance de gagner.", "marche", genre="alerte", paire=a["paire"])
                else:
                    reste.append(a)
                continue
            if bid and (bid >= a["prix"] if a["sens"] == "haut" else bid <= a["prix"]):
                self.prevenir(f"🎯 {a['paire'].split('-')[0]} {'a dépassé' if a['sens'] == 'haut' else 'est passé sous'} {px(a['prix'])}",
                              f"Il est à {px(bid)} en ce moment{self._sur24(a['paire'])}.", "marche", genre="alerte", paire=a["paire"])
            else:
                reste.append(a)
        e["alertes"] = reste
        vus = e["mouvements"] = {k: t for k, t in e.get("mouvements", {}).items() if now - t < JOUR}
        for p in self.infos:
            if p.split("-")[0] not in e["reglages"]["cryptos"]:
                continue  # pas d'alerte pour une crypto non cochée : elles bougent trop souvent
            v = self._var24(p)
            if v is not None and abs(v) >= FORT and f"{p}{v > 0}" not in vus:
                vus[f"{p}{v > 0}"] = now
                self.prevenir(f"{'🚀' if v > 0 else '📉'} {p.split('-')[0]} {'bondit' if v > 0 else 'chute'} de {pc(abs(v), False)} en 24 h",
                              f"Il est à {px(self.prix[p]['bid'])} en ce moment.", "marche", genre="alerte", paire=p)
        but = e.get("buts", {}).get("reel")
        if but and not but["t"] and (g.e["actif"] or g.occupee()) and g.valeur() >= but["montant"]:
            but["t"] = now
            self.prevenir("🏆 Objectif atteint !", f"Tu voulais {eu(but['montant'])}, tu es à {eu(g.valeur())}. Tu peux t'en fixer un nouveau.", genre="gain")
        d = datetime.fromtimestamp(now / 1000, ZoneInfo("Europe/Paris"))
        jour = d.strftime("%Y-%m-%d")
        if d.hour >= 20 and e.get("soir") != jour:
            e["soir"], minuit = jour, int(d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
            m = [x for x in g.e["mvts"] if x[0] >= minuit]
            if not m and not g.e["actif"]:
                return
            v = self._du_jour(g, minuit)
            p = 100 * v / (g.valeur() - v or 1)
            a, z = sum(x[2] == "achat" for x in m), sum(x[2] == "vente" for x in m)
            fait = " et ".join(f"{n} {mot}{'s' if n > 1 else ''}" for n, mot in ((a, "achat"), (z, "vente")) if n) or ("Aucun ordre servi" if g.occupee() else "Elle attend que le vote dise oui")
            self.prevenir("🌙 Journée calme" if abs(p) < .05 else f"🌙 {pc(p)} aujourd'hui", f"La grille : {eu(v, True)} aujourd'hui, tu en es à {eu(g.valeur())}. {fait}.", "bilan")

    def _du_jour(self, c, minuit):
        avant = [v for t, v in c.e["courbe"] if t < minuit]
        return c.valeur() - (avant[-1] if avant else c.e["courbe"][0][1])

    def resumer(self):
        d = datetime.fromtimestamp(self.now() / 1000, ZoneInfo("Europe/Paris"))
        semaine = d.strftime("%G-%V")
        if d.weekday() != 6 or d.hour < 18 or self.e["semaine"] == semaine:
            return
        self.e["semaine"] = semaine
        g, il_y_a = self.grille, self.now() - 7 * JOUR
        tr = [t for t in g.e["trades"] if t["sortie"] > il_y_a]
        if not tr and not g.e["actif"]:
            return
        a = sum(x[2] == "achat" and x[0] > il_y_a for x in g.e["mvts"])
        texte = f"La grille : {a} achat{'s' if a > 1 else ''}, {len(tr)} vente{'s' if len(tr) > 1 else ''}, {eu(sum(t['pnl'] for t in tr), True)} sur les ventes." if a or tr else "La grille a attendu : aucun ordre servi."
        self.e["resume"] = {"t": self.now(), "texte": re.sub("[‹›]", "", texte)}
        self.prevenir("📅 Ta semaine avec le bot", texte, "bilan")

    def _donnees(self):
        l = self.e.get("donnees", {})
        return sum(not x for x in l.values()), len(l)

    # ------------------------------------------------------------------- page
    def vue(self):
        now = self.now()
        minuit = int(datetime.fromtimestamp(now / 1000, ZoneInfo("Europe/Paris")).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
        sold = self.e.get("soldes", [])

        g, e = self.grille, self.grille.e
        tr = [t for t in e["trades"] if t["partie"] == e["partie"]]
        gains, pertes = [t["pnl"] for t in tr if t["pnl"] > 0], [t["pnl"] for t in tr if t["pnl"] <= 0]
        pas = max(1, len(e["courbe"]) // 500)
        reel = {**{k: e[k] for k in ("somme", "actif", "raison", "expire", "debut", "partie")}, "valeur": g.valeur(), "courbe": e["courbe"][::pas] + e["courbe"][-1:],
                "trades": sorted(e["trades"] + self.ancien.e["trades"] + self.scalp.e["trades"], key=lambda t: -t["sortie"])[:400], "occupee": g.occupee(), "jour": self._du_jour(g, minuit),
                "btc0": e.get("btc0") if (e.get("btc0") or {}).get("partie") == e["partie"] else None, "frais": sum(t["frais"] for t in tr), "gains": sum(gains), "pertes": sum(pertes), "nb": len(tr), "gagnants": len(gains)}
        return {"now": now, "erreur": self.probleme, "reel": reel, "grille": g.vue(self.infos), "agitation": {k: self.agitation.get(k) for k in g.e["cases"]}, "scalp": self.scalp.vue(self.scalpables(), self._scalp_libre(), now), "cle": bool(self.prive), "solde": self.e["solde"], "taker": self.e["taker"], "reglages": self.e["reglages"],
                "bornes": BORNES, "classiques": CLASSIQUES, "silence": bool(self.e.get("silence")), "actus": (self.e.get("actus") or {}).get("l", []), "agenda": self.e.get("agenda"),
                "apk": APK, "univers": [p.split("-")[0] for p in self.infos] or UNIVERS,
                "marche": [{"paire": p, **self.prix.get(p, {}), "d": self.e["decisions"].get(p), "h": self.e.get("courbes", {}).get(p)} for p in self.infos],
                "douteuses": {p: r for p, r in self.e.get("donnees", {}).items() if r}, "donnees": self._donnees(), "plafond": PLAFOND, "vecu": self.e.get("vecu", 0),
                "version": S.VERSION, "restes": self._restes(), "journal": self.e["journal"][:120], "commandes": self.e["commandes"],
                "noms": {**S.NOMS, "grille": "Grille", "supertrend": "Scalping SuperTrend"}, "resume": self.e.get("resume"), "notif": self.e["notif"]["cle"],
                "buts": self.e.get("buts", {}), "duree": DUREE_REEL, "ntfy": self.e.get("ntfy") or {"mode": "off"}, "alertes": self.e.get("alertes", []), "soldes": sold[::max(1, len(sold) // 400)] + sold[-1:]}

    def grand_widget(self, minuit):
        """Ce qu'affiche le grand widget du téléphone, en plus des chiffres du petit. Part chiffré, comme le reste."""
        now, g, sc = self.now(), self.grille, self.scalp.e
        nom = lambda k: grille.NOMS.get(k) or scalp.CRYPTOS.get(k) or k
        court = lambda x, n=6: None if x is None else float(f"{x:.{n}g}")
        pts = [(t, v) for t, v in g.e["courbe"] if t >= max(now - 7 * JOUR, g.e["debut"])]
        pts = pts[::max(1, len(pts) // 70)] + pts[-1:]
        bouge = sorted(((v, p.split("-")[0]) for p in self.infos if (v := self._var24(p)) is not None), reverse=True)
        cote = lambda l: [[k, round(v, 1)] for v, k in l]
        ordres = [[t, k, s, m, x, "g"] for t, k, s, _, m, x in g.e["mvts"][-6:]]
        for t in sc["trades"][-6:]:
            k = t["paire"].split("-")[0]
            ordres += [[t["entree"], k, "achat", t["paye"], None, "s"], [t["sortie"], k, "vente", t["recu"], t["pnl"], "s"]]
        p, pos = sc["position"], None
        if p:
            k = p["paire"].split("-")[0]
            pos = {"k": k, "n": nom(k), "m": p.get("minutes", 15), "paye": court(p["paye"]), "q": court(p["quantite"], 9), "prix": court(p["entree_prix"], 8), "stop": court(p["stop"], 8), "t": p["entree"], "f": p["taux"],
                   "g": round(p["quantite"] * p["dernier"] * (1 - p["taux"]) - p["paye"], 4)}
            ordres.append([p["entree"], k, "achat", p["paye"], None, "s"])
        ordres = [[t, k, nom(k), s, round(m, 4), None if x is None else round(x, 4), d] for t, k, s, m, x, d in sorted(ordres, key=lambda o: -o[0])[:6]]
        return {"total": round(g.valeur() - g.e["somme"], 4) if g.e["actif"] or g.e["trades"] else 0, "part": g.e["somme"], "courbe": [court(v) for _, v in pts], "de": pts[0][0] if pts else None,
                "sc": [round(sc["gagne"], 4), len(sc["trades"]), sum(t["pnl"] > 0 for t in sc["trades"]), round(sum(t["pnl"] for t in sc["trades"] if t["sortie"] >= minuit), 4)],
                "haut": cote([x for x in bouge[:3] if x[0] > 0]), "bas": cote([x for x in bouge[::-1][:3] if x[0] < 0]), "ordres": ordres, "pos": pos}

    def _scalp_libre(self):
        eur = (self.e["solde"] or {}).get("eur")
        return None if eur is None else max(0.0, eur - scalp.reserve(self.grille))

    def _restes(self):
        r, p = self.poches.vue(), self.ancien.e["position"]
        if p:
            r.append({"mode": "Ancienne règle", **{x: p[x] for x in ("paire", "paye", "entree_prix", "stop")}, "protege": bool(p.get("protection")), "vente": bool(p.get("a_vendre")),
                      "gain": p["quantite"] * p["dernier"] * (1 - p["taux"]) - p["paye"]})
        return r


# ------------------------------------------------------------------ programme
def agitation(c):
    """De combien le prix bouge en une heure, d'habitude : moitié les 7 derniers jours, moitié les 25 derniers. Sert à estimer une durée, jamais une direction."""
    r = [math.log(b / a) ** 2 for a, b in zip(c, c[1:]) if a > 0 and b > 0]
    return float(f"{math.sqrt((sum(r[-168:]) / 168 + sum(r) / len(r)) / 2):.4g}") if len(r) >= 300 else None


def coque(site):
    """Fichiers que le téléphone garde pour ouvrir l'appli tout de suite (voir sw.js). Un seul octet change : la version change."""
    l = sorted(str(f.relative_to(site)) for f in [site / "index.html", site / "plex.woff2", site / "icone.png", site / "app.webmanifest", *(site / "js").rglob("*")] if f.is_file())
    modele = Path(__file__).with_name("sw.js").read_text(encoding="utf-8")
    h = hashlib.sha256(modele.encode())
    empreintes = {f: hashlib.sha256((site / f).read_bytes()).hexdigest()[:12] for f in l}
    h.update(json.dumps(empreintes).encode())
    (site / "sw.js").write_text(modele.replace("__VERSION__", h.hexdigest()[:12]).replace("'__FICHIERS__'", json.dumps(empreintes)), encoding="utf-8")


def principal(etat, site, commande="", action="", client=None, prive=None, mdp=None, attendre=time.sleep, horloge=None,
              pousser=None):
    etat, site = Path(etat), Path(site)
    site.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(__file__).with_name("page.html"), site / "index.html")
    shutil.copy(Path(__file__).with_name("plex.woff2"), site / "plex.woff2")
    for f in ("icone.png", "icone-512.png", "app.webmanifest"):
        shutil.copy(Path(__file__).with_name(f), site / f)
    shutil.copytree(Path(__file__).with_name("js"), site / "js", dirs_exist_ok=True)
    shutil.copytree(Path(__file__).with_name("logos"), site / "logos", dirs_exist_ok=True)
    (site / "js" / "regles.txt").write_text(ia.REGLES)  # les mêmes règles pour l'IA rapide
    coque(site)
    publier = lambda c: (site / "donnees.json").write_text(json.dumps(c), encoding="utf-8")
    mdp = os.environ.get("ACTI_MDP", "") if mdp is None else mdp
    if len(mdp) < MINI:
        publier({"probleme": f"Le mot de passe du bot n'est pas configuré, ou fait moins de {MINI} caractères."})
        print("::warning::Secret ACTI_MDP absent ou trop court")
        return None
    coffre, ancien, note = Coffre(mdp), None, None
    if etat.exists():
        try:
            ancien = coffre.ouvrir(etat.read_bytes(), b"acti")
        except InvalidTag:  # surtout ne pas écraser l'ancien état
            publier({"probleme": "Le mot de passe a changé : l'ancien état ne peut plus être lu."})
            print("::warning::Mot de passe différent de celui de l'état enregistré")
            return None
        if ancien.startswith(b"SQLite format 3"):  # toute première version
            ancien, note = None, "Nouvelle version"
        else:
            ancien = json.loads(ancien)

    def enregistrer(e):
        etat.parent.mkdir(parents=True, exist_ok=True)
        etat.write_bytes(coffre.fermer(json.dumps(e, ensure_ascii=False).encode(), b"acti"))
        if pousser:
            pousser()

    # Bougies déjà en ligne : inutile de les redemander à Revolut X. Téléchargées toutes ensemble, pendant que le reste du passage avance.
    page = os.environ.get("ACTI_PAGE")

    def reprendre(nom):
        try:
            brut = urllib.request.urlopen(f"{page}bougies/{nom}?{time.time():.0f}", timeout=10).read()
            return json.loads(gzip.decompress(brut) if nom.endswith(".gz") else brut)
        except Exception:
            return None

    lot = ThreadPoolExecutor(14)
    deja = {n: lot.submit(reprendre, n) for n in ("passe.json.gz", *(f"{c}.json" for c in UNIVERS))} if page else {}
    lot.shutdown(wait=False)
    ancien_graphe = lambda nom: deja[f"{nom}.json"].result() if f"{nom}.json" in deja else None

    cle_ko = None
    if prive is None and os.environ.get("REVX_CLE") and os.environ.get("REVX_PRIVEE"):
        try:
            prive = ComptePrive(os.environ["REVX_CLE"], os.environ["REVX_PRIVEE"], os.environ.get("ACTI_API", BASE))
        except Exception:
            cle_ko = ValueError("Clé privée illisible : recopie-la en entier dans le secret REVX_PRIVEE")
    r = Robot(ancien, client or RevolutX(os.environ.get("ACTI_API", BASE)), prive, horloge, attendre, enregistrer)
    r.file_attente = attend_derriere
    if note:
        r.noter(note)
    if cle_ko:
        r.e["solde"] = {"erreur": r.panne("Compte Revolut X", cle_ko), "t": r.now()}
    if action == "urgence":
        r.urgence()
    if commande:
        try:
            r.commander(json.loads(coffre.ouvrir(base64.b64decode(commande, validate=True), b"acti-commande")))
        except (InvalidTag, ValueError, KeyError):
            print("::warning::Commande illisible, ignorée")
    try:
        r.reprendre_passe(deja["passe.json.gz"].result() if deja else None)
        r.passage(presse=bool(commande))
        print("Passage terminé")
    except Exception as err:
        r.probleme = r.panne("Passage", err)
        print("::warning::Passage incomplet, détail dans la page chiffrée")
    solde = r.e["solde"] or {}
    if cle_ko:
        etat_cle = "clé privée illisible"
    elif not r.prive:
        manque = [n for n in ("REVX_CLE", "REVX_PRIVEE") if not os.environ.get(n)]
        etat_cle = "secret absent (" + ", ".join(manque) + ")" if manque else "absente"
    elif "eur" in solde:
        etat_cle = "acceptée, solde lu"
    else:  # seulement le code d'erreur, jamais le détail : ces journaux sont publics
        code = re.search(r"\((\d{3})\)", solde.get("erreur", ""))
        etat_cle = f"refusée ou sans réponse (code {code[1] if code else 'inconnu'})"
        m, cle = solde.get("erreur", "").lower(), os.environ.get("REVX_CLE", "").strip()
        indice = next((t for mot, t in (("whitelist", "adresse IP non autorisée"), (" ip", "adresse IP non autorisée"),
                                        ("signature", "signature refusée : clés publique et privée différentes"),
                                        ("timestamp", "heure"), ("expired", "clé expirée"), ("api key", "clé API inconnue ou inactive"),
                                        ("api-key", "clé API inconnue ou inactive")) if mot in m), "raison non précisée")
        forme = "64 caractères, normal" if re.fullmatch(r"[A-Za-z0-9]{64}", cle) else f"format inattendu, {len(cle)} caractères au lieu de 64"
        etat_cle += f", {indice}. Clé API : {forme}"
    if r.e.get("donnees"):  # prix publics : on peut l'écrire ici
        bons, tout = r._donnees()
        print(f"::notice::Prix contrôlés : {bons} cryptos sur {tout} utilisables. " + " ".join(f"{p.split('-')[0]} ({x[0]})" for p, x in r.e["donnees"].items() if x)[:700])
    r.envoyer_ntfy(os.environ.get("ACTI_NTFY", NTFY))
    print(f"::notice::Clé Revolut X : {etat_cle}")
    enregistrer(r.e)
    if r.infos:
        (site / "bougies").mkdir(exist_ok=True)
        t = time.monotonic()
        try:
            for nom, g in r.graphes(ancien_graphe, bool(commande)).items():
                (site / "bougies" / f"{nom}.json").write_text(json.dumps(g, separators=(",", ":")))
            if r.passe:
                (site / "bougies" / "passe.json.gz").write_bytes(gzip.compress(json.dumps(r.passe, separators=(",", ":")).encode(), 5))
        except Exception as err:  # un graphique en moins ne doit jamais gêner le bot
            r.panne("Graphiques", err)
        print(f"::notice::Graphiques : {time.monotonic() - t:.0f} s{', écourtés' if r._cede else ''}")
    publier({"d": b64(coffre.fermer(json.dumps(r.vue(), ensure_ascii=False).encode(), b"acti")), "tours": TOURS})
    iv, n = os.urandom(12), r.e["notif"]
    g = r.grille
    jour0 = datetime.fromtimestamp(r.now() / 1000, ZoneInfo("Europe/Paris")).replace(hour=0, minute=0, second=0, microsecond=0)
    tient = [k for k in g.occupee()] + [x["paire"].split("-")[0] for x in r._restes()] + ([r.scalp.occupe()] if r.scalp.occupe() else [])
    petit = {"solde": (r.e["solde"] or {}).get("total"), "reel": True, "actif": g.e["actif"], "valeur": g.valeur() if g.e["actif"] or g.e["trades"] or tient else 0, "jour": r._du_jour(g, int(jour0.timestamp() * 1000)),
             "pos": " ".join(dict.fromkeys(tient)) or None, "silence": bool(r.e.get("silence")), "guet": [{**x, "s": r.agitation.get(x["k"])} for x in g.guet()]}
    if len(petit["guet"]) == sum(c["etat"] != "repos" for c in g.e["cases"].values()):  # sinon une crypto change d'état : pas de pourcentage plutôt qu'un faux
        petit.update(somme=g.e["somme"], reste=sum(c["cash"] for c in g.e["cases"].values() if c["etat"] == "repos"), frais=g.taker)
    a = r.scalp.e.get("auto")
    petit["auto"] = {"k": a["k"], "n": scalp.CRYPTOS[a["k"]], "m": scalp.AUTO_MINUTES} if a else None  # le téléphone réveille le bot dès le BUY
    if r.scalp.e["position"]:  # le téléphone surveille aussi ce stop
        petit["scalp"] = {"k": r.scalp.occupe(), "n": scalp.CRYPTOS[r.scalp.occupe()], "stop": r.scalp.e["position"]["stop"], "m": r.scalp.e["position"].get("minutes", 15)}
    try:  # un widget en moins ne doit jamais gêner le bot
        petit["grand"] = r.grand_widget(int(jour0.timestamp() * 1000))
    except Exception as err:
        r.panne("Widget", err)
    iw = os.urandom(12)
    widget = b64(iw + AESGCM(base64.b64decode(n["cle"])).encrypt(iw, json.dumps(petit).encode(), None))
    (site / "notif.json").write_text(json.dumps({"t": r.now(), "w": widget, "d": b64(iv + AESGCM(base64.b64decode(n["cle"])).encrypt(
        iv, json.dumps(n["liste"], ensure_ascii=False).encode(), None))}))
    return r


if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2], os.environ.get("COMMANDE", ""), os.environ.get("ACTION", ""),
              pousser=(lambda: subprocess.run(["bash", "pousser_etat.sh", sys.argv[1]], check=True, timeout=60))
              if os.environ.get("GITHUB_ACTIONS") else None)
