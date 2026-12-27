"""Le Labo : teste les règles sur l'historique réel de Revolut X. Lancé à part, sans aucune clé ni donnée personnelle.

python labo.py SORTIE.json [ANCIEN.json]
Les hypothèses sont écrites ici AVANT le test. Rien de ce qui sort d'ici ne change les règles du bot.
"""
import hashlib
import json
import random
import statistics as st
import sys
import time

import backtest as B
import strategie as S
from robot import CLASSIQUES, UNIVERS

PROFILS = S.PROFILS
HEURE, JOUR = S.HEURE, S.JOUR
JOURS = 1100
GRAINE = 20261227
LOIN = 1.6  # essai « loin » : stop et objectif multipliés par 1,6
PART_REGLAGE = 0.6  # la fin de la période sert seulement à vérifier
# id, nom, style, changements par rapport aux règles actuelles
ESSAIS = [
    ("prudent", "Règles actuelles, Prudent", "prudent", {}),
    ("equilibre", "Règles actuelles, Équilibré", "equilibre", {}),
    ("risque", "Règles actuelles, Risqué", "risque", {}),
    ("note80", "Note minimum 80", "equilibre", {"score_min": 80}),
    ("sans_rebond", "Sans le signal rebond", "equilibre", {"sans": ("rebond",)}),
    ("attente", "Achat par ordre d'attente", "equilibre", {"attente": True}),
    ("ensemble", "Les trois ensemble", "equilibre", {"score_min": 80, "sans": ("rebond",), "attente": True}),
    # ajoutées le 27/12/2026, avant de voir leur résultat : viser plus loin pour que les frais pèsent moins, et éviter les gros écarts
    ("loin", "Stop et objectif plus loin, 10 jours au plus", "equilibre", {"loin": True, "stop_atr": LOIN * PROFILS["equilibre"]["stop_atr"], "duree_max": 240}),
    ("petit_ecart", "Seulement les cryptos à petit écart", "equilibre", {"ecart_max": 0.15}),
]
CRITERES = [("trades", "Au moins 300 signaux sur la partie de vérification"), ("gain", "Gain moyen positif, même en estimation basse"),
            ("hasard", "Meilleure que 95 % des achats au hasard"), ("baisse", "Pire baisse sous 20 %")]


def config(style, plus):
    p = PROFILS[style]
    return {**S.DEFAUT, "stop_atr": p["stop_atr"], "score_min": p["score_min"], "part": p["part"], "trades_jour": p["trades_jour"],
            "drawdown_max": p["perte_totale"], "ratio_net": 2.0, "suiveur": False, "duree_max": 96, "perte_jour": 100, "perte_semaine": 100, **plus}


def qualite(b):
    """Heures manquantes et heures sans échange. Rien n'est réparé en silence."""
    n = (b[-1][0] - b[0][0]) // HEURE + 1
    t = {x[0] for x in b}
    fin = b[-1][0]
    r = lambda h: sum(fin - k * HEURE not in t for k in range(min(h, n)))
    suite = pire = 0
    for k in range(n):
        suite = 0 if b[0][0] + k * HEURE in t else suite + 1
        pire = max(pire, suite)
    return {"debut": b[0][0], "fin": fin, "bougies": len(b), "manque": n - len(b), "manque_30j": r(720), "manque_48h": r(48),
            "plus_long": pire, "sans_echange": sum(not x[5] for x in b)}


def intervalle(groupes, tirage, n=2000):
    """Moyenne et estimation à 95 %. On tire des semaines entières : des trades de la même semaine se ressemblent."""
    l = list(groupes.values())
    tout = [x for g in l for x in g]
    if len(l) < 8:
        return (st.mean(tout) if tout else None), None, None
    m = sorted(sum(map(sum, c)) / max(1, sum(map(len, c))) for c in (tirage.choices(l, k=len(l)) for _ in range(n)))
    return st.mean(tout), m[int(n * .025)], m[int(n * .975)]


def etudier(series, ecarts, debut, coupe, fin):
    """Chaque signal jugé seul, sur toutes les cryptos, puis comparé à des achats au hasard aux mêmes conditions."""
    btc = series.get("BTC-EUR")
    tb = dict(zip(btc["t"], btc["t1j"])) if btc else {}
    large = {k: config(k, {"score_min": -99}) for k in PROFILS}
    signaux, hasard = {k: [] for k in PROFILS}, {k: {} for k in PROFILS}
    for p, f in series.items():
        ec = ecarts.get(p, B.SPREAD)
        for style, cfg in large.items():
            permis = []
            for i in range(1250, len(f["t"]) - 1):
                t = f["t"][i]
                if not debut <= t < fin:
                    continue
                d = S.decider(f, i, cfg, ec, tb.get(t))
                if f["t1j"][i] != -1 and tb.get(t) != -1 and f["atr"][i]:
                    permis.append(i)
                if d["decision"] == "BUY":
                    s = {"t": t, "p": p, "note": d["score"], "strat": d["strategie"]}
                    for nom, att in (("r", False), ("ra", True)):
                        x = B.suite(f, i, d["stop_rel"], d["objectif_rel"], cfg, ec, att)
                        s[nom] = x and x[0]
                    if style == "equilibre":
                        stop, c = LOIN * d["stop_rel"], S.cout_aller_retour(cfg, ec)
                        x = B.suite(f, i, stop, cfg["ratio_net"] * (stop + c) + c, {**cfg, "duree_max": 240}, ec)
                        s["loin"] = x and x[0]
                    signaux[style].append(s)
            hasard[style][p] = permis
    return signaux, hasard


def main(sortie, ancien=None, client=None, jours=JOURS, tirages=1000):
    from revolutx import RevolutX
    debut_h = time.time()
    client = client or RevolutX()
    fin = int(time.time() * 1000) // JOUR * JOUR
    dispo = client.paires()
    paires = [f"{c}-EUR" for c in UNIVERS if f"{c}-EUR" in dispo]
    prix = client.prix(paires)[1]
    ecarts = {p: 100 * (x["ask"] - x["bid"]) / ((x["ask"] + x["bid"]) / 2) for p, x in prix.items()}
    donnees = {}
    for p in paires:
        b = client.bougies(p, fin - jours * JOUR, fin)
        if len(b) > 1600:
            donnees[p] = b
    empreinte = hashlib.sha256(json.dumps(donnees, separators=(",", ":")).encode()).hexdigest()[:16]
    print(f"::notice::Labo : {len(donnees)} cryptos lues en {time.time() - debut_h:.0f} s, empreinte {empreinte}")
    series = {p: S.analyser(b) for p, b in donnees.items()}
    debut = min(b[0][0] for b in donnees.values()) + 1250 * HEURE
    coupe = debut + int((fin - debut) * PART_REGLAGE) // HEURE * HEURE
    signaux, hasard = etudier(series, ecarts, debut, coupe, fin)
    classiques = {p: b for p, b in donnees.items() if p.split("-")[0] in CLASSIQUES}
    sc = {p: series[p] for p in classiques}
    lignes, trades_eq = [], []
    for ident, nom, style, plus in ESSAIS:
        cfg, tirage = config(style, plus), random.Random(GRAINE)
        cle, seuil = "loin" if cfg.get("loin") else "ra" if cfg.get("attente") else "r", cfg["score_min"]
        choisies = {p for p in series if ecarts.get(p, B.SPREAD) <= cfg.get("ecart_max", 1e9)}
        garde = [s for s in signaux[style] if s["note"] >= seuil - (S.SCORE_REBOND if s["strat"] == "rebond" else 0) and s["strat"] not in cfg.get("sans", ()) and s["p"] in choisies]
        ligne = {"id": ident, "nom": nom, "periodes": {}}
        for per, a, z in (("reglage", debut, coupe), ("verification", coupe, fin)):
            l = [s for s in garde if a <= s["t"] < z and s[cle] is not None]
            g = {}
            for s in l:
                g.setdefault(s["t"] // (7 * JOUR), []).append(s[cle])
            moy, bas, haut = intervalle(g, tirage)
            compte = {}
            for s in l:
                compte[s["p"]] = compte.get(s["p"], 0) + 1
            # autant d'achats au hasard, dans les mêmes cryptos, avec le même style de stop et d'objectif
            res, mieux, total = {}, 0, []
            for _ in range(tirages if l else 0):
                x = []
                for p, n in compte.items():
                    f, possibles = series[p], hasard[style][p]
                    lo, hi = (next((k for k, i in enumerate(possibles) if f["t"][i] >= lim), len(possibles)) for lim in (a, z)) if (p, per) not in res else res[p, per]
                    res[p, per] = lo, hi
                    for i in tirage.choices(possibles[lo:hi], k=n) if hi > lo else []:
                        if (p, i) not in res:
                            stop = cfg["stop_atr"] * f["atr"][i] / f["c"][i]
                            c = S.cout_aller_retour(cfg, ecarts.get(p, B.SPREAD))
                            v = B.suite(f, i, stop, cfg["ratio_net"] * (stop + c) + c, cfg, ecarts.get(p, B.SPREAD))
                            res[p, i] = v and v[0]
                        if res[p, i] is not None:
                            x.append(res[p, i])
                if x:
                    total.append(st.mean(x))
                    mieux += moy > total[-1]
            r = B.simuler(classiques, cfg, 1000, a, z, arret_drawdown=False, series={p: f for p, f in sc.items() if p in choisies} or sc, ecarts=ecarts)
            if ident == "equilibre":
                trades_eq += [100 * t["pnl"] / (t["quantite"] * t["entree_prix"]) for t in r["trades"]]
            ligne["periodes"][per] = {
                "signaux": len(l), "gagnants": 100 * sum(v > 0 for v in (s[cle] for s in l)) / len(l) if l else None,
                "moyenne": moy, "bas": bas, "haut": haut, "hasard": 100 * mieux / len(total) if total else None, "moyenne_hasard": st.mean(total) if total else None,
                "rendement": r["rendement"], "trades": r["nb"], "baisse": r["drawdown"], "sharpe": r["sharpe"]}
        v = ligne["periodes"]["verification"]
        ligne["criteres"] = {"trades": v["signaux"] >= 300, "gain": (v["bas"] or -1) > 0, "hasard": (v["hasard"] or 0) >= 95, "baisse": v["baisse"] < 20}
        ligne["reussi"] = all(ligne["criteres"].values())
        lignes.append(ligne)
        print(f"::notice::{nom} : vérification {v['signaux']} signaux, {v['moyenne'] or 0:+.2f} % par trade [{v['bas'] or 0:+.2f} ; {v['haut'] or 0:+.2f}], "
              f"mieux que {v['hasard'] or 0:.0f} % du hasard, portefeuille {v['rendement']:+.1f} %, baisse {v['baisse']:.0f} %")
    notes = []
    for lo, hi in ((0, 60), (60, 70), (70, 80), (80, 101)):
        x = [s["r"] for s in signaux["equilibre"] if lo <= s["note"] < hi and s["r"] is not None]
        notes.append({"de": lo, "a": hi, "n": len(x), "moyenne": st.mean(x) if x else None, "gagnants": 100 * sum(v > 0 for v in x) / len(x) if x else None})
    strat = {k: [s["r"] for s in signaux["equilibre"] if s["strat"] == k and s["r"] is not None and s["note"] >= 60 - (S.SCORE_REBOND if k == "rebond" else 0)] for k in S.NOMS}
    tir, fins, pires = random.Random(GRAINE), [], []
    for _ in range(5000 if len(trades_eq) > 20 else 0):  # 100 trades tirés parmi ceux du test
        v = haut = 1.0
        pire = 0.0
        for x in tir.choices(trades_eq, k=100):
            v *= 1 + PROFILS["equilibre"]["part"] / 100 * x / 100
            haut = max(haut, v)
            pire = max(pire, 1 - v / haut)
        fins.append(100 * (v - 1))
        pires.append(100 * pire)
    fins.sort(), pires.sort()
    q = lambda l, k: l[int(len(l) * k)] if l else None
    garder = {n: B.garder(classiques, a, z) for n, a, z in (("reglage", debut, coupe), ("verification", coupe, fin))}
    print(f"::notice::Garder les 11 cryptos : {garder['reglage']:+.1f} % puis {garder['verification']:+.1f} %")
    qual = {p: qualite(b) for p, b in donnees.items()}
    for p, x in qual.items():
        print(p, x["bougies"], "bougies, manque", x["manque"], ", 30 j", x["manque_30j"], ", 48 h", x["manque_48h"], ", plus long", x["plus_long"], ", sans échange", x["sans_echange"], f", écart {ecarts.get(p, 0):.3f} %")
    avant = {}
    if ancien:
        with open(ancien) as f:
            avant = json.load(f)
    cahier = avant.get("cahier", [])[-60:]
    cahier.append({"t": int(time.time() * 1000), "version": S.VERSION, "empreinte": empreinte, "essais": [e[0] for e in ESSAIS], "reussis": [l["id"] for l in lignes if l["reussi"]]})
    resultat = {"t": int(time.time() * 1000), "version": S.VERSION, "empreinte": empreinte, "graine": GRAINE, "debut": debut, "coupe": coupe, "fin": fin,
               "cryptos": len(donnees), "lignes": lignes, "criteres": CRITERES, "notes": notes, "garder": garder,
               "strategies": {k: {"n": len(x), "moyenne": st.mean(x) if x else None} for k, x in strat.items()},
               "monte_carlo": {"trades": 100, "bas": q(fins, .05), "milieu": q(fins, .5), "haut": q(fins, .95), "perte": 100 * sum(x < 0 for x in fins) / len(fins) if fins else None,
                               "baisse": q(pires, .5), "baisse_forte": q(pires, .95)},
               "donnees": {p: {**x, "ecart": ecarts.get(p)} for p, x in qual.items()}, "cahier": cahier, "lentes": avant.get("lentes"), "idees": avant.get("idees"), "pertes": avant.get("pertes"), "grille": avant.get("grille")}
    with open(sortie, "w") as f:
        json.dump(resultat, f, ensure_ascii=False)
    print(f"Terminé en {time.time() - debut_h:.0f} s")


if __name__ == "__main__":
    main(*sys.argv[1:3])
