"""Rejoue les règles sur le passé, heure par heure, sans jamais voir le futur.

Décision à la clôture de l'heure i, achat à l'ouverture de l'heure i+1. Si le stop
et l'objectif sont touchés dans la même bougie, on compte le stop (hypothèse prudente).
"""
import math

import strategie as S

SPREAD = 0.05  # % supposé : l'historique du spread n'existe pas dans l'API


def simuler(donnees, cfg, capital=1000.0, debut=None, fin=None, arret_drawdown=True, series=None):
    series = series or {p: S.analyser(b) for p, b in donnees.items()}
    index = {p: {t: i for i, t in enumerate(f["t"])} for p, f in series.items()}
    btc = next((p for p in series if p.startswith("BTC-")), None)
    temps = sorted({t for f in series.values() for t in f["t"] if (debut or 0) <= t < (fin or 1 << 62)})
    cash, pos, ordre, trades, courbe = capital, None, None, [], []
    haut, arret, dernier = capital, None, {}
    jour, val_jour, valeurs = None, capital, []
    glisse = (SPREAD / 2 + cfg["slippage"]) / 100
    frais = cfg["frais"] / 100

    def fermer(prix, t, motif):
        nonlocal cash, pos
        px = prix * (1 - glisse)
        cash += pos["quantite"] * px * (1 - frais)
        pnl = pos["quantite"] * (px * (1 - frais) - pos["entree_prix"] * (1 + frais))
        trades.append({**pos, "sortie": t, "sortie_prix": px, "pnl": pnl, "motif": motif})
        pos = None

    for t in temps:
        if t // S.JOUR != jour:
            jour = t // S.JOUR
            val_jour = courbe[-1][1] if courbe else capital
            valeurs.append(val_jour)
        # 1. achat décidé à la clôture précédente
        if ordre and ordre["t"] == t and t in index[ordre["paire"]]:
            p, d = ordre["paire"], ordre["d"]
            px = series[p]["o"][index[p][t]] * (1 + glisse)
            q = S.taille(cash, cash / (1 + frais), px, d["stop_rel"], d["cout_rel"], cfg)
            if q:
                cash -= q * px * (1 + frais)
                stop = px * (1 - d["stop_rel"])
                pos = {"paire": p, "strategie": d["strategie"], "score": d["score"], "entree": t, "entree_prix": px,
                       "quantite": q, "stop": stop, "stop_initial": stop, "objectif": px * (1 + d["objectif_rel"]),
                       "cout_rel": d["cout_rel"], "plus_haut": px}
        ordre = None
        # 2. position ouverte : stop d'abord, puis objectif
        if pos and t in index[pos["paire"]]:
            f = series[pos["paire"]]
            i = index[pos["paire"]][t]
            if f["l"][i] <= pos["stop"]:
                fermer(min(f["o"][i], pos["stop"]), t + S.HEURE, "Stop suiveur" if pos["stop"] > pos["stop_initial"] else "Stop-loss")
            elif f["h"][i] >= pos["objectif"]:
                fermer(max(f["o"][i], pos["objectif"]), t + S.HEURE, "Objectif atteint")
            else:
                motif = S.sortie_signal(f, i, pos, t + S.HEURE, cfg)
                if motif:
                    fermer(f["c"][i], t + S.HEURE, motif)
                else:
                    S.suivre(pos, f["h"][i], f["atr"][i], cfg)
        for p in series:
            if t in index[p]:
                dernier[p] = series[p]["c"][index[p][t]]
        valeur = cash + (pos["quantite"] * dernier[pos["paire"]] if pos else 0)
        haut = max(haut, valeur)
        courbe.append((t + S.HEURE, valeur))
        # 3. nouvelle décision
        if pos or arret:
            continue
        lim = S.limites(t + S.HEURE, valeur, haut if arret_drawdown else valeur, val_jour,
                        valeurs[-7] if len(valeurs) >= 7 else capital, trades[-50:], cfg)
        if "DRAWDOWN" in lim:
            arret = t
        if lim:
            continue
        tb = series[btc]["t1j"][index[btc][t]] if btc and t in index[btc] else None
        choix = []
        for p, f in series.items():
            if t in index[p]:
                d = S.decider(f, index[p][t], cfg, SPREAD, tb)
                if d["decision"] == "BUY":
                    choix.append((d["score"], p, d))
        if choix:
            _, p, d = max(choix, key=lambda x: (x[0], x[1]))
            ordre = {"t": t + S.HEURE, "paire": p, "d": d}
    if pos:
        fermer(dernier[pos["paire"]], temps[-1] + S.HEURE, "Fin du test")
        courbe[-1] = (courbe[-1][0], cash)
    return {"trades": trades, "courbe": courbe, "arret": arret, **bilan(trades, courbe, capital)}


def signaux(f, btc, cfg, heures=600):
    """Où les règles auraient acheté et vendu cette crypto, seule, sur les dernières heures. Mêmes hypothèses que `simuler`."""
    glisse, frais = (SPREAD / 2 + cfg["slippage"]) / 100, cfg["frais"] / 100
    tb = dict(zip(btc["t"], btc["t1j"])) if btc else {}
    sortie, pos, ordre = [], None, None
    for i in range(max(1, len(f["t"]) - heures), len(f["t"])):
        t, motif, prix = f["t"][i], None, None
        if ordre:
            px = f["o"][i] * (1 + glisse)
            stop = px * (1 - ordre["stop_rel"])
            pos, ordre = {"strategie": ordre["strategie"], "entree": t, "entree_prix": px, "stop": stop, "stop_initial": stop,
                          "objectif": px * (1 + ordre["objectif_rel"]), "cout_rel": ordre["cout_rel"], "plus_haut": px}, None
        if pos:
            if f["l"][i] <= pos["stop"]:
                motif, prix = "Stop-loss", min(f["o"][i], pos["stop"])
            elif f["h"][i] >= pos["objectif"]:
                motif, prix = "Objectif atteint", max(f["o"][i], pos["objectif"])
            else:
                motif, prix = S.sortie_signal(f, i, pos, t + S.HEURE, cfg), f["c"][i]
                if not motif:
                    S.suivre(pos, f["h"][i], f["atr"][i], cfg)
            if motif:
                px = prix * (1 - glisse)
                sortie.append({"strategie": pos["strategie"], "entree": pos["entree"], "entree_prix": pos["entree_prix"], "sortie": t,
                               "sortie_prix": px, "motif": motif, "pct": 100 * (px * (1 - frais) / (pos["entree_prix"] * (1 + frais)) - 1)})
                pos = None
            continue
        d = S.decider(f, i, cfg, SPREAD, tb.get(t))
        if d["decision"] == "BUY":
            ordre = d
    if pos:
        sortie.append({**{k: pos[k] for k in ("strategie", "entree", "entree_prix")}, "sortie": None, "sortie_prix": None, "motif": None, "pct": None})
    return sortie


def bilan(trades, courbe, capital):
    g = [t["pnl"] for t in trades if t["pnl"] > 0]
    p = [-t["pnl"] for t in trades if t["pnl"] <= 0]
    haut = pire = 0.0
    jours = {}
    for t, v in courbe:
        haut = max(haut, v)
        pire = max(pire, 1 - v / haut)
        jours[t // S.JOUR] = v
    v = [capital, *jours.values()]
    r = [b / a - 1 for a, b in zip(v, v[1:])]
    m = sum(r) / len(r) if r else 0
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / len(r)) if r else 0
    neg = math.sqrt(sum(min(x, 0) ** 2 for x in r) / len(r)) if r else 0
    fin = courbe[-1][1] if courbe else capital
    return {
        "capital_final": fin, "rendement": 100 * (fin / capital - 1), "nb": len(trades),
        "reussite": 100 * len(g) / len(trades) if trades else None,
        "profit_factor": sum(g) / sum(p) if p and sum(p) else None,
        "gain_moyen": sum(g) / len(g) if g else None, "perte_moyenne": -sum(p) / len(p) if p else None,
        "esperance": (sum(g) - sum(p)) / len(trades) if trades else None,
        "drawdown": 100 * pire,
        "sharpe": m / sd * math.sqrt(365) if sd else None, "sortino": m / neg * math.sqrt(365) if neg else None,
        "duree_h": sum(t["sortie"] - t["entree"] for t in trades) / len(trades) / S.HEURE if trades else None,
    }


def garder(donnees, debut, fin):
    """Référence : acheter chaque crypto à parts égales au début et ne rien faire."""
    r = []
    for b in donnees.values():
        c = [x for x in b if debut <= x[0] < fin]
        if len(c) > 1:
            r.append(100 * (c[-1][4] / c[0][1] - 1))
    return sum(r) / len(r) if r else None


def rapport(donnees, cfg, capital=1000.0):
    """Test complet + découpage 70 % / 30 % : la règle tient-elle sur les deux ?"""
    donnees = {p: b for p, b in donnees.items() if len(b) > 1600}
    if not donnees:
        raise ValueError("Pas assez d'historique pour un test")
    series = {p: S.analyser(b) for p, b in donnees.items()}
    chauffe = 1250 * S.HEURE  # il faut 50 jours pour connaître la tendance journalière
    debut = min(b[0][0] for b in donnees.values()) + chauffe
    fin = max(b[-1][0] for b in donnees.values()) + S.HEURE
    coupe = debut + int((fin - debut) * 0.7) // S.HEURE * S.HEURE
    lignes = []
    for nom, a, z in (("Période complète", debut, fin), ("Première partie (70 %)", debut, coupe),
                      ("Partie récente (30 %)", coupe, fin)):
        r = simuler(donnees, cfg, capital, a, z, arret_drawdown=False, series=series)
        lignes.append({"nom": nom, "debut": a, "fin": z, "garder": garder(donnees, a, z),
                       **{k: v for k, v in r.items() if k not in ("trades", "courbe")}})
        if nom == "Période complète":
            complet = r
    vrai = simuler(donnees, cfg, capital, debut, fin, series=series)
    c = complet["courbe"]
    par_strat, par_paire = {}, {}
    for t in complet["trades"]:
        for d, k in ((par_strat, S.NOMS[t["strategie"]]), (par_paire, t["paire"])):
            n, s = d.get(k, (0, 0.0))
            d[k] = (n + 1, s + t["pnl"])
    return {"lignes": lignes, "arret_securite": vrai["arret"], "rendement_avec_arret": vrai["rendement"],
            "courbe": c[::max(1, len(c) // 400)] + c[-1:], "paires": list(donnees),
            "par_strategie": par_strat, "par_paire": par_paire}
