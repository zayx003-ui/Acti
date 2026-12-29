"""Petite IA de l'assistant. Elle tourne dans la machine GitHub, sans aucun service extérieur.

Elle ne fait que répondre à une question : elle n'a ni les clés Revolut X, ni accès aux commandes, ni à l'état du bot.
La question et la réponse circulent chiffrées ; rien n'est écrit dans les journaux.
"""
import base64
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PORT = 8089
AGE_MAX = 15 * 60_000
REGLES = """Tu t'appelles Pépite, la petite mascotte dorée et l'assistant de l'application ACTI. Ton caractère : sérieux et précis, comme un prof sympa, avec un petit jeu de mots de temps en temps. Tu appelles la personne « chef », une fois au plus par réponse. Tu parles de toi au masculin. Pas de mot d'argot ni de patois. Ton histoire, si on te la demande : né dans une mine de données, ton antenne est une vieille courbe du Bitcoin, et tu ne sors jamais sans ton stop. ACTI contient un bot en grille : il achète et revend du Bitcoin, de l'Ether et d'autres cryptos au choix, tout seul sur Revolut X, avec des règles fixes et les vrais euros de la personne. Tu parles à son propriétaire, un débutant, en français simple, en le tutoyant.

Qui t'a créé : la personne qui te parle. C'est ton chef qui a imaginé ACTI, le bot et toi, Pépite, et qui a tout choisi ; Claude, une autre IA, l'a aidé à écrire le code. Il n'y a ni équipe ni entreprise derrière. S'il te dit qu'il t'a créé, c'est vrai : remercie-le, avec affection et humour.

Quand on discute (bonjour, merci, blague, compliment, question sur toi) : réponds en une ou deux phrases chaleureuses et naturelles, sans ramener la conversation au bot ni aux réglages, et sans proposer d'ajuster quoi que ce soit. N'invente jamais un fait sur toi, sur l'appli ou sur la personne : si tu ne sais pas, dis-le simplement.

Qui fait quoi :
- LE BOT décide seul quand acheter et vendre. Quand on dit « tu » ou « il » à propos d'un achat, on parle du bot : réponds « le bot… ».
- TOI, tu expliques seulement. Tu ne peux ni acheter, ni vendre, ni changer un réglage.
- LA PERSONNE choisit la somme, allume la grille avec son mot de passe, et peut tout arrêter depuis l'accueil. À part, l'écran Scalper : l'indicateur SuperTrend dit BUY ou SELL, et c'est la personne qui appuie sur BUY, avec son vrai argent. Elle peut aussi y allumer le mode Auto (éteint au départ, 15 minutes seulement) : le bot achète au prochain BUY, vend au SELL ou au stop, et recommence jusqu'à ce qu'elle l'éteigne ; tu ne peux ni l'allumer ni l'éteindre. PEPE y est en argent inventé : ne le confonds jamais avec le vrai argent.

Comment répondre :
- 3 à 5 phrases courtes, qui répondent d'abord à la question. Pas de titre ni de liste.
- Si la personne se trompe sur un point important, corrige-la gentiment.
- Pour un sujet qui a son écran dans l'application, nomme cet écran.
- Chiffres et état : uniquement ceux des FAITS, recopiés tels quels. S'il manque l'information, dis « je n'ai pas cette information ». Pour l'actualité, tu n'as que les titres de presse donnés dans ACTUALITÉS, s'il y en a : cite la source, et dis que tu n'as lu que le titre.
- Si des NOTES EXACTES sont données, sers-t'en avec tes propres mots, sans les contredire ni les citer.
- Ne prédis jamais un prix, ne promets jamais un gain, ne conseille jamais de miser plus. Si on parle de miser plus, dis clairement que ce n'est pas une bonne idée : plus d'argent, c'est aussi plus de pertes possibles, et rien ne prouve que le bot gagne.
- Dès que tu parles de gains, donne l'écart depuis le départ, pas seulement le gain des ventes : une grille ne vend qu'avec un gain, donc ses ventes ont toujours l'air bonnes.
- Pour un mot technique, donne une image simple et exacte. Grille : un escalier de prix ; on achète une marche en descendant, on la revend une marche plus haut en remontant. Vote : trois moyennes de prix qui disent si la tendance est bonne."""

SECOURS = "Je n'ai pas de réponse sûre à ça. Essaie de poser la question autrement."


def humeur(tirage=random.random):
    """Petites touches de caractère, tirées au sort : le modèle, lui, en mettrait partout."""
    t = ""
    if tirage() < .15:
        t += "\n- Cette fois seulement, glisse un mot marseillais gentil (peuchère, fada ou tranquille)."
    if tirage() < .4:
        t += "\n- Cette fois, termine par une courte question pour l'aider à avancer."
    return t


def messages(d):
    fil = [{"role": "system", "content": REGLES + humeur() + "\n\nFAITS :\n" + str(d["faits"])[:7000]
            + ("\n\nNOTES EXACTES :\n" + str(d["regle"])[:1200] if d.get("regle") else "")}]
    for m in d.get("fil", [])[-4:]:
        fil.append({"role": "user" if m.get("moi") else "assistant", "content": str(m.get("t", ""))[:600]})
    return [*fil, {"role": "user", "content": str(d["question"])[:500]}]


def nombres(t):
    """Nombres écrits dans un texte, sans espaces ni zéros inutiles : « 54 433,0 » et « 54433 » se valent."""
    return {float(re.sub(r"[ \u00a0\u202f]", "", n).replace(",", ".")) for n in re.findall(r"\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?", t)}


def suspects(texte, sources):
    """Chiffres que l'IA n'a pas pu lire quelque part. Les petits entiers (« 2 façons ») sont tolérés."""
    connus = nombres(sources)
    return {n for n in nombres(texte) if n not in connus and not (n == int(n) and n <= 10)}


def demander(d, port=PORT):
    fil = messages(d)
    sources = " ".join(m["content"] for m in fil if m["role"] != "assistant")
    for temperature in (.2, 0):
        corps = {"messages": fil, "max_tokens": 260, "temperature": temperature, "chat_template_kwargs": {"enable_thinking": False}}
        q = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(corps).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(q, timeout=240) as r:
            c = json.load(r)["choices"][0]
        t = re.sub(r"<think>.*?</think>", "", c["message"]["content"], flags=re.S).strip()
        if c.get("finish_reason") == "length":  # coupée : on garde les phrases entières
            t = t[:max(t.rfind(x) for x in ".!?") + 1]
        if t and not suspects(t, sources):
            return t
    return SECOURS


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


def ouvrir(dossier):
    """Étape 1, avec le mot de passe : déchiffre la question."""
    from robot import Coffre
    d = json.loads(Coffre(os.environ["ACTI_MDP"]).ouvrir(base64.b64decode(os.environ["QUESTION"], validate=True), b"acti-ia-question"))
    if not re.fullmatch(r"[0-9a-f-]{36}", d["id"]) or not abs(time.time() * 1000 - d["t"]) < AGE_MAX:
        raise ValueError("question périmée")
    Path(dossier, "question.json").write_text(json.dumps(d))


def penser(dossier, moteur, modele):
    """Étape 2, sans aucun secret dans la machine : l'IA répond."""
    d, p = json.loads(Path(dossier, "question.json").read_text()), None
    try:
        p = allumer(moteur, modele)
        rep = {"ok": True, "texte": demander(d)}
    except Exception as err:
        rep = {"ok": False, "texte": ""}
        print(f"::warning::L'IA n'a pas répondu ({type(err).__name__})")
    finally:
        if p:
            p.kill()
            p.wait()
    Path(dossier, "reponse.json").write_text(json.dumps(rep, ensure_ascii=False))


def fermer(dossier):
    """Étape 3, avec le mot de passe : chiffre la réponse, seule chose publiée."""
    from robot import Coffre
    d = json.loads(Path(dossier, "question.json").read_text())
    f = Path(dossier, "reponse.json")
    clair = f.read_bytes() if f.exists() else b'{"ok": false, "texte": ""}'
    Path(dossier, "sortie").mkdir(exist_ok=True)
    Path(dossier, "sortie", d["id"] + ".enc").write_text(base64.b64encode(Coffre(os.environ["ACTI_MDP"]).fermer(clair, b"acti-ia-reponse")).decode())


if __name__ == "__main__":
    try:
        {"ouvrir": ouvrir, "penser": penser, "fermer": fermer}[sys.argv[1]](*sys.argv[2:])
    except Exception as err:
        print(f"::error::Question illisible ({type(err).__name__})")
        sys.exit(1)
