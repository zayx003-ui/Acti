"""Apprendre des pertes : on rejoue les règles rapides sur cinq ans, et on cherche ce que les trades perdants ont en commun.

python labo_pertes.py RESULTATS.json   (ajoute la partie « pertes » au fichier du Labo)
Méthode, écrite le 27/12/2026 AVANT le premier résultat :
1. Les leçons sont apprises sur les 60 premiers pour cent de la période, avec des cases fixées d'avance.
2. Une leçon = une case qui perd plus que le reste, presque sûrement (99,5 %, par semaines entières). Trois au plus.
   Avec une quarantaine de cases, une fausse leçon reste possible : c'est l'étape 3 qui tranche.
3. On les applique ensuite à la fin de la période, jamais regardée avant. C'est ce résultat-là qui compte.
4. Même chose pour les sorties (stop, objectif, durée) : choisies sur le début, jugées sur la fin.
Historique Binance, pour les tests seulement. Vingt grandes cryptos de début 2022, y compris MATIC, retirée depuis.
LUNA, qui s'est effondrée en mai 2022, manque : Binance a réutilisé son nom. Le passé est donc un peu embelli.
"""
import json
import random
import statistics as st
import sys
import time
import urllib.request
from datetime import datetime, timezone

import backtest as B
import strategie as S
from labo import config, intervalle

HEURE, JOUR = S.HEURE, S.JOUR
SOURCE = "https://data-api.binance.vision/api/v3/klines"
CRYPTOS = ("BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "AVAX", "DOT", "DOGE", "LTC", "LINK", "ATOM", "UNI", "ALGO", "TRX", "BCH", "XLM", "NEAR", "ICP", "MATIC")
DEBUT = int(datetime(2021, 11, 1, tzinfo=timezone.utc).timestamp() * 1000)
ECARTS = {"BTC": 0.09, "ETH": 0.09, "XRP": 0.05, "SOL": 0.10}  # % mesurés sur Revolut X ; 0,15 pour les autres
PART_REGLAGE, GRAINE, MINI = 0.6, 20261227, 80
# nom lisible, bornes des cases, textes des cases
CASES = {
    "note": ("Note du bot", (70, 80), ("moins de 70", "de 70 à 80", "80 et plus")),
    "heure": ("Heure de l'achat (UTC)", (6, 12, 18), ("la nuit, 0 h à 6 h", "le matin, 6 h à 12 h", "l'après-midi, 12 h à 18 h", "le soir, 18 h à minuit")),
    "weekend": ("Moment de la semaine", (0.5,), ("en semaine", "le week-end")),
    "rsi": ("Élan (RSI)", (50, 60, 70), ("sous 50", "de 50 à 60", "de 60 à 70", "au-dessus de 70")),
    "adx": ("Force du mouvement (ADX)", (20, 30, 40), ("sous 20", "de 20 à 30", "de 30 à 40", "au-dessus de 40")),
    "rvol": ("Échanges par rapport à la normale", (0.7, 1.5, 3), ("très peu", "normaux", "1,5 à 3 fois plus", "plus de 3 fois plus")),
    "agite": ("Agitation par rapport à la normale", (0.8, 1.2, 1.7), ("très calme", "normale", "agité", "très agité")),
    "loin": ("Distance à la moyenne longue", (0, 5, 10), ("prix en dessous", "juste au-dessus", "loin au-dessus", "très loin au-dessus")),
    "btc7": ("Bitcoin sur 7 jours", (-5, 0, 5), ("chute de plus de 5 %", "petite baisse", "petite hausse", "hausse de plus de 5 %")),
    "btcj": ("Tendance du Bitcoin sur plusieurs jours", (0.5,), ("incertaine", "en hausse")),
    "foule": ("Signaux sur les autres cryptos en 24 h", (3, 8), ("moins de 3", "de 3 à 7", "8 ou plus")),
    "avant": ("Dernier signal sur la même crypto, 3 jours avant au plus", (0.5, 1.5), ("aucun", "gagnant", "perdant")),
}
STOPS, RATIOS, DUREES, SUIVEURS = (1, 1.5, 2, 3, 5), (1, 2, 3, 5), (24, 96, 240), (3, 5, 8)


def telecharger(c, attendre=time.sleep):
    b, debut = {}, DEBUT
    while True:
        with urllib.request.urlopen(f"{SOURCE}?symbol={c}USDT&interval=1h&limit=1000&startTime={debut}", timeout=30) as r:
            l = json.load(r)
        for x in l:
            b[int(x[0])] = [int(x[0]), *map(float, x[1:6])]
        if len(l) < 1000:
            break
        debut = int(l[-1][0]) + HEURE
        attendre(.12)
    fin = int(time.time() * 1000)
    return [b[t] for t in sorted(b) if t + HEURE <= fin]


def case(nom, v):
    return sum(v >= x for x in CASES[nom][1])


def suiveur(f, i, k, cfg, ecart, duree=720):
    """Laisser courir : pas d'objectif, le stop monte avec le prix, à k fois l'agitation du moment de l'achat."""
    if i + 1 >= len(f["t"]):
        return None
    g, frais = (ecart / 2 + cfg["slippage"]) / 100, cfg["frais"] / 100
    e, a = f["o"][i + 1] * (1 + g), f["atr"][i]
    stop = e - k * a
    for j in range(i + 1, len(f["t"])):
        if f["l"][j] <= stop:
            prix = min(f["o"][j], stop)
        elif j - i >= duree:
            prix = f["c"][j]
        else:
            stop = max(stop, f["h"][j] - k * a)  # il ne redescend jamais
            continue
        return 100 * (prix * (1 - g) * (1 - frais) / (e * (1 + frais)) - 1)
    return None


def signaux(series, cfg):
    """Tous les achats que le bot aurait acceptés, avec leur résultat et ce qu'on savait à ce moment-là, rien de plus."""
    btc = series["BTC"]
    jb = {t: i for i, t in enumerate(btc["t"])}
    r = []
    for c, f in series.items():
        ec = ECARTS.get(c, 0.15)
        for i in range(1250, len(f["t"]) - 1):
            k = jb.get(f["t"][i])
            if k is None or k < 1250:
                continue
            d = S.decider(f, i, cfg, ec, btc["t1j"][k])
            if d["decision"] != "BUY":
                continue
            x = B.suite(f, i, d["stop_rel"], d["objectif_rel"], cfg, ec)
            if not x:
                continue
            t, n = f["t"][i] + HEURE, d["indicateurs"]
            r.append({"t": t, "c": c, "i": i, "r": x[0], "fin": t + x[2] * HEURE, "stop": d["stop_rel"], "v": {
                "note": d["score"], "heure": t // HEURE % 24, "weekend": (t // JOUR + 3) % 7 >= 5, "rsi": n["rsi"], "adx": n["adx"], "rvol": n["rvol"] or 0, "agite": n["agite"] or 1,
                "loin": (f["c"][i] - f["ema200"][i]) / f["atr"][i], "btc7": 100 * (btc["c"][k] / btc["c"][k - 168] - 1), "btcj": btc["t1j"][k] or 0}})
    r.sort(key=lambda s: (s["t"], s["c"]))
    for n, s in enumerate(r):
        s["v"]["foule"] = sum(1 for z in r[max(0, n - 60):n] if s["t"] - z["t"] <= JOUR and z["c"] != s["c"])
        p = next((z for z in reversed(r[:n]) if z["c"] == s["c"] and z["fin"] <= s["t"]), None)
        s["v"]["avant"] = 0 if not p or s["t"] - p["t"] > 3 * JOUR else 1 if p["r"] > 0 else 2
    return r


def par_semaine(l, cle="r"):
    g = {}
    for s in l:
        g.setdefault(s["t"] // (7 * JOUR), []).append(s[cle])
    return g


def difference(dedans, dehors, tirage, n=1000):
    """Moyenne(case) - moyenne(reste), avec estimation à 95 % en tirant des semaines entières."""
    a, b = par_semaine(dedans), par_semaine(dehors)
    sem = sorted(set(a) | set(b))
    sa, sb = {k: (sum(v), len(v)) for k, v in a.items()}, {k: (sum(v), len(v)) for k, v in b.items()}
    r = []
    for _ in range(n):
        x = y = nx = ny = 0
        for k in tirage.choices(sem, k=len(sem)):
            u, v = sa.get(k, (0, 0)), sb.get(k, (0, 0))
            x, nx, y, ny = x + u[0], nx + u[1], y + v[0], ny + v[1]
        if nx and ny:
            r.append(x / nx - y / ny)
    r.sort()
    m = lambda l: st.fmean(s["r"] for s in l)
    return m(dedans) - m(dehors), r[int(len(r) * .025)], r[int(len(r) * .975)], r[int(len(r) * .995)]


def apprendre(debut, fin, tirage):
    """Les cases qui perdent le plus au début, et ce qu'elles donnent à la fin."""
    r = []
    for nom, (titre, _, textes) in CASES.items():
        for k, texte in enumerate(textes):
            a, reste = [s for s in debut if case(nom, s["v"][nom]) == k], [s for s in debut if case(nom, s["v"][nom]) != k]
            if len(a) < MINI or len(reste) < MINI:
                continue
            d, bas, haut, sur = difference(a, reste, tirage)
            z, zr = [s for s in fin if case(nom, s["v"][nom]) == k], [s for s in fin if case(nom, s["v"][nom]) != k]
            v = difference(z, zr, tirage) if len(z) >= 20 and len(zr) >= 20 else (None, None, None, None)
            r.append({"cle": nom, "case": k, "nom": titre, "cas": texte, "n": len(a), "ecart": d, "bas": bas, "haut": haut, "sur": sur, "moyenne": st.fmean(s["r"] for s in a),
                      "n2": len(z), "ecart2": v[0], "bas2": v[1], "haut2": v[2], "moyenne2": st.fmean(s["r"] for s in z) if z else None})
    r.sort(key=lambda x: x["ecart"])
    lecons, vues = [], set()
    for x in r:
        if x["sur"] < 0 and x["cle"] not in vues and len(lecons) < 3:
            lecons.append(x)
            vues.add(x["cle"])
    return r, lecons


def bilan(l, tirage):
    m, bas, haut = intervalle(par_semaine(l), tirage) if l else (None, None, None)
    return {"n": len(l), "moyenne": m, "bas": bas, "haut": haut, "gagnants": 100 * sum(s["r"] > 0 for s in l) / len(l) if l else None}


def sorties(series, l, cfg, seule=None):
    """Chaque façon de sortir, sur tous les signaux. -> {nom: [résultats alignés sur l]}"""
    r = {}
    for s in STOPS:
        for q in RATIOS:
            for d in DUREES:
                x, nom = {**cfg, "duree_max": d}, f"stop × {s:g}, objectif {q:g} fois la perte, {d // 24} jour{'s' if d > 24 else ''} au plus"
                if seule and nom.replace(".", ",") != seule:
                    continue
                v = []
                for z in l:
                    ec = ECARTS.get(z["c"], 0.15)
                    stop, cout = z["stop"] * s / 2, S.cout_aller_retour(cfg, ec)  # z["stop"] vaut 2 fois l'ATR
                    y = B.suite(series[z["c"]], z["i"], stop, q * (stop + cout) + cout, x, ec)
                    v.append(y and y[0])
                r[nom.replace(".", ",")] = v
    for k in SUIVEURS:
        if seule and seule != f"laisser courir, stop qui monte à {k} fois l'agitation":
            continue
        r[f"laisser courir, stop qui monte à {k} fois l'agitation"] = [suiveur(series[z["c"]], z["i"], k, cfg, ECARTS.get(z["c"], 0.15)) for z in l]
    return r


def etudier(prix, tirages=300):
    tirage, cfg = random.Random(GRAINE), config("equilibre", {})
    series = {c: S.analyser(b) for c, b in prix.items() if len(b) > 1600}
    l = signaux(series, cfg)
    a, z = l[0]["t"], l[-1]["t"]
    coupe = a + int((z - a) * PART_REGLAGE)
    debut, fin = [s for s in l if s["fin"] <= coupe], [s for s in l if s["t"] > coupe]  # un trade à cheval ne compte nulle part
    print(f"::notice::{len(l)} achats rejoués sur {len(series)} cryptos, {len(debut)} pour apprendre et {len(fin)} pour vérifier")
    # au hasard : mêmes cryptos, mêmes années, seulement quand le bot a le droit d'acheter
    btc = dict(zip(series["BTC"]["t"], series["BTC"]["t1j"]))
    an = lambda t: datetime.fromtimestamp(t / 1000, timezone.utc).year
    libres = {}
    for c, f in series.items():
        for i in range(1250, len(f["t"]) - 1):
            if f["t1j"][i] != -1 and btc.get(f["t"][i]) not in (-1, None) and f["atr"][i]:
                libres.setdefault((c, an(f["t"][i])), []).append(i)
    annees = []
    for y in sorted({an(s["t"]) for s in l}):
        x, h = [s for s in l if an(s["t"]) == y], []
        for s in x:
            for i in tirage.choices(libres.get((s["c"], y), [s["i"]]), k=3):
                f, ec = series[s["c"]], ECARTS.get(s["c"], 0.15)
                stop, cout = cfg["stop_atr"] * f["atr"][i] / f["c"][i], S.cout_aller_retour(cfg, ec)
                q = B.suite(f, i, stop, cfg["ratio_net"] * (stop + cout) + cout, cfg, ec)
                if q:
                    h.append(q[0])
        annees.append({"an": y, **bilan(x, tirage), "hasard": st.fmean(h) if h else None})
        print(f"::notice::{y} : {len(x)} achats, {annees[-1]['moyenne']:+.2f} % en moyenne, {annees[-1]['gagnants']:.0f} % gagnants, au hasard {annees[-1]['hasard'] or 0:+.2f} %")
    cases, lecons = apprendre(debut, fin, tirage)
    for x in cases[:6] + cases[-4:]:
        print(f"::notice::{x['nom']}, {x['cas']} : {x['ecart']:+.2f} point par rapport au reste au début [{x['bas']:+.2f} ; {x['haut']:+.2f}], {x['ecart2'] if x['ecart2'] is not None else 0:+.2f} à la fin ({x['n']} puis {x['n2']} cas)")
    evite = lambda s: any(case(x["cle"], s["v"][x["cle"]]) == x["case"] for x in lecons)
    reste = [s for s in fin if not evite(s)]
    mieux = 0  # enlever autant d'achats au hasard aurait-il fait aussi bien ?
    if reste and len(reste) < len(fin):
        m = st.fmean(s["r"] for s in reste)
        mieux = 100 * sum(m > st.fmean(s["r"] for s in tirage.sample(fin, len(reste))) for _ in range(tirages * 5)) / (tirages * 5)
    filtre = {"debut": bilan(debut, tirage), "debut_apres": bilan([s for s in debut if not evite(s)], tirage), "avant": bilan(fin, tirage), "apres": bilan(reste, tirage), "hasard": mieux}
    filtre["tient"] = bool(lecons) and (filtre["apres"]["bas"] or -1) > 0 and mieux >= 95
    print(f"::notice::{len(lecons)} leçon(s). À la fin de la période : {filtre['avant']['moyenne']:+.2f} % par trade avant, {filtre['apres']['moyenne'] or 0:+.2f} % après [{filtre['apres']['bas'] or 0:+.2f} ; {filtre['apres']['haut'] or 0:+.2f}], "
          f"{len(reste)} achats gardés sur {len(fin)}, mieux que {mieux:.0f} % des tris au hasard")
    # les sorties, sur les signaux gardés ou non : on choisit sur le début, on juge sur la fin
    res, nd = sorties(series, debut + fin, cfg), len(debut)
    moy = lambda v: st.fmean(x for x in v if x is not None) if any(x is not None for x in v) else -9
    notes = sorted(((moy(v[:nd]), n) for n, v in res.items()), reverse=True)
    choisie = notes[0][1]
    v = [{"t": s["t"], "r": x} for s, x in zip(fin, res[choisie][nd:]) if x is not None]
    h = []  # la même sortie, sur des achats au hasard de la même période : est-ce le signal qui aide, ou seulement la hausse du marché ?
    for s in fin:
        if (s["c"], "fin") not in libres:
            libres[s["c"], "fin"] = [i for k, v in list(libres.items()) if k[0] == s["c"] for i in v if series[s["c"]]["t"][i] > coupe]
        possibles = libres[s["c"], "fin"]
        h += [{**s, "i": i, "stop": cfg["stop_atr"] * series[s["c"]]["atr"][i] / series[s["c"]]["c"][i]} for i in tirage.choices(possibles, k=2)] if possibles else []
    h = [x for x in sorties(series, h, cfg, choisie)[choisie] if x is not None]
    v2 = [{"t": s["t"], "r": x} for s, x in zip(fin, res[choisie][nd:]) if x is not None and not evite(s)]
    sortie = {"nom": choisie, "essais": len(res), "debut": notes[0][0], "fin": bilan(v, tirage), "avec_lecons": bilan(v2, tirage), "actuelle": filtre["avant"]["moyenne"], "hasard": st.fmean(h) if h else None,
              "positives": sum(moy(x[nd:]) > 0 for x in res.values())}
    print(f"::notice::Meilleure sortie au début, sur {len(res)} : {choisie}, {notes[0][0]:+.2f} % par trade ; à la fin {sortie['fin']['moyenne']:+.2f} % [{sortie['fin']['bas'] or 0:+.2f} ; {sortie['fin']['haut'] or 0:+.2f}] "
          f"(actuelle {sortie['actuelle']:+.2f} %, au hasard {sortie['hasard'] or 0:+.2f} %), avec les leçons {sortie['avec_lecons']['moyenne'] or 0:+.2f} % [{sortie['avec_lecons']['bas'] or 0:+.2f} ; {sortie['avec_lecons']['haut'] or 0:+.2f}]. {sortie['positives']} sorties positives à la fin")
    # que faisaient les perdants avant de perdre ?
    perdants, pres = [s for s in l if s["r"] <= 0], 0
    for s in perdants:
        f, k = series[s["c"]], s["i"] + 1
        e, n = f["o"][k], round((s["fin"] - s["t"]) / HEURE)
        pres += max(f["h"][k:k + n + 1]) >= e * (1 + s["stop"])
    print(f"::notice::{100 * pres / max(1, len(perdants)):.0f} % des perdants avaient d'abord gagné au moins autant que leur risque")
    return {"debut": a, "coupe": coupe, "fin": z, "cryptos": len(series), "n": len(l), "annees": annees, "lecons": lecons, "cases": cases, "filtre": filtre, "sortie": sortie,
            "perdants_verts": 100 * pres / max(1, len(perdants))}


def main(fichier, prix=None, tirages=300):
    t0 = time.time()
    prix = prix or {c: telecharger(c) for c in CRYPTOS}
    print({c: len(b) for c, b in prix.items()}, f"{time.time() - t0:.0f} s")
    try:
        with open(fichier) as f:
            tout = json.load(f)
    except (OSError, ValueError):
        tout = {}
    tout["pertes"] = {"t": int(time.time() * 1000), **etudier(prix, tirages)}
    with open(fichier, "w") as f:
        json.dump(tout, f, ensure_ascii=False)
    print(f"Terminé en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1])
