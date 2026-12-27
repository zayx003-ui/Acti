"""Règles lentes : quelques achats par an, testées sur plusieurs années de prix quotidiens.

python labo_lent.py RESULTATS.json   (ajoute la partie « lentes » au fichier du Labo)
Historique public de Binance, pour les tests SEULEMENT : le bot n'achète et ne lit ses prix que sur Revolut X.
Bitcoin et Ether uniquement : choisir aujourd'hui les cryptos qui ont survécu embellirait le passé.
Règles et contrôles écrits AVANT le test.
"""
import json
import math
import random
import statistics as st
import sys
import time
import urllib.request

JOUR = 86_400_000
SOURCE = "https://data-api.binance.vision/api/v3/klines"
COUT = 0.0020  # par ordre : frais 0,09 % + moitié de l'écart achat-vente mesuré + glissement
PART_REGLAGE = 0.6
CHAUFFE = 220  # jours nécessaires aux moyennes longues
GRAINE = 20261227
REGLES = [
    ("btc200", "Bitcoin seul, au-dessus de sa moyenne de 200 jours", ("BTC",), "moyenne", 200, False),
    ("duo200", "Bitcoin et Ether, moyenne de 200 jours", ("BTC", "ETH"), "moyenne", 200, False),
    ("duo100", "Bitcoin et Ether, moyenne de 100 jours", ("BTC", "ETH"), "moyenne", 100, False),
    ("record", "Bitcoin et Ether, record sur 55 jours", ("BTC", "ETH"), "record", 55, False),
    ("calme", "Moyenne de 200 jours, moins d'argent quand ça s'agite", ("BTC", "ETH"), "moyenne", 200, True),
]
REGLES.append(("secours", "Moyenne de 100 jours, avec stop de secours à 20 %", ("BTC", "ETH"), "moyenne", 100, False))
STOPS = {"secours": 0.20}  # la version du Mode lent réel
CRITERES = [("gain", "Gagne sur les deux périodes, frais compris"), ("baisse", "Pire baisse au moins deux fois plus petite qu'en gardant"),
            ("regulier", "Meilleur gain pour le risque pris qu'en gardant"), ("hasard", "Mieux que 95 % des mêmes achats décalés au hasard")]


def telecharger(c, attendre=time.sleep):
    b, debut = {}, 0
    while True:
        with urllib.request.urlopen(f"{SOURCE}?symbol={c}USDT&interval=1d&limit=1000&startTime={debut}", timeout=30) as r:
            l = json.load(r)
        for x in l:
            b[int(x[0])] = [int(x[0]), *map(float, x[1:5])]
        if len(l) < 1000:
            break
        debut = int(l[-1][0]) + JOUR
        attendre(.3)
    return [b[t] for t in sorted(b)]


def positions(b, genre, n, calme, stop=None):
    """Part investie voulue à la clôture de chaque jour (0 à 1). La valeur i n'utilise que les jours 0..i."""
    c, s, dedans, entree, bloque = [x[4] for x in b], [], False, None, False
    for i in range(len(b)):
        if i < n:
            s.append(0.0)
            continue
        if genre == "moyenne":
            m = sum(c[i - n + 1:i + 1]) / n
            dedans = c[i] > m * (0.98 if dedans else 1.02)  # marge de 2 % : évite d'entrer et sortir sans cesse
        else:
            haut, bas = max(x[2] for x in b[i - n:i]), min(x[3] for x in b[i - 20:i])
            dedans = c[i] > haut or dedans and c[i] >= bas
        if stop:  # après un stop, on attend que la règle sorte puis revienne
            if not dedans:
                entree, bloque = None, False
            elif entree is None and not bloque:
                entree = c[i]
            elif entree and b[i][3] <= entree * (1 - stop):
                entree, bloque = None, True
        part = 1.0 if dedans and not bloque else 0.0
        if part and calme:
            v = st.pstdev(math.log(c[k] / c[k - 1]) for k in range(i - 29, i + 1)) * math.sqrt(365)
            part = min(1.0, 0.4 / v) if v else 1.0
            if s[-1] and abs(part - s[-1]) < 0.2:
                part = s[-1]
        s.append(part)
    return s


def jouer(donnees, pos, a, z, cout=COUT):
    """Décision à la clôture, ordre à l'ouverture du lendemain. Rend les rendements quotidiens et le nombre d'ordres."""
    r, ordres, n = [], 0, len(donnees)
    avant = [0.0] * n
    for i in range(a, z):
        g = 0.0
        for k, b in enumerate(donnees):
            w = pos[k][i - 1]
            nuit, jour = b[i][1] / b[i - 1][4] - 1, b[i][4] / b[i][1] - 1
            g += (avant[k] * nuit + w * jour - abs(w - avant[k]) * cout) / n
            ordres += abs(w - avant[k]) > 1e-9
            avant[k] = w
        r.append(g)
    return r, ordres


def mesures(r):
    v = haut = 1.0
    pire = 0.0
    for x in r:
        v *= 1 + x
        haut = max(haut, v)
        pire = max(pire, 1 - v / haut)
    sd = st.pstdev(r) if len(r) > 1 else 0
    return {"rendement": 100 * (v - 1), "par_an": 100 * (v ** (365 / max(1, len(r))) - 1), "baisse": 100 * pire, "ratio": st.mean(r) / sd * math.sqrt(365) if sd else 0.0}


def etudier(prix, tirages=1000):
    """prix = {"BTC": bougies quotidiennes, "ETH": ...}"""
    communs = sorted(set.intersection(*({x[0] for x in b} for b in prix.values())))
    d = {c: [x for x in b if x[0] in set(communs)] for c, b in prix.items()}
    n, a = len(communs), CHAUFFE
    coupe = a + int((n - a) * PART_REGLAGE)
    lignes = []
    for ident, nom, cryptos, genre, duree, calme in REGLES:
        dd, tirage = [d[c] for c in cryptos], random.Random(GRAINE)
        pos, plein = [positions(b, genre, duree, calme, STOPS.get(ident)) for b in dd], [[1.0] * n for _ in dd]
        ligne = {"id": ident, "nom": nom, "periodes": {}}
        for per, x, z in (("reglage", a, coupe), ("verification", coupe, n), ("tout", a, n)):
            r, ordres = jouer(dd, pos, x, z)
            g = jouer(dd, plein, x, z)[0]
            ligne["periodes"][per] = {**mesures(r), "ordres": ordres, "garder": mesures(g), "investi": 100 * st.mean(sum(p[i] for p in pos) / len(pos) for i in range(x, z))}
        # mêmes durées d'achat, mais décalées dans le temps : le moment choisi compte-t-il vraiment ?
        vrai, mieux, l = ligne["periodes"]["tout"]["ratio"], 0, n - a
        for _ in range(tirages):
            k = tirage.randrange(30, l - 30)
            mieux += vrai > mesures(jouer(dd, [p[:a] + p[a + k:] + p[a:a + k] for p in pos], a, n)[0])["ratio"]
        ligne["hasard"] = 100 * mieux / tirages
        p, v = ligne["periodes"], ligne["periodes"]["verification"]
        ligne["criteres"] = {"gain": p["reglage"]["rendement"] > 0 and v["rendement"] > 0, "baisse": v["baisse"] <= v["garder"]["baisse"] / 2,
                             "regulier": p["reglage"]["ratio"] > p["reglage"]["garder"]["ratio"] and v["ratio"] > v["garder"]["ratio"], "hasard": ligne["hasard"] >= 95}
        ligne["reussi"] = all(ligne["criteres"].values())
        lignes.append(ligne)
        t = p["tout"]
        print(f"::notice::{nom} : {t['rendement']:+.0f} % (garder {t['garder']['rendement']:+.0f} %), baisse {t['baisse']:.0f} % (garder {t['garder']['baisse']:.0f} %) ; vérification {v['rendement']:+.0f} % "
              f"(garder {v['garder']['rendement']:+.0f} %), baisse {v['baisse']:.0f} % (garder {v['garder']['baisse']:.0f} %), {t['ordres']} ordres, mieux que {ligne['hasard']:.0f} % du hasard, contrôles {sum(ligne['criteres'].values())}/4")
    return {"debut": communs[a], "coupe": communs[coupe], "fin": communs[-1], "cout": 100 * COUT, "lignes": lignes, "criteres": CRITERES, "source": "Binance, prix en dollars"}


def main(fichier, prix=None, tirages=1000):
    prix = prix or {c: telecharger(c) for c in ("BTC", "ETH")}
    maintenant = int(time.time() * 1000)
    prix = {c: [x for x in b if x[0] + JOUR <= maintenant] for c, b in prix.items()}  # le jour en cours n'est pas fini
    try:
        with open(fichier) as f:
            tout = json.load(f)
    except (OSError, ValueError):
        tout = {}
    tout["lentes"] = {"t": maintenant, **etudier(prix, tirages)}
    with open(fichier, "w") as f:
        json.dump(tout, f, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
