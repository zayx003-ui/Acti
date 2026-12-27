"""Mode actif : acheter de petits creux sur plusieurs cryptos, une petite part chacune, avec un stop serré.

python labo_actif.py RESULTATS.json   (ajoute la partie « actif » au fichier du Labo). Vrais prix Revolut X, aucune clé.
Les variantes sont écrites AVANT le test.
"""
import json
import statistics as st
import sys
import time

import strategie as S

HEURE, JOUR = S.HEURE, S.JOUR
PAIRES = ("BTC", "ETH", "SOL", "XRP")
FRAIS, GLISSE = 0.0009, 0.0005
# nom : creux depuis le plus haut de 24 h, objectif, stop, filtre de tendance, durée max en heures
VARIANTES = {
    "prudente": (.015, .015, .025, True, 72), "serree": (.010, .012, .015, True, 48), "large": (.020, .025, .030, True, 96),
    "egale": (.015, .020, .020, True, 72), "sans_filtre": (.015, .015, .025, False, 72)}
ARRET = 0.25  # tout s'arrête après 25 % de perte


def signal(f, i, btc, creux, filtre):
    """Achat si le prix a reculé de `creux` depuis son plus haut de 24 h, commence à remonter, et que rien n'est en chute."""
    if i < 1300 or f["t1j"][i] is None or f["t4h"][i] is None:
        return False
    haut = max(f["h"][i - 23:i + 1])
    if filtre and (f["t1j"][i] == -1 or btc == -1 or f["t4h"][i] == -1 or f["atr"][i] > 2 * (f["atr_median"][i] or 1e18)):
        return False
    return f["c"][i] <= haut * (1 - creux) and f["c"][i] > f["o"][i]


def jouer(series, ecarts, v, debut, fin, arret=True):
    creux, but, stop, filtre, duree = v
    n = len(series)
    index = {p: {t: i for i, t in enumerate(f["t"])} for p, f in series.items()}
    tb = dict(zip(series["BTC-EUR"]["t"], series["BTC-EUR"]["t1j"])) if "BTC-EUR" in series else {}
    cash, pos, attente, repos, trades = {p: 1 / n for p in series}, {}, set(), {}, []
    haut = 1.0
    pire, coupe = 0.0, None
    for t in range(debut, fin, HEURE):
        for p, f in series.items():
            i = index[p].get(t)
            if i is None:
                continue
            c = ecarts[p] / 200 + GLISSE
            if p in attente:
                attente.discard(p)
                e = f["o"][i] * (1 + c)
                pos[p] = [e, cash[p] * (1 - FRAIS) / e, t, cash[p]]
                cash[p] = 0.0
            if p in pos:
                e, q, t0, mise = pos[p]
                x = m = None
                if f["l"][i] <= e * (1 - stop):
                    x, m = min(f["o"][i], e * (1 - stop)), "stop"
                elif f["h"][i] >= e * (1 + but):
                    x, m = max(f["o"][i], e * (1 + but)), "objectif"
                elif t - t0 >= duree * HEURE:
                    x, m = f["c"][i], "durée"
                if x:
                    cash[p] = q * x * (1 - c) * (1 - FRAIS)
                    trades.append((t, p, 100 * (cash[p] / mise - 1), m))
                    del pos[p]
                    repos[p] = t + (12 if m == "stop" else 1) * HEURE
            elif t >= repos.get(p, 0) and signal(f, i, tb.get(t), creux, filtre):
                attente.add(p)
        v_ = sum(cash.values()) + sum(q * series[p]["c"][index[p][t]] for p, (e, q, _, _) in pos.items() if t in index[p])
        if any(t not in index[p] for p in pos):
            continue
        haut = max(haut, v_)
        pire = max(pire, 1 - v_ / haut)
        if arret and v_ <= 1 - ARRET:
            coupe = t
            break
    fin_v = sum(cash.values()) + sum(q * series[p]["c"][-1 if index[p].get(fin - HEURE) is None else index[p][fin - HEURE]] for p, (e, q, _, _) in pos.items()) if not coupe else 1 - ARRET
    r = [x[2] for x in trades]
    return {"rendement": 100 * (fin_v - 1), "baisse": 100 * pire, "trades": len(r), "par_jour": len(r) / ((fin - debut) / JOUR), "gagnants": 100 * sum(x > 0 for x in r) / len(r) if r else None,
            "moyenne": st.mean(r) if r else None, "arret": coupe}


def main(fichier):
    from revolutx import RevolutX
    client, maintenant = RevolutX(), int(time.time() * 1000)
    infos = client.paires()
    for c in ("BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "LINK", "LTC"):  # données publiques
        x = infos.get(f"{c}-EUR", {})
        print(f"::notice::{c}-EUR ordre minimum : {x.get('min')} {c}, {x.get('min_devise')} €, pas {x.get('pas')}")
    paires = [f"{c}-EUR" for c in PAIRES]
    prix = client.prix(paires)[1]
    ecarts = {p: 100 * (x["ask"] / x["bid"] - 1) for p, x in prix.items()}
    print("::notice::Écarts : " + ", ".join(f"{p} {e:.3f} %" for p, e in ecarts.items()))
    fin = maintenant // JOUR * JOUR
    series = {p: S.analyser(client.bougies(p, fin - 400 * JOUR, fin)) for p in paires}
    debut = max(f["t"][0] for f in series.values()) + 1300 * HEURE
    milieu = debut + (fin - debut) // 2 // HEURE * HEURE
    lignes = []
    for nom, v in VARIANTES.items():
        l = {"id": nom, "regles": v, "debut": jouer(series, ecarts, v, debut, milieu), "fin": jouer(series, ecarts, v, milieu, fin), "tout": jouer(series, ecarts, v, debut, fin)}
        lignes.append(l)
        for k in ("debut", "fin", "tout"):
            x = l[k]
            print(f"::notice::{nom} {k} : {x['rendement']:+.1f} %, baisse {x['baisse']:.0f} %, {x['trades']} trades ({x['par_jour']:.2f}/jour), {x['gagnants'] or 0:.0f} % gagnants, {x['moyenne'] or 0:+.2f} % par trade")
    garder = {k: 100 * (st.mean(next(c for t, c in zip(f["t"], f["c"]) if t >= z - 2 * HEURE) / next(c for t, c in zip(f["t"], f["c"]) if t >= a) for f in series.values()) - 1) for k, a, z in (("debut", debut, milieu), ("fin", milieu, fin), ("tout", debut, fin))}
    print("::notice::Garder : " + ", ".join(f"{k} {v:+.1f} %" for k, v in garder.items()))
    try:
        with open(fichier) as f:
            tout = json.load(f)
    except (OSError, ValueError):
        tout = {}
    tout["actif"] = {"t": maintenant, "de": debut, "a": fin, "lignes": lignes, "garder": garder}
    with open(fichier, "w") as f:
        json.dump(tout, f, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
