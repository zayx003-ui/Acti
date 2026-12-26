"""Titres d'actualité crypto en français, avec leur source. Simple lecture : le bot ne s'en sert jamais pour décider."""
import html
import re
import urllib.request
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
