"""Un passage du bot sur GitHub : simulation et réel, côte à côte.

python robot.py ETAT_CHIFFRE DOSSIER_SITE
Tout ce qui sort d'ici est chiffré avec le secret ACTI_MDP. Les journaux de GitHub
étant publics, on n'y écrit jamais de montant, de position ni de message d'erreur détaillé.
"""
import base64
import gzip
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

import actus
import autopsie
import backtest as B
import controle
import garde
import ia
import lent
import manuel
import memoire
import poche
import strategie as S
from compte import PLAFOND, Compte, RevolutXReel, Virtuel, eu, neuf, pc, px
from prive import ComptePrive
from revolutx import BASE, ErreurAPI, RevolutX

HEURE, JOUR = S.HEURE, S.JOUR
CLASSIQUES = ["BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "DOGE", "LINK", "AVAX", "LTC", "DOT"]
# Ajoutées le 26/12/2026 parmi les paires en euros les plus échangées de Revolut X. Surveillées, jamais achetées sans être cochées.
UNIVERS = CLASSIQUES + ["SUI", "HYPE", "NEAR", "PEPE", "AAVE", "ENA", "ICP", "ALGO", "XLM", "BCH", "ONDO", "FET", "HBAR",
                        "TON", "DASH", "STX", "INJ", "ATOM", "UNI", "APT", "ARB", "POL", "RENDER", "TIA", "TRX", "VVV", "STRK",
                        "SPX", "ETC", "TRUMP", "MAGIC"]  # les 4 dernières le 27/12/2026 : sur 23 restantes, les seules avec un écart et des échanges corrects
TOUR = 3  # une crypto seulement surveillée est réanalysée toutes les 3 heures, chacune son tour
TOURS, MINI = 600_000, 14
APK = 4  # version de l'appli Android attendue par la page (voir Principale.VERSION)
NTFY = "https://ntfy.sh"
PAGE = "https://zayx003-ui.github.io/Acti/"
DUREE_REEL = 100  # jours avant extinction automatique du réel
SIM_MAX = 100_000  # € virtuels
FORT = 8  # % en 24 h : au-delà, on prévient
PROFILS = {  # stop en x ATR, part du capital, perte totale %, trades/jour, score minimal
    "prudent": {"stop_atr": 2.0, "part": 50, "perte_totale": 15, "trades_jour": 1, "score_min": 70},
    "equilibre": {"stop_atr": 2.0, "part": 75, "perte_totale": 25, "trades_jour": 2, "score_min": 60},
    "risque": {"stop_atr": 2.5, "part": 100, "perte_totale": 40, "trades_jour": 3, "score_min": 55},
}
BORNES = {"somme": (1, PLAFOND, "Somme"), "stop": (0.5, 15, "Stop-loss"), "objectif": (1, 50, "Objectif"),
          "perte_totale": (5, 60, "Perte totale"), "trades_jour": (1, 10, "Trades par jour"), "part": (10, 100, "Part par trade"),
          "perte_jour": (1, 50, "Perte par jour")}
DEPART = {"somme": 2, "stop": None, "objectif": None, "perte_totale": 25, "trades_jour": 2, "part": 75,
          "profil": "equilibre", "cryptos": list(CLASSIQUES)}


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


class Robot:
    def __init__(self, etat, client, prive=None, horloge=None, attendre=time.sleep, enregistrer=lambda e: None):
        self._horloge = horloge or (lambda: time.time() * 1000)
        self.decalage = 0
        self.client, self.attendre = client, attendre
        now = self.now()
        self.e = etat or {
            "version": 2, "reglages": dict(DEPART), "decisions": {}, "heure_faite": 0, "journal": [], "commandes": [],
            "test": {"etat": "vide"}, "notif": {"cle": b64(os.urandom(32)), "n": 0, "liste": []}, "semaine": "",
            "sim": {**neuf(DEPART["somme"], now), "actif": True}, "reel": neuf(DEPART["somme"], now),
            "solde": None, "taker": S.DEFAUT["frais"], "erreurs": {}}
        if "but" in self.e:  # avant : un seul objectif pour les deux modes
            but = self.e.pop("but")
            self.e["buts"] = {k: {"montant": but["montant"], "t": but["atteint"].get(n)} for k, n in (("sim", "Simulation"), ("reel", "Réel"))} if but else {}
        self.prix, self.infos, self.series, self.probleme, self.dispo, self.brut = {}, {}, {}, "", {}, {}
        self.prix_t = None
        self.passe = {}  # bougies horaires déjà lues aux passages d'avant : {paire: [début demandé, bougies]}
        sauver = lambda: enregistrer(self.e)
        self.prive = prive
        self.courtier_sim = Virtuel(client, self.e["taker"])
        self.sim = Compte("Simulation", self.e["sim"], self.courtier_sim, self.e["reglages"], self.noter, self.prevenir)
        self.reel = Compte("Réel", self.e["reel"], RevolutXReel(prive, attendre=attendre) if prive else None,
                           self.e["reglages"], self.noter, self.prevenir, sauver)
        self.poches = poche.Poches(self.e, RevolutXReel(prive, attendre=attendre) if prive else None, self.noter, self.prevenir, sauver)
        self.poches.retirer()
        if not self.e.get("preuve_libre"):  # 27/12/2026 : le propriétaire a demandé de ne plus attendre une règle prouvée
            avant, self.e["reglages"]["preuve"], self.e["preuve_libre"] = self.e["reglages"].get("preuve"), False, True
            if avant and self.e["reel"]["actif"]:
                self.noter("Protection « règle prouvée » retirée à ta demande : le réel peut acheter", "alerte")
                self.prevenir("Réel : les achats reprennent", "Protection retirée à ta demande. Le stop et la perte totale maximum restent.")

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
                                    "genre": genre, "muet": self.nuit() and not urgent, "courbe": self._petite(paire),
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
    def cfg(self):
        r = self.e["reglages"]
        p = PROFILS[r["profil"]]
        return {**S.DEFAUT, "frais": self.e["taker"], "stop_atr": p["stop_atr"], "score_min": p["score_min"], "ratio_net": 2.0,
                "stop_fixe": r["stop"], "objectif_fixe": r["objectif"], "part": r["part"], "suiveur": False, "duree_max": 96,
                "trades_jour": r["trades_jour"], "perte_jour": 100, "perte_semaine": 100, "drawdown_max": r["perte_totale"]}

    def regler(self, n):
        r = dict(self.e["reglages"])
        for k, (a, z, nom) in BORNES.items():
            if k not in n:
                continue
            x = n[k]
            if x is None and k in ("stop", "objectif", "perte_jour"):
                r[k] = None
                continue
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not a <= x <= z:
                raise ValueError(f"{nom} : entre {a:g} et {z:g}")
            r[k] = int(x) if k == "trades_jour" else round(float(x), 2)
        if "profil" in n:
            if n["profil"] not in PROFILS:
                raise ValueError("Profil inconnu")
            r["profil"] = n["profil"]
        if "cryptos" in n:
            r["cryptos"] = [c for c in UNIVERS if c in n["cryptos"]]
            if not r["cryptos"]:
                raise ValueError("Choisis au moins une crypto")
        cout = 100 * S.cout_aller_retour(self.cfg(), 0.05)
        if r["stop"] and r["objectif"] and r["objectif"] - cout < r["stop"] + cout:
            raise ValueError("L'objectif doit dépasser le stop, frais compris")
        if r["somme"] != self.e["reglages"]["somme"]:
            if self.e["reel"]["position"] or self.e["reel"]["intention"]:
                raise ValueError("Attends que la position réelle soit vendue pour changer la somme")
            self._repartir(self.reel, r["somme"], self.e["reel"]["actif"])
            if not self.e.get("somme_sim"):
                self._repartir(self.sim, r["somme"], self.e["sim"]["actif"])
        self.e["reglages"].update(r)
        self.noter("Réglages enregistrés")
        return "Réglages enregistrés"

    def _repartir(self, compte, somme, actif):
        """Nouvelle partie : la courbe repart de la somme choisie, l'historique est gardé."""
        e, now = compte.e, self.now()
        garde = {"trades": e["trades"], "expire": e["expire"], "actif": actif}
        e.clear()
        e.update({**neuf(somme, now, max([t["partie"] for t in garde["trades"]] or [0]) + 1), **garde})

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

    def _c_reel_on(self, c):
        e, somme = self.e["reel"], self.e["reglages"]["somme"]
        if self.poches.reel_occupe():
            raise ValueError(f"L'ancien {self.poches.reel_occupe()} tient encore une position réelle. Vends-la d'abord.")
        if not self.prive:
            raise ValueError("La clé Revolut X n'est pas encore configurée")
        libre = self.lire_solde()
        if not e["position"] and libre < somme * self.e["reglages"]["part"] / 100:
            raise ValueError(f"Pas possible : {libre:.2f} € disponibles sur Revolut X pour {somme:g} € demandés")
        if not e["position"] and self.reel.valeur() <= somme * (1 - self.e["reglages"]["perte_totale"] / 100):
            self._repartir(self.reel, somme, False)
        if not [t for t in e["trades"] if t["partie"] == e["partie"]] and not e["position"]:
            self._repartir(self.reel, somme, False)  # premier départ : la simulation repart avec, sauf si elle a sa propre somme
            if not self.e.get("somme_sim"):
                self._repartir(self.sim, somme, True)
        e["actif"], e["raison"], e["expire"] = True, "", self.now() + DUREE_REEL * JOUR
        self.noter(f"Mode RÉEL allumé pour {DUREE_REEL} jours", "trade")
        self.prevenir(f"▶️ Réel : c'est parti pour {DUREE_REEL} jours", f"Je joue avec {eu(somme)} au maximum. Tu peux tout arrêter quand tu veux.")
        return "Le mode réel est allumé"

    def _c_reel_prolonger(self, c):
        """Repousse l'extinction. N'allume jamais un réel éteint."""
        if not self.e["reel"]["actif"]:
            raise ValueError("Le réel est éteint : il n'y a rien à prolonger")
        self.e["reel"]["expire"] = self.now() + DUREE_REEL * JOUR
        self.noter(f"Mode RÉEL prolongé de {DUREE_REEL} jours", "trade")
        return f"Le réel est prolongé de {DUREE_REEL} jours"

    def _c_reel_off(self, c):
        self.reel.arreter("éteint par toi")
        return "Plus aucun achat réel. Une position ouverte garde son stop."

    def _marquer(self, e, motif):
        if e["position"]:
            e["position"]["a_vendre"] = motif

    def _c_reel_vendre(self, c):
        self.poches.vendre("Vente demandée par toi")
        self.reel.arreter("vendu et éteint par toi")
        self._marquer(self.e["reel"], "Vente demandée par toi")
        return "Vente réelle demandée, mode réel éteint"

    def _c_sim_vendre(self, c):
        self._marquer(self.e["sim"], "Vente demandée par toi")
        return "Vente virtuelle demandée"

    def _c_sim_on(self, c):
        if self.sim.valeur() <= self.e["sim"]["somme"] * (1 - self.e["reglages"]["perte_totale"] / 100):
            self._repartir(self.sim, self.somme_sim(), True)
        self.e["sim"].update(actif=True, raison="")
        self.noter("Simulation mise en route")
        return "La simulation est en route"

    def _c_sim_off(self, c):
        self.sim.arreter("arrêtée par toi")
        return "Simulation arrêtée. Une position ouverte garde son stop."

    def _c_sim_urgence(self, c):
        self.sim.arreter("arrêt d'urgence")
        self._marquer(self.e["sim"], "Arrêt d'urgence")
        return "Simulation vendue et arrêtée"

    def _c_objectif(self, c):
        x, k, buts = c["montant"], c["mode"], self.e.setdefault("buts", {})
        if k not in ("sim", "reel"):
            raise ValueError("Mode inconnu")
        somme = self.e[k]["somme"]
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

    def _c_reste_vendre(self, c):
        """Vend ce que l'ancien Mode actif ou Mode lent tenait encore en réel."""
        self.poches.vendre("Vente demandée par toi")
        return "Vente demandée"

    def _surveiller_poches(self, ventes=False):
        souci = self.poches.surveiller(self.now(), self.prix, self.infos, ventes)
        if souci:
            self.probleme = souci
            if f"averti:{souci}" not in self.e["erreurs"]:
                self.e["erreurs"][f"averti:{souci}"] = self.now()
                self.prevenir("⚠️ Réel : regarde Revolut X", "Je n'arrive pas à contrôler une position. Vérifie qu'elle a bien un stop.", urgent=True)

    def _main(self):
        """Le compte « Trader » : argent inventé, ordres décidés par la personne."""
        if not self.prix:
            self.lire_marche()
        return self.e.get("main") or self.e.setdefault("main", manuel.neuf(manuel.DEPART, self.now()))

    def _c_main_achat(self, c):
        if c["paire"] not in [f"{u}-EUR" for u in UNIVERS]:
            raise ValueError("Crypto inconnue")
        p = manuel.acheter(self._main(), self.courtier_sim, c["paire"], c["montant"], c.get("stop"), c.get("objectif"), self.prix, self.now())
        return f"Acheté : {p['paire'].split('-')[0]} à {px(p['entree_prix'])}"

    def _c_main_vente(self, c):
        t = manuel.vendre(self._main(), self.courtier_sim, c["position"], self.now())
        return f"Vendu : {t['paire'].split('-')[0]}, {pc(100 * t['pnl'] / t['paye'])}"

    def _c_main_neuf(self, c):
        self.e["main"] = manuel.neuf(manuel.nombre(c["montant"], 10, SIM_MAX, "Argent virtuel"), self.now())
        return "C'est reparti avec ton argent virtuel"

    def essai_main(self):
        m = self.e.get("main")
        if not m:
            return
        try:
            for t in manuel.surveiller(m, self.courtier_sim, self.prix, self.now(), self.e["taker"] / 100):
                self.prevenir(f"{'✅' if t['pnl'] > 0 else '🔻'} Trader : {t['paire'].split('-')[0]} vendu, {pc(100 * t['pnl'] / t['paye'])}",
                              f"{'Ton objectif est touché' if t['motif'] == 'Objectif atteint' else 'Ton stop a joué'}. Argent virtuel : {eu(t['pnl'], True)}.",
                              genre="gain" if t["pnl"] > 0 else "perte", paire=t["paire"])
        except Exception as err:
            self.panne("Trader", err)

    def _c_preuve(self, c):
        """Protection du réel : attendre qu'une règle soit prouvée. La retirer demande le mot de passe dans la page."""
        self.e["reglages"]["preuve"] = bool(c["actif"])
        self.noter("Protection du réel " + ("remise" if c["actif"] else "retirée par toi"), "info" if c["actif"] else "alerte")
        return "Le réel attend une règle prouvée" if c["actif"] else "Protection retirée : le réel peut acheter"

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
                appel({"topic": n["sujet"], "title": titre, "message": texte, "click": PAGE, "priority": 4 if m.get("urgent") else 1 if m.get("muet") else 3})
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

    def _c_sim_repartir(self, c):
        self._repartir(self.sim, self.somme_sim(), True)
        return "La simulation repart de zéro"

    def somme_sim(self):
        return self.e.get("somme_sim") or self.e["reglages"]["somme"]

    def _c_sim_somme(self, c):
        """Argent virtuel au choix, sans aucun effet sur le réel. Vide : même somme que le réel."""
        x = c["montant"]
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or not 1 <= x <= SIM_MAX):
            raise ValueError(f"Simulation : entre 1 et {SIM_MAX} €")
        self.e["somme_sim"] = None if x is None else round(float(x), 2)
        self._repartir(self.sim, self.somme_sim(), True)
        self.e.setdefault("buts", {}).pop("sim", None)
        self.noter(f"Simulation : nouveau départ avec {self.somme_sim():.2f} €")
        return "La simulation repart avec ta somme"

    def _c_test(self, c):
        self.e["test"] = {"etat": "demande"}
        return "Test sur un an demandé"

    def urgence(self):
        self._c_reel_vendre(None)
        self._c_sim_vendre(None)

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

    def analyser(self):
        """Une fois par heure : décisions pour chaque crypto, puis achat éventuel."""
        now = self.now()
        cible = now - now % HEURE - HEURE
        courbes = self.e.setdefault("courbes", {})
        if self.e["heure_faite"] >= cible:
            if not courbes:  # premier passage de cette version : juste de quoi dessiner l'écran Marché
                for p in self.infos:
                    self._courbe(p, self.client.bougies(p, cible - 170 * HEURE, self.now()))
            return
        choisies = [p for p in self.infos if p == "BTC-EUR" or p.split("-")[0] in self.e["reglages"]["cryptos"]]
        choix = self._analyser_lot(choisies, cible, 10)
        self.e["heure_faite"] = cible
        for d in sorted(choix, key=lambda d: -d["score"]):
            self._proposer(d)
        try:  # cryptos seulement surveillées : après les achats éventuels, et sans pouvoir gêner la suite
            autres = [p for p in self.infos if p not in choisies]
            self._analyser_lot([p for k, p in enumerate(autres) if p not in self.e["decisions"] or (cible // HEURE + k) % TOUR == 0], cible, 1)
        except Exception as err:
            self.panne("Cryptos surveillées", err)
        try:
            vus = sum(autopsie.suivre(c.e["trades"], self.brut, self.now()) for c in (self.sim, self.reel))
            if vus:
                self.noter(f"Autopsie : {vus} trade{'s' if vus > 1 else ''} fini{'s' if vus > 1 else ''} examiné{'s' if vus > 1 else ''} après 24 h")
        except Exception as err:
            self.panne("Autopsie", err)
        self.noter(f"Analyse : {len(self.infos)} cryptos, {len(choix)} signal(s) d'achat")

    def _bougies(self, p, cible):
        """120 jours de bougies horaires. Le passé ne change pas : on ne redemande que les deux derniers jours, et on vérifie
        qu'ils collent avec ce qui était gardé. Chacune son tour, une crypto est relue en entier."""
        debut, (de, b) = cible - 120 * JOUR, self.passe.get(p, (None, []))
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
        """Décision pour chaque paire ; renvoie celles à proposer à l'achat."""
        if not paires:
            return []
        absentes = list(paires)
        for k in range(essais):
            for p in list(absentes):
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
        choix, cfg = [], self.cfg()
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
                d = S.decider(f, len(f["t"]) - 1, cfg, spread, btc["t1j"][-1] if btc else None)
                d["prix"] = f["c"][-1]
                if douteux:  # la note reste visible, mais aucun achat sur des prix douteux
                    d["blocages"] = douteux + d["blocages"]
                    if d["decision"] == "BUY":
                        d["decision"] = "BLOCKED"
                if d["decision"] == "BUY" and p.split("-")[0] not in self.e["reglages"]["cryptos"]:
                    d["decision"], d["blocages"] = "BLOCKED", ["Crypto que tu n'as pas choisie"]
            d.update(paire=p, bougie=cible)
            if p in self.series and t:
                try:  # mémoire seulement : ne doit jamais gêner une décision
                    memoire.noter(self.e, d, cfg, spread)
                    memoire.suivre(self.e, p, f, cfg)
                except Exception as err:
                    self.panne("Mémoire", err)
            self.e["decisions"][p] = d
            if d["decision"] == "BUY":
                choix.append(d)
            if p in self.series and self.series[p]["t"][-1] == cible:
                try:  # dessin seulement : ne doit jamais gêner une décision
                    f = self.series[p]
                    self.e.setdefault("signaux", {})[p] = B.signaux(f, btc, cfg)
                    self.e.setdefault("attentes", {})[p] = S.attentes(f, len(f["t"]) - 1)
                except Exception as err:
                    self.panne("Signaux passés", err)
        return choix

    def _courbe(self, p, b):
        """Prix de clôture des 7 derniers jours, heure par heure, sans trou."""
        if not b:
            return
        prix, c, v = {x[0]: x[4] for x in b}, [], None
        for k in range(168, -1, -1):
            v = prix.get(b[-1][0] - k * HEURE, v)
            c.append(v)
        self.e["courbes"][p] = {"t": b[-1][0] + HEURE, "c": [x and float(f"{x:.6g}") for x in c]}

    def _proposer(self, d):
        """Le même signal est proposé aux deux comptes."""
        refus = {}
        for c in (self.sim, self.reel):
            now = self.now()
            motif = c.interdits(now)
            if c is self.reel and not self.prive:
                motif = ["Clé Revolut X absente"]
            if now % HEURE > 40 * 60_000:
                motif = ["Signal trop ancien"]
            if not motif:
                try:
                    r = c.acheter(d, self.prix, self.infos, now, self.prix_t)
                    motif = [r] if r else []
                except Exception as err:  # un compte en panne ne doit pas bloquer l'autre
                    motif = [self.panne(c.nom, err)]
            if motif:
                refus[c.nom] = motif[0]
        d["refus"] = refus
        for m in self.e.get("memoire", [])[-60:]:  # ce que la Garde a répondu, au même moment
            if m["id"] == f"{d['paire']}:{d['bougie']}":
                m["refus"] = dict(refus)

    # ----------------------------------------------------------------- passage
    def passage(self):
        self.lire_marche()
        if self.prive:
            try:
                self.lire_solde()
                f = self.prive.frais()
                if f:
                    self.e["taker"] = self.courtier_sim_frais(f[1])
            except Exception as err:
                self.e["solde"] = {"erreur": self.panne("Compte Revolut X", err), "t": self.now()}
        self._surveiller()
        self._surveiller_poches()
        self.analyser()
        self._surveiller(seulement_ventes=True)
        self._surveiller_poches(ventes=True)
        if self.e["test"]["etat"] in ("vide", "demande"):
            self.tester()
        self.essai_lent()
        self.essai_main()
        self.resumer()
        self.annoncer()
        self.lire_actus()
        if self.prive and self.e["reel"]["position"] is None:
            try:
                self.lire_solde()
            except ErreurAPI:
                pass

    def essai_lent(self):
        """Règles lentes, argent inventé. Une panne ici ne gêne jamais le bot."""
        try:
            now, lus = self.now(), {}

            def jours(k):
                if k not in lus:
                    lus[k] = self.client.bougies(f"{k}-EUR", (now // JOUR - 365) * JOUR, now, 1440)
                return lus[k]
            lent.passer(self.e, self.prix, jours, now, self.e["taker"] / 100)
            ok = (self.e.get("lent") or {}).get("jour") == now // JOUR
            print(f"::notice::Règles lentes : {'décision du jour faite' if ok else 'pas de décision, il manque un prix'}")
        except Exception as err:
            self.panne("Règles lentes", err)
            print(f"::warning::Règles lentes en panne ({type(err).__name__})")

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

    def courtier_sim_frais(self, taker):
        self.courtier_sim.f = taker / 100
        return taker

    def _surveiller(self, seulement_ventes=False):
        for c in (self.sim, self.reel):
            if c is self.reel and not self.prive:
                if c.e["position"]:
                    self.probleme = self.panne("Réel", ErreurAPI("clé absente alors qu'une position est ouverte"))
                continue
            if seulement_ventes and not (c.e["position"] or {}).get("a_vendre"):
                continue
            try:
                c.surveiller(self.now(), self.prix, self.infos)
            except Exception as err:
                texte = self.panne(c.nom, err)
                if c is self.reel:
                    self.probleme = texte
                    if c.e["position"] and f"averti:{texte}" not in self.e["erreurs"]:
                        self.e["erreurs"][f"averti:{texte}"] = self.now()
                        self.prevenir("⚠️ Réel : regarde Revolut X", "Je n'arrive pas à contrôler ta position. Vérifie qu'elle a bien un stop.", urgent=True)

    def tester(self):
        try:
            fin = self.now()
            donnees = {f"{c}-EUR": self.client.bougies(f"{c}-EUR", fin - fin % HEURE - 418 * JOUR, fin)
                       for c in self.e["reglages"]["cryptos"] if f"{c}-EUR" in self.infos}
            r = B.rapport(donnees, self.cfg(), self.e["reglages"]["somme"])
            self.e["test"] = {"etat": "fini", "t": fin, "resultat": r, "reglages": dict(self.e["reglages"])}
        except Exception as err:
            self.e["test"] = {"etat": "erreur", "t": self.now(), "texte": self.panne("Test", err)}

    def graphes(self, ancien=lambda nom: None):
        """Bougies 1 h, 4 h et 1 jour pour la page Graphiques. Données publiques, donc non chiffrées."""
        now, sortie, jours = self.now(), {}, {}
        cible = now - now % HEURE - HEURE
        propre = lambda b: [[x[0], *(float(f"{v:.7g}") for v in x[1:])] for x in b]
        for p in self.infos:
            nom = p.split("-")[0]
            g = ancien(nom)
            suivie = nom in self.e["reglages"]["cryptos"]
            try:
                if not g or not g["h"] or g["h"][-1][0] < (cible if suivie else cible - (TOUR - 1) * HEURE):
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
        return {**sortie, "jour": jours}

    def _var24(self, p):
        """Variation sur 24 h en %, ou None si une des deux valeurs manque."""
        c, bid = (self.e.get("courbes", {}).get(p) or {}).get("c") or [], self.prix.get(p, {}).get("bid")
        return 100 * (bid / c[-25] - 1) if bid and len(c) >= 25 and c[-25] else None

    def _sur24(self, p):
        v = self._var24(p)
        return "" if v is None else f", {pc(v)} sur 24 h"

    def _avis(self, p):
        """Ce que pense le bot, sans pousser à acheter."""
        d = self.e["decisions"].get(p) or {}
        if any((c.e["position"] or {}).get("paire") == p for c in (self.sim, self.reel)):
            return "en a déjà"
        return {"BUY": "y voit un signal d'achat", "BLOCKED": "préfère ne pas y toucher"}.get(d.get("decision"), "n'y voit pas de signal") + f" (note {d.get('score', 0)} sur 100)"

    def annoncer(self):
        """Repère Bitcoin, alertes de prix, fortes variations, objectif et bilan du soir."""
        now, e = self.now(), self.e
        btc, h = self.prix.get("BTC-EUR", {}).get("bid"), e.get("courbes", {}).get("BTC-EUR")
        for c in (self.sim, self.reel):  # prix du Bitcoin au départ de la partie, pour comparer
            r = c.e.get("btc0")
            if btc and (not r or r["partie"] != c.e["partie"]):
                k = -1 - round((h["t"] - c.e["debut"]) / HEURE) if h and c.e["debut"] < h["t"] else None
                passe = h["c"][k] if k is not None and -k <= len(h["c"]) else None
                c.e["btc0"] = {"partie": c.e["partie"], "prix": passe or btc, "t": c.e["debut"] if passe else now}
        reste = []
        for a in e.get("alertes", []):
            bid = self.prix.get(a["paire"], {}).get("bid")
            if a.get("genre") in ("pct", "note"):
                nom, v = a["paire"].split("-")[0], self._var24(a["paire"])
                note = (e["decisions"].get(a["paire"]) or {}).get("score")
                if a["genre"] == "pct" and v is not None and abs(v) >= a["prix"]:
                    self.prevenir(f"🎯 {nom} : {pc(v)} en 24 h", f"Tu voulais être prévenu à partir de {a['prix']:g} %. Il est à {px(bid) if bid else 'un prix inconnu'}.", "marche", genre="alerte", paire=a["paire"])
                elif a["genre"] == "note" and note is not None and note >= a["prix"]:
                    self.prevenir(f"🎯 {nom} : note {note} sur 100", "Une bonne note n'est pas une chance de gagner. Le bot décide seul.", "marche", genre="alerte", paire=a["paire"])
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
                              f"Il est à {px(self.prix[p]['bid'])}. Le bot {self._avis(p)}.", "marche", genre="alerte", paire=p)
        for k, c in (("sim", self.sim), ("reel", self.reel)):
            but = e.get("buts", {}).get(k)
            if but and not but["t"] and (c.e["actif"] or c.e["position"]) and c.valeur() >= but["montant"]:
                but["t"] = now
                self.prevenir(f"🏆 {c.nom} : objectif atteint !", f"Tu voulais {eu(but['montant'])}, tu es à {eu(c.valeur())}. Tu peux t'en fixer un nouveau.", genre="gain")
        d = datetime.fromtimestamp(now / 1000, ZoneInfo("Europe/Paris"))
        jour = d.strftime("%Y-%m-%d")
        if d.hour >= 20 and e.get("soir") != jour:
            e["soir"], minuit, m = jour, int(d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000), []
            for c in (self.sim, self.reel):
                nb = sum(t["sortie"] >= minuit for t in c.e["trades"])
                if c is self.reel and not (nb or c.e["actif"] or c.e["position"]):
                    continue
                v = self._du_jour(c, minuit)
                m.append((c.nom, 100 * v / (c.valeur() - v or 1), f"{c.nom} : {eu(v, True)} aujourd'hui, tu en es à {eu(c.valeur())}. "
                          + (f"{nb} vente{'s' if nb > 1 else ''}." if nb else f"Il garde du {c.e['position']['paire'].split('-')[0]}." if c.e["position"] else "Rien vendu.")))
            nom, v, _ = m[-1]  # le réel s'il tourne, sinon la simulation
            titre = f"journée calme ({nom.lower()})" if abs(v) < .05 else f"{pc(v)} aujourd'hui ({nom.lower()})"
            self.prevenir(f"🌙 {titre[0].upper()}{titre[1:]}", "\n".join(x[2] for x in m), "bilan")

    def _du_jour(self, c, minuit):
        avant = [v for t, v in c.e["courbe"] if t < minuit]
        return c.valeur() - (avant[-1] if avant else c.e["courbe"][0][1])

    def resumer(self):
        d = datetime.fromtimestamp(self.now() / 1000, ZoneInfo("Europe/Paris"))
        semaine = d.strftime("%G-%V")
        if d.weekday() != 6 or d.hour < 18 or self.e["semaine"] == semaine:
            return
        self.e["semaine"] = semaine
        morceaux = []
        for c in (self.sim, self.reel):
            tr = [t for t in c.e["trades"] if t["sortie"] > self.now() - 7 * JOUR]
            if c is self.reel and not tr and not c.e["actif"]:
                continue
            g = sum(t["pnl"] > 0 for t in tr)
            morceaux.append(f"{c.nom} : {g} vente{'s' if g > 1 else ''} gagnante{'s' if g > 1 else ''} sur {len(tr)}, {eu(sum(t['pnl'] for t in tr), True)}."
                            if tr else f"{c.nom} : aucune vente, le bot a attendu.")
        self.e["resume"] = {"t": self.now(), "texte": re.sub("[‹›]", "", " ".join(morceaux))}
        self.prevenir("📅 Ta semaine avec le bot", "\n".join(morceaux), "bilan")

    def _donnees(self):
        l = self.e.get("donnees", {})
        return sum(not x for x in l.values()), len(l)

    # ------------------------------------------------------------------- page
    def vue(self):
        now = self.now()
        minuit = int(datetime.fromtimestamp(now / 1000, ZoneInfo("Europe/Paris")).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
        sold = self.e.get("soldes", [])

        def compte(c):
            e = c.e
            tr = c._trades()
            courbe = e["courbe"]
            pas = max(1, len(courbe) // 500)
            g = [t["pnl"] for t in tr if t["pnl"] > 0]
            p = [t["pnl"] for t in tr if t["pnl"] <= 0]
            return {**{k: e[k] for k in ("somme", "actif", "raison", "expire", "debut", "position", "partie")},
                    "valeur": c.valeur(), "courbe": courbe[::pas] + courbe[-1:], "trades": e["trades"][::-1][:300],
                    "attente": c.interdits(now), "intention": bool(e["intention"]),
                    "btc0": e.get("btc0") if (e.get("btc0") or {}).get("partie") == e["partie"] else None,
                    "garde": garde.etat(e, self.e["reglages"], tr, now, *self._donnees()), "autopsie": autopsie.resume(e["trades"]), "jour": self._du_jour(c, minuit), "frais_tout": sum(t["frais"] for t in e["trades"]) + (e["position"] or {}).get("frais", 0),
                    "gains": sum(g), "pertes": sum(p), "nb": len(tr), "gagnants": len(g),
                    "frais": sum(t["frais"] for t in tr) + (e["position"] or {}).get("frais", 0)}
        return {"now": now, "erreur": self.probleme, "sim": compte(self.sim), "reel": compte(self.reel),
                "cle": bool(self.prive), "solde": self.e["solde"], "taker": self.e["taker"], "reglages": self.e["reglages"],
                "profils": PROFILS, "bornes": BORNES, "classiques": CLASSIQUES, "silence": bool(self.e.get("silence")), "actus": (self.e.get("actus") or {}).get("l", []), "agenda": self.e.get("agenda"),
                "apk": APK, "univers": [p.split("-")[0] for p in self.infos] or UNIVERS,
                "marche": [{"paire": p, **self.prix.get(p, {}), "d": self.e["decisions"].get(p),
                            "h": self.e.get("courbes", {}).get(p), "sig": self.e.get("signaux", {}).get(p),
                            "att": self.e.get("attentes", {}).get(p)} for p in self.infos],
                "memoire": self.e.get("memoire", [])[-250:][::-1], "bilan_memoire": memoire.resume(self.e), "douteuses": {p: r for p, r in self.e.get("donnees", {}).items() if r},
                "version": S.VERSION, "lent": lent.vue(self.e, self.prix), "restes": self.poches.vue(), "main": manuel.vue(self.e.get("main"), self.prix, self.e["taker"] / 100), "journal": self.e["journal"][:120], "test": self.e["test"], "commandes": self.e["commandes"],
                "noms": S.NOMS, "resume": self.e.get("resume"), "notif": self.e["notif"]["cle"],
                "buts": self.e.get("buts", {}), "somme_sim": self.e.get("somme_sim"), "sim_max": SIM_MAX, "duree": DUREE_REEL, "ntfy": self.e.get("ntfy") or {"mode": "off"}, "alertes": self.e.get("alertes", []), "soldes": sold[::max(1, len(sold) // 400)] + sold[-1:]}


# ------------------------------------------------------------------ programme
def principal(etat, site, commande="", action="", client=None, prive=None, mdp=None, attendre=time.sleep, horloge=None,
              pousser=None):
    etat, site = Path(etat), Path(site)
    site.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(__file__).with_name("page.html"), site / "index.html")
    shutil.copy(Path(__file__).with_name("geist.woff2"), site / "geist.woff2")
    for f in ("icone.png", "icone-512.png", "app.webmanifest"):
        shutil.copy(Path(__file__).with_name(f), site / f)
    shutil.copytree(Path(__file__).with_name("js"), site / "js", dirs_exist_ok=True)
    (site / "js" / "regles.txt").write_text(ia.REGLES)  # les mêmes règles pour l'IA rapide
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
        if ancien.startswith(b"SQLite format 3"):  # première version : simulation à 1 000 €
            ancien, note = None, "Nouvelle version : simulation et réel côte à côte"
        else:
            ancien = json.loads(ancien)

    def enregistrer(e):
        etat.parent.mkdir(parents=True, exist_ok=True)
        etat.write_bytes(coffre.fermer(json.dumps(e, ensure_ascii=False).encode(), b"acti"))
        if pousser:
            pousser()

    def ancien_graphe(nom):
        """Reprend les bougies déjà en ligne : inutile de les redemander à Revolut X."""
        page = os.environ.get("ACTI_PAGE")
        try:
            return json.loads(urllib.request.urlopen(f"{page}bougies/{nom}.json?{time.time():.0f}", timeout=8).read()) if page else None
        except Exception:
            return None

    def ancien_passe():
        page = os.environ.get("ACTI_PAGE")
        try:
            return json.loads(gzip.decompress(urllib.request.urlopen(f"{page}bougies/passe.json.gz?{time.time():.0f}", timeout=20).read())) if page else None
        except Exception:
            return None

    cle_ko = None
    if prive is None and os.environ.get("REVX_CLE") and os.environ.get("REVX_PRIVEE"):
        try:
            prive = ComptePrive(os.environ["REVX_CLE"], os.environ["REVX_PRIVEE"], os.environ.get("ACTI_API", BASE))
        except Exception:
            cle_ko = ValueError("Clé privée illisible : recopie-la en entier dans le secret REVX_PRIVEE")
    r = Robot(ancien, client or RevolutX(os.environ.get("ACTI_API", BASE)), prive, horloge, attendre, enregistrer)
    if note:
        r.noter(note)
    if cle_ko:
        r.e["solde"] = {"erreur": r.panne("Compte Revolut X", cle_ko), "t": r.now()}
    if action == "urgence":
        r.urgence()
    elif action == "test":
        r._c_test(None)
    if commande:
        try:
            r.commander(json.loads(coffre.ouvrir(base64.b64decode(commande, validate=True), b"acti-commande")))
        except (InvalidTag, ValueError, KeyError):
            print("::warning::Commande illisible, ignorée")
    try:
        r.reprendre_passe(ancien_passe())
        r.passage()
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
        try:
            for nom, g in r.graphes(ancien_graphe).items():
                (site / "bougies" / f"{nom}.json").write_text(json.dumps(g, separators=(",", ":")))
            if r.passe:
                (site / "bougies" / "passe.json.gz").write_bytes(gzip.compress(json.dumps(r.passe, separators=(",", ":")).encode(), 5))
        except Exception as err:  # un graphique en moins ne doit jamais gêner le bot
            r.panne("Graphiques", err)
    publier({"d": b64(coffre.fermer(json.dumps(r.vue(), ensure_ascii=False).encode(), b"acti")), "tours": TOURS})
    iv, n = os.urandom(12), r.e["notif"]
    reel = r.reel.e["actif"] or bool(r.reel.e["position"]) or bool(r.poches.reel_occupe())
    c = r.reel if reel else r.sim
    jour0 = datetime.fromtimestamp(r.now() / 1000, ZoneInfo("Europe/Paris")).replace(hour=0, minute=0, second=0, microsecond=0)
    petit = {"solde": (r.e["solde"] or {}).get("total"), "reel": reel, "actif": c.e["actif"], "valeur": c.valeur(),
             "jour": r._du_jour(c, int(jour0.timestamp() * 1000)), "pos": (c.e["position"] or {}).get("paire", "").split("-")[0] or None}
    if r.poches.restes():  # ce que l'ancien mode réel tient encore compte aussi
        petit["pos"] = petit["pos"] or " ".join(x["paire"].split("-")[0] for x in r.poches.vue()) or None
    iw = os.urandom(12)
    widget = b64(iw + AESGCM(base64.b64decode(n["cle"])).encrypt(iw, json.dumps(petit).encode(), None))
    (site / "notif.json").write_text(json.dumps({"t": r.now(), "w": widget, "d": b64(iv + AESGCM(base64.b64decode(n["cle"])).encrypt(
        iv, json.dumps(n["liste"], ensure_ascii=False).encode(), None))}))
    return r


if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2], os.environ.get("COMMANDE", ""), os.environ.get("ACTION", ""),
              pousser=(lambda: subprocess.run(["bash", "pousser_etat.sh", sys.argv[1]], check=True, timeout=60))
              if os.environ.get("GITHUB_ACTIONS") else None)
