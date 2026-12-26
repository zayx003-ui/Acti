"""Petite IA de l'assistant. Elle tourne dans la machine GitHub, sans aucun service extérieur.

Elle ne fait que répondre à une question : elle n'a ni les clés Revolut X, ni accès aux commandes, ni à l'état du bot.
La question et la réponse circulent chiffrées ; rien n'est écrit dans les journaux.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PORT = 8089
AGE_MAX = 15 * 60_000
REGLES = """Tu es l'assistant de l'application ACTI, le bot crypto d'un débutant. Tu réponds en français simple, en le tutoyant.
Règles à suivre toujours :
- Réponds en 2 à 5 phrases courtes. Pas de titre, pas de tableau.
- Pour les chiffres, utilise uniquement les FAITS ci-dessous, sans les modifier. S'il manque une information, dis-le. N'invente jamais un prix, un gain, une date ou une actualité.
- Tu ne peux rien faire dans l'application : ni acheter, ni vendre, ni changer un réglage. Si on te le demande, dis où aller dans l'application.
- Ne promets jamais un gain, ne prédis jamais un prix et ne conseille jamais de miser plus. Si on te demande quoi acheter, explique ce que voit le bot et rappelle que la personne peut perdre son argent.
- La simulation utilise de l'argent inventé ; le réel utilise de vrais euros. Ne les confonds jamais.
- Explique les mots techniques avec une image simple.
- Ne demande jamais de mot de passe ni de clé."""


def messages(d):
    fil = [{"role": "system", "content": REGLES + "\n\nFAITS :\n" + str(d["faits"])[:7000]}]
    for m in d.get("fil", [])[-4:]:
        fil.append({"role": "user" if m.get("moi") else "assistant", "content": str(m.get("t", ""))[:600]})
    return [*fil, {"role": "user", "content": str(d["question"])[:500]}]


def demander(d, port=PORT):
    corps = {"messages": messages(d), "max_tokens": 320, "temperature": .3, "top_p": .9, "chat_template_kwargs": {"enable_thinking": False}}
    q = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(corps).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=240) as r:
        t = json.load(r)["choices"][0]["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()


def allumer(moteur, modele, port=PORT):
    """Lance le moteur sans lui passer le moindre secret."""
    p = subprocess.Popen([moteur, "-m", modele, "--port", str(port), "--host", "127.0.0.1", "-c", "6144", "-t", str(os.cpu_count()), "-np", "1", "--jinja"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin", "HOME": "/tmp"})
    for _ in range(240):
        if p.poll() is not None:
            raise RuntimeError("moteur arrêté")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return p
        except OSError:
            time.sleep(.5)
    raise RuntimeError("moteur trop lent")


def principal(moteur, modele, sortie):
    from robot import Coffre
    coffre = Coffre(os.environ["ACTI_MDP"])
    d = json.loads(coffre.ouvrir(base64.b64decode(os.environ["QUESTION"], validate=True), b"acti-ia-question"))
    if not re.fullmatch(r"[0-9a-f-]{36}", d["id"]) or not abs(time.time() * 1000 - d["t"]) < AGE_MAX:
        raise ValueError("question périmée")
    p = None
    try:
        p = allumer(moteur, modele)
        rep = {"ok": True, "texte": demander(d)}
    except (OSError, RuntimeError, ValueError, KeyError) as err:
        rep = {"ok": False, "texte": ""}
        print(f"::warning::L'IA n'a pas répondu ({type(err).__name__})")
    finally:
        if p:
            p.kill()
    Path(sortie, d["id"] + ".enc").write_text(base64.b64encode(coffre.fermer(json.dumps(rep, ensure_ascii=False).encode(), b"acti-ia-reponse")).decode())


if __name__ == "__main__":
    try:
        principal(*sys.argv[1:4])
    except Exception as err:
        print(f"::error::Question illisible ({type(err).__name__})")
        sys.exit(1)
