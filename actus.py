"""Titres d'actualité crypto en français, avec leur source. Simple lecture : le bot ne s'en sert jamais pour décider."""
import html
import json
import re
import urllib.request
from datetime import datetime
from email.utils import parsedate_to_datetime

FLUX = "https://cryptoast.fr/feed/"
SOURCE = "Cryptoast"
PUB = {"sponso", "affi", "sponsorisé", "article sponsorisé"}


def lire(brut):
    """RSS -> [{t, titre, lien, resume}]. Lecture par motifs : aucun analyseur XML, donc aucune entité piégée."""
    sortie = []
    for item in re.findall(r"<item>(.*?)</item>", brut, re.S)[:25]:
        champ = lambda n: re.sub(r"^<!\[CDATA\[|\]\]>$", "", (re.search(rf"<{n}>(.*?)</{n}>", item, re.S) or ["", ""])[1].strip())
        propre = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(x)))).strip()
        if PUB & {propre(re.sub(r"^<!\[CDATA\[|\]\]>$", "", c)).lower() for c in re.findall(r"<category>(.*?)</category>", item, re.S)}:
            continue  # publicité
        lien = champ("link")
        if not re.fullmatch(r"https://cryptoast\.fr/[A-Za-z0-9/_.%-]+", lien):
            continue
        try:
            t = int(parsedate_to_datetime(champ("pubDate")).timestamp() * 1000)
        except (TypeError, ValueError):
            continue
        titre = propre(champ("title"))[:180]
        if titre:
            sortie.append({"t": t, "titre": titre, "lien": lien, "source": SOURCE})
    return sortie[:12]


def chercher(url=FLUX):
    q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ACTI/2.0; lecteur RSS personnel)"})
    with urllib.request.urlopen(q, timeout=12) as r:
        return lire(r.read(600_000).decode("utf-8", "replace"))


AGENDA = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
MOTS = (("Core PCE", "Inflation (PCE)"), ("CPI Flash", "Inflation, première estimation"), ("CPI", "Inflation (CPI)"), ("PPI", "Prix à la production"), ("Non-Farm Employment", "Créations d'emplois"),
        ("Unemployment Rate", "Taux de chômage"), ("Unemployment Claims", "Demandes d'allocations chômage"), ("Federal Funds Rate", "Décision de taux de la Fed"),
        ("FOMC Press", "Conférence de presse de la Fed"), ("FOMC Meeting Minutes", "Compte rendu de la Fed"), ("FOMC", "Banque centrale américaine"), ("Fed Chair", "Discours du patron de la Fed"),
        ("Main Refinancing Rate", "Décision de taux de la BCE"), ("ECB Press", "Conférence de presse de la BCE"), ("ECB President", "Discours de la présidence de la BCE"), ("GDP", "Croissance (PIB)"),
        ("Retail Sales", "Ventes au détail"), ("Consumer Confidence", "Confiance des ménages"), ("Consumer Sentiment", "Moral des ménages"), ("ISM Manufacturing PMI", "Activité de l'industrie (ISM)"),
        ("ISM Services PMI", "Activité des services (ISM)"), ("Manufacturing PMI", "Activité de l'industrie"), ("Services PMI", "Activité des services"), ("JOLTS", "Offres d'emploi (JOLTS)"),
        ("ADP", "Emploi privé (ADP)"), ("Average Hourly Earnings", "Salaire horaire moyen"))


def agenda(l):
    """Rendez-vous économiques importants, États-Unis et zone euro."""
    sortie = []
    for e in l if isinstance(l, list) else []:
        if e.get("country") not in ("USD", "EUR") or e.get("impact") not in ("High", "Medium"):
            continue
        try:
            t = int(datetime.fromisoformat(e["date"]).timestamp() * 1000)
        except (KeyError, TypeError, ValueError):
            continue
        titre = re.sub(r"[^\w /().,%-]", "", str(e.get("title", "")))[:80]
        sortie.append({"t": t, "titre": next((f for m, f in MOTS if m in titre), titre), "zone": "États-Unis" if e["country"] == "USD" else "Zone euro",
                       "fort": e["impact"] == "High", "prevu": str(e.get("forecast") or "")[:12], "avant": str(e.get("previous") or "")[:12]})
    return sorted(sortie, key=lambda x: x["t"])[:40]


def chercher_agenda(url=AGENDA):
    q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ACTI/2.0)"})
    with urllib.request.urlopen(q, timeout=12) as r:
        return agenda(json.loads(r.read(400_000)))
