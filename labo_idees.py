"""Nouvelles idées, testées sur plusieurs années de prix publics. Aucun ordre, aucune clé, aucune règle du bot changée.

python labo_idees.py RESULTATS.json   (ajoute la partie « idees » au fichier du Labo)
Historique Binance, pour les tests SEULEMENT. Règles et contrôles écrits le 27/12/2026, AVANT le premier résultat.
Les huit cryptos sont de grandes cryptos du début 2019, y compris EOS qui s'est effondrée depuis : prendre celles
d'aujourd'hui embellirait le passé. Plus on essaie d'idées, plus une peut réussir par chance : le contrôle du
hasard est donc plus sévère que d'habitude (99 % au lieu de 95 %).
"""
import json
import math
import random
import statistics as st
import sys
import time
import urllib.request

HEURE, JOUR = 3_600_000, 86_400_000
SOURCE = "https://data-api.binance.vision/api/v3/klines"
DUO, HUIT = ("BTC", "ETH"), ("BTC", "ETH", "XRP", "EOS", "XLM", "LTC", "TRX", "ADA")
COUTS = {"BTC": 0.0020, "ETH": 0.0020}  # par ordre : frais, moitié de l'écart achat-vente, glissement
COUT_AUTRES = 0.0030
PART_REGLAGE, GRAINE = 0.6, 20261227
# id, nom, cryptos, durée d'une bougie, règle, bougies nécessaires avant de commencer
IDEES = [
    ("vote", "Vote de trois moyennes (50, 100 et 200 jours)", DUO, "1d", "vote", 220),
    ("meilleure", "La plus forte entre Bitcoin et Ether", DUO, "1d", "meilleure", 220),
    ("hebdo", "Moyenne de 100 jours, décision le lundi", DUO, "1d", "hebdo", 220),
    ("huit100", "Moyenne de 100 jours sur 8 cryptos", HUIT, "1d", "moyenne100", 220),
    ("rotation", "Les 2 plus fortes parmi 8, chaque lundi", HUIT, "1d", "rotation", 220),
    ("creux_hausse", "Petit creux dans une longue hausse, 8 cryptos", HUIT, "1d", "creux", 220),
    ("record4h", "Record de 20 jours, bougies de 4 h", DUO, "4h", "record4h", 1320),
    ("tendance4h", "Moyennes de 8 et 33 jours, bougies de 4 h", DUO, "4h", "tendance4h", 1320),
    ("weekend", "Acheter le vendredi, vendre le dimanche", DUO, "1d", "weekend", 220),
]
CRITERES = [("gain", "Gagne sur les deux périodes, frais compris"), ("baisse", "Pire baisse au moins deux fois plus petite qu'en gardant"),
            ("regulier", "Meilleur gain pour le risque pris qu'en gardant"), ("hasard", "Mieux que 99 % des mêmes achats décalés au hasard")]
# grandes cryptos de 2019 et 2020, jamais utilisées pour choisir le vote : la règle marche-t-elle ailleurs ?
AILLEURS = ("XRP", "LTC", "ADA", "TRX", "XLM", "EOS", "BNB", "LINK", "DOGE", "BCH", "NEO", "IOTA", "DASH", "ETC", "ZEC", "ATOM", "VET", "QTUM", "XTZ", "ONT")
DUREES = (50, 75, 100, 125, 150, 175, 200)  # la moyenne de 100 jours est-elle un coup de chance ?


def telecharger(c, pas, attendre=time.sleep):
    b, debut, duree = {}, 0, {"1d": JOUR, "4h": 4 * HEURE}[pas]
    while True:
        with urllib.request.urlopen(f"{SOURCE}?symbol={c}USDT&interval={pas}&limit=1000&startTime={debut}", timeout=30) as r:
            l = json.load(r)
        for x in l:
            b[int(x[0])] = [int(x[0]), *map(float, x[1:5])]
        if len(l) < 1000:
            break
        debut = int(l[-1][0]) + duree
        attendre(.25)
    fin = int(time.time() * 1000)
    return [b[t] for t in sorted(b) if t + duree <= fin]  # la bougie en cours n'est pas finie


def aligner(prix, duree):
    """Même calendrier pour toutes. Crypto pas encore née, trou ou crypto retirée : None."""
    debut, fin = min(b[0][0] for b in prix.values()), max(b[-1][0] for b in prix.values())
    t = list(range(debut, fin + 1, duree))
    return t, {c: [d.get(x) for x in t] for c, d in ((c, {x[0]: x for x in b}) for c, b in prix.items())}


def moyenne(c, n):
    """Moyenne glissante. None tant qu'il manque un prix dans la fenêtre."""
    r, s, bons = [], 0.0, 0
    for i, x in enumerate(c):
        if x is not None:
            s, bons = s + x, bons + 1
        if i >= n and c[i - n] is not None:
            s, bons = s - c[i - n], bons - 1
        r.append(s / n if bons == n else None)
    return r


def au_dessus(c, m):
    """Dedans au-dessus de la moyenne, avec 2 % de marge pour ne pas entrer et sortir sans cesse."""
    r, dedans = [], False
    for x, y in zip(c, m):
        dedans = x is not None and y is not None and x > y * (0.98 if dedans else 1.02)
        r.append(dedans)
    return r


def lundi(t):
    return (t // JOUR + 4) % 7 == 0  # le dimanche soir est fini : c'est la clôture du dimanche qui décide


def poids(regle, t, d):
    """Part de l'argent sur chaque crypto, décidée à la clôture de chaque bougie. La valeur i n'utilise que 0..i."""
    noms, n = list(d), len(t)
    c = {k: [x and x[4] for x in d[k]] for k in noms}
    k1 = 1 / len(noms)
    if regle == "vote":
        v = {k: [au_dessus(c[k], moyenne(c[k], m)) for m in (50, 100, 200)] for k in noms}
        return {k: [k1 * sum(l[i] for l in v[k]) / 3 for i in range(n)] for k in noms}
    if regle.startswith("moyenne"):
        return {k: [k1 * x for x in au_dessus(c[k], moyenne(c[k], int(regle[7:])))] for k in noms}
    if regle == "hebdo":
        r = {}
        for k in noms:
            a, l, w = au_dessus(c[k], moyenne(c[k], 100)), [], 0.0
            for i in range(n):
                if c[k][i] is None:
                    w = 0.0
                elif lundi(t[i]):
                    w = k1 * a[i]
                l.append(w)
            r[k] = l
        return r
    if regle in ("meilleure", "rotation"):
        r, w, garde = {k: [] for k in noms}, dict.fromkeys(noms, 0.0), 1 if regle == "meilleure" else 2
        btc = au_dessus(c["BTC"], moyenne(c["BTC"], 100))
        for i in range(n):
            if lundi(t[i]):
                force = {k: c[k][i] / c[k][i - 90] - 1 for k in noms if i >= 90 and c[k][i] and c[k][i - 90]}
                choix = [k for k in sorted(force, key=force.get, reverse=True)[:garde] if force[k] > 0 and (garde == 1 or btc[i])]
                w = {k: 1 / garde if k in choix else 0.0 for k in noms}
            for k in noms:
                if c[k][i] is None:
                    w[k] = 0.0
                r[k].append(w[k])
        return r
    if regle == "creux":  # longue hausse (moyenne 200 jours), trois jours de baisse ; vendu au-dessus de la moyenne de 5 jours ou après 10 jours
        r = {}
        for k in noms:
            x, m, m5, l, dedans, depuis = c[k], moyenne(c[k], 200), moyenne(c[k], 5), [], False, 0
            for i in range(n):
                if x[i] is None or m[i] is None or i < 3:
                    dedans = False
                elif dedans:
                    dedans = not (x[i] > m5[i] or i - depuis >= 10 or x[i] < m[i])
                elif x[i] > m[i] and x[i] < x[i - 1] < x[i - 2] < x[i - 3]:
                    dedans, depuis = True, i
                l.append(k1 * dedans)
            r[k] = l
        return r
    if regle == "record4h":  # plus haut de 20 jours pour entrer, plus bas de 10 jours pour sortir
        r = {}
        for k in noms:
            b, l, dedans = d[k], [], False
            for i in range(n):
                if i < 120 or b[i] is None or None in b[i - 120:i]:
                    dedans = dedans and b[i] is not None
                else:
                    x = b[i][4]
                    dedans = x >= min(z[3] for z in b[i - 60:i]) if dedans else x > max(z[2] for z in b[i - 120:i])
                l.append(k1 * dedans)
            r[k] = l
        return r
    if regle == "tendance4h":
        r = {}
        for k in noms:
            a, b = moyenne(c[k], 50), moyenne(c[k], 200)
            l, dedans = [], False
            for x, y in zip(a, b):
                dedans = x is not None and y is not None and x > y * (0.995 if dedans else 1.005)
                l.append(k1 * dedans)
            r[k] = l
        return r
    if regle == "weekend":  # jeudi 1er janvier 1970 : vendredi = 1, samedi = 2
        return {k: [k1 * ((x // JOUR) % 7 in (1, 2) and c[k][i] is not None) for i, x in enumerate(t)] for k in noms}
    raise ValueError(regle)


def rendements(d):
    """Variation de la clôture i à la clôture i+1. Crypto absente : 0, on est en euros."""
    return {k: [b[i + 1][4] / b[i][4] - 1 if b[i] and b[i + 1] else 0.0 for i in range(len(b) - 1)] + [0.0] for k, b in d.items()}


def jouer(p, v, a, z, cout=None):
    """Rendement de chaque bougie, coûts compris, et nombre d'ordres. Le marché ne ferme jamais : l'ordre part au prix de clôture."""
    r, ordres = [0.0] * (z - a), 0
    for k in p:
        w, x, avant, prix = p[k], v[k], 0.0, COUTS.get(k, COUT_AUTRES) if cout is None else cout
        for i in range(a, z):
            u = w[i]
            if u or avant:
                e = abs(u - avant)
                if e > 1e-9:
                    ordres += 1
                r[i - a] += u * x[i] - e * prix
                avant = u
    return r, ordres


def mesures(r, par_an):
    v = haut = 1.0
    pire = 0.0
    for x in r:
        v *= 1 + x
        haut = max(haut, v)
        pire = max(pire, 1 - v / haut)
    sd = st.pstdev(r) if len(r) > 1 else 0
    return {"rendement": 100 * (v - 1), "par_an": 100 * (v ** (par_an / max(1, len(r))) - 1), "baisse": 100 * pire, "ratio": st.fmean(r) / sd * math.sqrt(par_an) if sd else 0.0}


def ratio(r):
    sd = st.pstdev(r)
    return st.fmean(r) / sd if sd else 0.0


def garder(d):
    """Même part sur chaque crypto présente."""
    n = len(next(iter(d.values())))
    la = [sum(b[i] is not None for b in d.values()) for i in range(n)]
    return {k: [1 / la[i] if b[i] else 0.0 for i in range(n)] for k, b in d.items()}


def etudier(marches, tirages=400):
    """marches = {(crypto, pas): bougies}"""
    lignes = []
    for ident, nom, cryptos, pas, regle, chauffe in IDEES:
        duree = {"1d": JOUR, "4h": 4 * HEURE}[pas]
        t, d = aligner({c: marches[c, pas] for c in cryptos if marches.get((c, pas))}, duree)
        if len(cryptos) > 2:  # on commence quand au moins six des huit ont assez de passé
            chauffe = max(chauffe, sorted(next(i for i, x in enumerate(b) if x) for b in d.values())[min(5, len(d) - 1)] + chauffe)
        n, par_an = len(t), 365 * JOUR / duree
        coupe = chauffe + int((n - chauffe) * PART_REGLAGE)
        p, v, g, tirage = poids(regle, t, d), rendements(d), garder(d), random.Random(GRAINE)
        ligne = {"id": ident, "nom": nom, "periodes": {}, "cryptos": list(d), "debut": t[chauffe], "coupe": t[coupe], "fin": t[-1]}
        for per, a, z in (("reglage", chauffe, coupe), ("verification", coupe, n - 1), ("tout", chauffe, n - 1)):
            r, ordres = jouer(p, v, a, z)
            ligne["periodes"][per] = {**mesures(r, par_an), "ordres": ordres, "garder": mesures(jouer(g, v, a, z, 0)[0], par_an),
                                      "investi": 100 * st.fmean(sum(p[k][i] for k in p) for i in range(a, z))}
        vrai, mieux, l = ratio(jouer(p, v, chauffe, n - 1)[0]), 0, n - 1 - chauffe
        for _ in range(tirages):  # mêmes durées d'achat, décalées dans le temps
            k = tirage.randrange(l // 40, l - l // 40)
            mieux += vrai > ratio(jouer({c: w[:chauffe] + w[chauffe + k:n - 1] + w[chauffe:chauffe + k] + [0.0] for c, w in p.items()}, v, chauffe, n - 1)[0])
        ligne["hasard"] = 100 * mieux / tirages
        a, z, tout = (ligne["periodes"][x] for x in ("reglage", "verification", "tout"))
        ligne["criteres"] = {"gain": a["rendement"] > 0 and z["rendement"] > 0, "baisse": z["baisse"] <= z["garder"]["baisse"] / 2,
                             "regulier": a["ratio"] > a["garder"]["ratio"] and z["ratio"] > z["garder"]["ratio"], "hasard": ligne["hasard"] >= 99}
        ligne["reussi"], ligne["par_mois"] = all(ligne["criteres"].values()), tout["ordres"] / max(1, l / par_an * 12)
        lignes.append(ligne)
        print(f"::notice::{nom} : {tout['rendement']:+.0f} % (garder {tout['garder']['rendement']:+.0f} %), baisse {tout['baisse']:.0f} % (garder {tout['garder']['baisse']:.0f} %) ; vérification {z['rendement']:+.0f} % "
              f"(garder {z['garder']['rendement']:+.0f} %), baisse {z['baisse']:.0f} % (garder {z['garder']['baisse']:.0f} %), {ligne['par_mois']:.1f} ordres par mois, mieux que {ligne['hasard']:.1f} % du hasard, contrôles {sum(ligne['criteres'].values())}/4")
    t, d = aligner({c: marches[c, "1d"] for c in DUO}, JOUR)
    v, g, solide = rendements(d), mesures(jouer(garder(d), rendements(d), 220, len(t) - 1, 0)[0], 365), []
    for m in DUREES:
        x = mesures(jouer(poids(f"moyenne{m}", t, d), v, 220, len(t) - 1)[0], 365)
        solide.append({"jours": m, "rendement": x["rendement"], "baisse": x["baisse"], "ok": x["rendement"] > 0 and x["ratio"] > g["ratio"] and x["baisse"] < g["baisse"]})
        print(f"::notice::Moyenne de {m} jours : {x['rendement']:+.0f} %, baisse {x['baisse']:.0f} %, {'mieux' if solide[-1]['ok'] else 'pas mieux'} que garder pour le risque pris")
    ailleurs = []
    for c in AILLEURS:
        b = marches.get((c, "1d"))
        if not b or len(b) < 800:
            continue
        t, d = aligner({c: b}, JOUR)
        x, y = (mesures(jouer(p, rendements(d), 220, len(t) - 1, k)[0], 365) for p, k in ((poids("vote", t, d), None), (garder(d), 0)))
        ailleurs.append({"c": c, "rendement": x["rendement"], "baisse": x["baisse"], "garder": y["rendement"], "garder_baisse": y["baisse"], "mieux": x["ratio"] > y["ratio"], "moins": x["baisse"] < y["baisse"]})
    n = len(ailleurs)
    print(f"::notice::Le vote sur {n} cryptos jamais vues : baisse plus petite sur {sum(x['moins'] for x in ailleurs)}, meilleur pour le risque pris sur {sum(x['mieux'] for x in ailleurs)}, gagnant sur {sum(x['rendement'] > 0 for x in ailleurs)} "
          f"(garder : {sum(x['garder'] > 0 for x in ailleurs)}). " + ", ".join(f"{x['c']} {x['rendement']:+.0f} % contre {x['garder']:+.0f} %" for x in ailleurs))
    return {"lignes": lignes, "criteres": CRITERES, "solide": solide, "ailleurs": ailleurs, "source": "Binance, prix en dollars"}


def main(fichier, marches=None, tirages=400):
    if marches is None:
        marches = {}
        for c, pas in sorted({(c, i[3]) for i in IDEES for c in i[2]} | {(c, "1d") for c in AILLEURS}):
            marches[c, pas] = telecharger(c, pas)
            print(c, pas, len(marches[c, pas]), "bougies")
    try:
        with open(fichier) as f:
            tout = json.load(f)
    except (OSError, ValueError):
        tout = {}
    tout["idees"] = {"t": int(time.time() * 1000), **etudier(marches, tirages)}
    with open(fichier, "w") as f:
        json.dump(tout, f, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
