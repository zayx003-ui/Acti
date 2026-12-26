"""Un passage du bot sur GitHub : lire l'état chiffré, agir une fois, tout rechiffrer.

Usage : python nuage.py ETAT_CHIFFRE DOSSIER_SITE [action]
Le mot de passe vient du secret GitHub ACTI_MDP. Il n'est jamais affiché ni enregistré.
Simulation uniquement : aucun ordre réel, aucune clé Revolut.
"""
import base64
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from moteur import HEURE, UNIVERS, Moteur
from revolutx import BASE, ErreurAPI, RevolutX

TOURS, MINI = 600_000, 14
ACTIONS = ("passage", "pause", "reprendre", "urgence", "vendre", "test")


def _cle(mdp, sel):
    return PBKDF2HMAC(SHA256(), 32, sel, TOURS).derive(mdp.encode())


def chiffrer(donnees, mdp):
    sel, iv = os.urandom(16), os.urandom(12)
    return sel + iv + AESGCM(_cle(mdp, sel)).encrypt(iv, donnees, b"acti")


def dechiffrer(bloc, mdp):
    return AESGCM(_cle(mdp, bloc[:16])).decrypt(bloc[16:28], bloc[28:], b"acti")


def publier(site, contenu):
    (site / "donnees.json").write_text(json.dumps(contenu), encoding="utf-8")


def passage(m, action, attendre=time.sleep):
    """Une visite : prix, stop, analyse de l'heure si elle n'est pas faite."""
    dispo = m.client.paires()
    noms = [f"{c}-{m.devise}" for c in UNIVERS]
    m.paires = {n: dispo[n] for n in noms if n in dispo}
    m.absentes = [n for n in noms if n not in dispo]
    if not m.paires:
        raise ErreurAPI(f"Aucune paire en {m.devise} disponible")
    if action == "vendre":
        m.fermer()
    m.battement()
    cible = m.maintenant() - m.maintenant() % HEURE - HEURE
    for _ in range(12):  # les bougies peuvent arriver avec un peu de retard
        m.analyse_horaire()
        if m.heure_faite >= cible:
            break
        attendre(30)
    m.battement()  # exécute tout de suite une vente décidée par l'analyse
    if action == "test" or m.test["etat"] == "vide":
        m.test = {"etat": "en cours", "texte": ""}
        m._tester(365)
        m._ecrire("test", m.test)
        m.battement()


def principal(etat, site, action="passage", client=None, mdp=None, attendre=time.sleep):
    etat, site = Path(etat), Path(site)
    site.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(__file__).with_name("page.html"), site / "index.html")
    mdp = os.environ.get("ACTI_MDP", "") if mdp is None else mdp
    if action not in ACTIONS:
        raise SystemExit("Action inconnue")
    if len(mdp) < MINI:
        publier(site, {"probleme": f"Le mot de passe du bot n'est pas configuré, ou fait moins de {MINI} caractères."})
        print("::warning::Secret ACTI_MDP absent ou trop court : le bot ne démarre pas")
        try:  # données publiques seulement : dit si Revolut X accepte ce serveur
            c = client or RevolutX(os.environ.get("ACTI_API", BASE))
            p = c.paires()
            t, prix = c.prix(["BTC-EUR"])
            f = int(t or time.time() * 1000) // HEURE * HEURE
            n, v = len(c.bougies("BTC-EUR", f - 5 * HEURE, f)), c.carnet("BTC-EUR")
            absentes = [x for x in UNIVERS if f"{x}-EUR" not in p]
            print(f"::notice::Revolut X répond : {len(p)} paires, heure {t}, prix {prix}, {n}/5 bougies, "
                  f"carnet {len(v[0])}/{len(v[1])}, absentes en EUR : {absentes}")
        except Exception as e:
            print("::warning::Test Revolut X échoué :", str(e).replace("\n", " ")[:300])
        return False
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "acti.db"
        if etat.exists():
            try:
                base.write_bytes(dechiffrer(etat.read_bytes(), mdp))
            except InvalidTag:  # surtout ne pas écraser l'ancien état
                publier(site, {"probleme": "Le mot de passe a changé : l'ancien état ne peut plus être lu."})
                print("::warning::Mot de passe différent de celui de l'état enregistré")
                return False
        m = Moteur(client or RevolutX(os.environ.get("ACTI_API", BASE)), str(base))
        m.retard_max, m.coupure_normale = 40 * 60_000, 3 * HEURE
        m.test = m._lire("test", {"etat": "vide"})
        if action == "pause":
            m.pause()
        elif action == "urgence":
            m._mode("urgence", "demandé par toi")  # la vente part au premier battement
        m.etape = ""
        try:
            passage(m, action, attendre)
            if action == "reprendre":
                m.reprendre()
            print("Passage réussi")
        except ErreurAPI as e:
            m.erreur = str(e)
            m.noter(str(e), "alerte")
            print("::warning::Revolut X n'a pas répondu correctement :", str(e).replace("\n", " ")[:200])
        clair = json.dumps(m.etat(), ensure_ascii=False).encode()
        m.db.execute("DELETE FROM bougies")  # retéléchargeables : inutile de les garder
        m.db.execute("DELETE FROM etat WHERE cle LIKE 'debut:%'")
        m.db.commit()
        m.db.close()
        propre = Path(d) / "propre.db"
        with_db = sqlite3.connect(base)
        with_db.execute("VACUUM INTO ?", (str(propre),))
        with_db.close()
        etat.parent.mkdir(parents=True, exist_ok=True)
        etat.write_bytes(chiffrer(propre.read_bytes(), mdp))
    publier(site, {"d": base64.b64encode(chiffrer(clair, mdp)).decode(), "tours": TOURS})
    return True


if __name__ == "__main__":
    principal(*sys.argv[1:4])
