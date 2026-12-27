"""Les règles du bot : indicateurs, décision, taille de position, sorties, limites.

Tout est en fonctions pures : mêmes données -> même décision. Le direct et le
backtest appellent exactement ce fichier.
"""
from bisect import bisect_right
from decimal import ROUND_DOWN, Decimal

VERSION = "1.0"  # à changer dès qu'une règle change : chaque décision enregistrée porte ce numéro
HEURE = 3_600_000
JOUR = 24 * HEURE

# nom : (valeur de départ, minimum, maximum, libellé, hausse = plus de risque ?)
REGLAGES = {
    "risque_trade": (0.5, 0.1, 2.0, "Risque par trade (% du capital)", True),
    "perte_jour": (1.5, 0.5, 5.0, "Perte maximale par jour (%)", True),
    "perte_semaine": (3.0, 1.0, 10.0, "Perte maximale sur 7 jours (%)", True),
    "drawdown_max": (5.0, 2.0, 20.0, "Baisse maximale depuis le plus haut (%)", True),
    "pertes_suite": (4, 2, 10, "Pertes d'affilée avant 24 h de repos", True),
    "trades_jour": (3, 1, 10, "Trades maximum par jour", True),
    "repos_perte": (6, 0, 48, "Repos après une perte (heures)", False),
    "ratio_net": (2.0, 1.0, 5.0, "Gain visé / risque, après frais", False),
    "score_min": (60, 40, 95, "Score minimal pour acheter", False),
    "stop_atr": (2.0, 1.0, 5.0, "Distance du stop (× ATR)", False),
    "suivi_atr": (3.0, 1.0, 8.0, "Distance du stop suiveur (× ATR)", False),
    "duree_max": (96, 6, 720, "Durée maximale d'une position (heures)", False),
    "frais": (0.09, 0.0, 1.0, "Frais par ordre (%)", False),
    "slippage": (0.05, 0.0, 1.0, "Slippage estimé par ordre (%)", False),
    "spread_max": (0.20, 0.02, 1.0, "Spread maximal accepté (%)", True),
}
ENTIERS = {"pertes_suite", "trades_jour"}
DEFAUT = {k: v[0] for k, v in REGLAGES.items()}
NOMS = {"tendance": "Suivi de tendance", "cassure": "Cassure de résistance", "rebond": "Rebond RSI"}
PROFILS = {  # les trois styles de l'ancienne règle, gardés pour la note et pour le Labo
    "prudent": {"stop_atr": 2.0, "part": 50, "perte_totale": 15, "trades_jour": 1, "score_min": 70},
    "equilibre": {"stop_atr": 2.0, "part": 75, "perte_totale": 25, "trades_jour": 2, "score_min": 60},
    "risque": {"stop_atr": 2.5, "part": 100, "perte_totale": 40, "trades_jour": 3, "score_min": 55},
}
SCORE_REBOND = 15  # un rebond part d'un creux : son score est naturellement plus bas


# ---------------------------------------------------------------- indicateurs
def ema(x, n):
    a, s, y = 2 / (n + 1), [None] * len(x), None
    for i, v in enumerate(x):
        if i == n - 1:
            y = sum(x[:n]) / n
        elif i >= n:
            y = a * v + (1 - a) * y
        s[i] = y
    return s


def _wilder(x, n, debut):
    """Moyenne lissée de Wilder, première valeur = moyenne simple."""
    s, y = [None] * len(x), None
    for i in range(debut, len(x)):
        k = i - debut
        if k == n - 1:
            y = sum(x[debut:i + 1]) / n
        elif k >= n:
            y = (y * (n - 1) + x[i]) / n
        s[i] = y
    return s


def rsi(c, n=14):
    d = [0.0] + [b - a for a, b in zip(c, c[1:])]
    g, p = _wilder([max(v, 0) for v in d], n, 1), _wilder([max(-v, 0) for v in d], n, 1)
    return [None if a is None else (50.0 if a == b == 0 else 100 * a / (a + b)) for a, b in zip(g, p)]


def _vraie_amplitude(h, l, c):
    return [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]


def atr(h, l, c, n=14):
    return _wilder(_vraie_amplitude(h, l, c), n, 1)


def adx(h, l, c, n=14):
    plus, moins = [0.0], [0.0]
    for i in range(1, len(c)):
        a, b = h[i] - h[i - 1], l[i - 1] - l[i]
        plus.append(a if a > b and a > 0 else 0.0)
        moins.append(b if b > a and b > 0 else 0.0)
    tr, p, m = atr(h, l, c, n), _wilder(plus, n, 1), _wilder(moins, n, 1)
    dx = [0.0 if not t or not (a + b) else 100 * abs(a - b) / (a + b) for t, a, b in zip(tr, p, m)]
    return _wilder(dx, n, n)


def macd_histo(c):
    r, lent = ema(c, 12), ema(c, 26)
    ligne = [None if b is None else a - b for a, b in zip(r, lent)]
    signal = ema(ligne[25:], 9) if len(c) > 25 else []
    signal = [None] * min(25, len(c)) + signal
    return [None if s is None else m - s for m, s in zip(ligne, signal)]


def agreger(b, heures):
    """Bougies 1 h -> bougies plus longues, alignées sur l'heure UTC."""
    pas, s = heures * HEURE, []
    for t, o, h, l, c, v in b:
        d = t - t % pas
        if s and s[-1][0] == d:
            x = s[-1]
            x[2], x[3], x[4], x[5] = max(x[2], h), min(x[3], l), c, x[5] + v
        else:
            s.append([d, o, h, l, c, v])
    return s


def _tendance_longue(b, heures):
    """Pour chaque bougie 1 h : tendance de la dernière grande bougie TERMINÉE."""
    g = agreger(b, heures)
    c = [x[4] for x in g]
    e20, e50 = ema(c, 20), ema(c, 50)
    fins = [x[0] + heures * HEURE for x in g]
    s = []
    for x in b:
        k = bisect_right(fins, x[0] + HEURE) - 1
        if k < 0 or e50[k] is None:
            s.append(None)
        elif c[k] > e50[k] and e20[k] > e50[k]:
            s.append(1)
        elif c[k] < e50[k] and e20[k] < e50[k]:
            s.append(-1)
        else:
            s.append(0)
    return s


def analyser(b):
    """Calcule toutes les séries. La valeur i n'utilise que les bougies 0..i."""
    o, h, l, c, v = ([x[k] for x in b] for k in range(1, 6))
    n = len(b)
    a = atr(h, l, c)
    amed = [None] * n
    for i in range(200, n):
        amed[i] = sorted(a[i - 168:i])[84]
    return {
        "t": [x[0] for x in b], "o": o, "h": h, "l": l, "c": c, "v": v,
        "ema20": ema(c, 20), "ema50": ema(c, 50), "ema200": ema(c, 200),
        "rsi": rsi(c), "atr": a, "atr_median": amed, "adx": adx(h, l, c), "macd": macd_histo(c),
        "haut48": [max(h[i - 48:i]) if i >= 48 else None for i in range(n)],
        "rvol": [(v[i] / m if i >= 48 and (m := sum(v[i - 48:i]) / 48) > 0 else None) for i in range(n)],
        "t4h": _tendance_longue(b, 4), "t1j": _tendance_longue(b, 24),
    }


# ------------------------------------------------------------------- décision
def cout_aller_retour(cfg, spread):
    """En fraction du montant : frais d'achat et de vente, spread, slippage."""
    return (2 * cfg["frais"] + spread + 2 * cfg["slippage"]) / 100


def attentes(f, i):
    """Les trois façons d'acheter, avec ce qui est déjà rempli à la bougie i. Texte pour l'écran Graphiques."""
    if i < 201 or any(f[k][i] is None or f[k][i - 1] is None for k in ("haut48", "ema20", "t4h", "t1j", "rsi", "macd")):
        return []
    c, avant, rv = f["c"][i], f["c"][i - 1], f["rvol"][i] or 0
    return [
        ["cassure", [["Prix au-dessus de {} (plus haut des 48 h)", f["haut48"][i], c > f["haut48"][i]],
                     ["Il vient juste de passer au-dessus", None, c > f["haut48"][i] and avant <= f["haut48"][i - 1]],
                     [f"Volume au moins 1,5 fois la normale (ici {rv:.1f})".replace(".", ","), None, rv >= 1.5]]],
        ["tendance", [["Tendance 4 h à la hausse", None, f["t4h"][i] == 1],
                      ["Prix qui repasse au-dessus de {} (EMA 20)", f["ema20"][i], c > f["ema20"][i] and avant <= f["ema20"][i - 1]
                       and min(f["l"][i - 2:i + 1]) <= f["ema20"][i]],
                      ["Élan qui accélère (MACD)", None, f["macd"][i] > f["macd"][i - 1]]]],
        ["rebond", [["Tendance du jour à la hausse", None, f["t1j"][i] == 1],
                    [f"RSI qui remonte au-dessus de 30 (ici {f['rsi'][i]:.0f})", None, f["rsi"][i - 1] < 30 <= f["rsi"][i]]]]]


def decider(f, i, cfg, spread=0.05, btc=None):
    """Décision d'entrée sur la bougie i. `spread` en %. `btc` = tendance 1 j de BTC."""
    besoin = ("ema200", "rsi", "atr_median", "adx", "macd", "haut48", "t4h", "t1j")
    if i < 201 or any(f[k][i] is None for k in besoin):
        return {"decision": "WAIT", "score": 0, "strategie": None, "pour": [], "contre": [],
                "blocages": ["Informations insuffisantes pour prendre une décision fiable"], "indicateurs": {}}
    c, a = f["c"][i], f["atr"][i]
    r, hist, rv = f["rsi"][i], f["macd"][i], f["rvol"][i]
    monte = hist > f["macd"][i - 1]
    creux = min(f["l"][i - 11:i + 1]) > min(f["l"][i - 23:i - 11])
    atrp = 100 * a / c
    pour, contre = [], []

    def note(cond, pts, si, sinon):
        (pour if cond else contre).append(si if cond else sinon)
        return pts if cond else 0

    score = note(f["ema20"][i] > f["ema50"][i], 7, "Tendance 1 h haussière", "Tendance 1 h baissière")
    score += note(c > f["ema200"][i], 6, "Prix au-dessus de sa moyenne longue", "Prix sous sa moyenne longue")
    score += note(f["adx"][i] > 20, 7, f"Mouvement net (ADX {f['adx'][i]:.0f})", f"Marché sans direction (ADX {f['adx'][i]:.0f})")
    score += note(45 <= r <= 70, 5, f"RSI sain ({r:.0f})", f"RSI hors zone idéale ({r:.0f})")
    score += note(hist > 0, 5, "MACD positif", "MACD négatif")
    score += note(monte, 5, "Élan qui accélère", "Élan qui ralentit")
    score += note(rv is not None and rv >= 1, 0, "Volume supérieur à la normale", "Volume faible ou absent")
    score += 15 * min((rv or 0) / 2, 1)
    score += note(c > f["ema50"][i], 5, "Prix au-dessus du support mobile", "Prix sous le support mobile")
    score += note(creux, 10, "Creux de plus en plus hauts", "Creux de plus en plus bas")
    score += note(0.15 <= atrp <= 2.5, 10, f"Volatilité normale ({atrp:.2f} % par heure)", f"Volatilité inadaptée ({atrp:.2f} % par heure)")
    score += note(f["t4h"][i] == 1, 8, "Tendance 4 h haussière", "Tendance 4 h non haussière")
    score += note(f["t1j"][i] == 1, 7, "Tendance journalière haussière", "Tendance journalière non haussière")
    score += 10 * max(0, 1 - spread / cfg["spread_max"])
    score = round(score)

    # Les trois déclencheurs. Sans déclencheur, on n'achète jamais, même avec un bon score.
    strat = None
    if c > f["haut48"][i] and f["c"][i - 1] <= f["haut48"][i - 1] and (rv or 0) >= 1.5:
        strat = "cassure"
    elif (f["t4h"][i] == 1 and min(f["l"][i - 2:i + 1]) <= f["ema20"][i] and c > f["ema20"][i]
          and f["c"][i - 1] <= f["ema20"][i - 1] and monte):
        strat = "tendance"
    elif f["t1j"][i] == 1 and f["rsi"][i - 1] < 30 <= r:
        strat = "rebond"

    blocages = []
    # Stop et objectif : automatiques (selon la volatilité) ou choisis à la main (en %).
    fixe = cfg.get("stop_fixe")
    stop = fixe / 100 if fixe else cfg["stop_atr"] * a / c
    cout = cout_aller_retour(cfg, spread)
    but = cfg.get("objectif_fixe")
    objectif = but / 100 if but else cfg["ratio_net"] * (stop + cout) + cout
    if strat:
        seuil = cfg["score_min"] - (SCORE_REBOND if strat == "rebond" else 0)
        tests = [
            (strat in cfg.get("sans", ()), "Signal écarté par les règles"),
            (score < seuil, f"Score {score} sous le minimum ({seuil:g})"),
            (f["t1j"][i] == -1, "Contradiction : la tendance journalière est baissière"),
            (btc == -1, "Bitcoin est en tendance baissière"),
            (spread > cfg["spread_max"], f"Spread trop large ({spread:.2f} %)"),
            (a > 2.5 * f["atr_median"][i], "Volatilité anormale"),
            (c - f["ema20"][i] > 3 * a, "Hausse trop rapide, prix loin de sa moyenne"),
            (r > 78, "Surachat (RSI trop haut)"),
            (not fixe and stop > 0.06, "Stop trop éloigné"),
            (not fixe and stop < 0.003, "Stop trop proche, le bruit le toucherait"),
            (cout > 0.25 * objectif, "Les coûts mangent trop du gain possible"),
            (objectif - cout < stop + cout, "Gain visé plus petit que la perte risquée, après frais"),
        ]
        blocages = [m for cond, m in tests if cond]
    return {
        "decision": "WAIT" if not strat else ("BLOCKED" if blocages else "BUY"),
        "score": score, "strategie": strat, "pour": pour, "contre": contre, "blocages": blocages,
        "stop_rel": stop, "objectif_rel": objectif, "cout_rel": cout,
        "indicateurs": {"rsi": r, "adx": f["adx"][i], "macd": hist, "rvol": rv, "atr_pct": atrp, "agite": a / f["atr_median"][i] if f["atr_median"][i] else None,
                        "ema20": f["ema20"][i], "ema50": f["ema50"][i], "ema200": f["ema200"][i],
                        "t4h": f["t4h"][i], "t1j": f["t1j"][i], "haut48": f["haut48"][i]},
    }


# --------------------------------------------------------------------- risque
def taille(capital, cash, prix, stop_rel, cout_rel, cfg, paire=None):
    """Quantité telle que stop touché + coûts = risque prévu. 0 si impossible."""
    if cfg.get("part"):  # part du capital choisie à la main
        montant = capital * cfg["part"] / 100
    else:
        montant = capital * cfg["risque_trade"] / 100 / (stop_rel + cout_rel)
    montant = min(montant, cash * 0.98)
    paire = paire or {"pas": "0.00000001", "min": 0, "min_devise": 0}
    pas = Decimal(str(paire["pas"]))
    q = float((Decimal(str(montant / prix)) / pas).to_integral_value(ROUND_DOWN) * pas)
    # Trop petit pour la plateforme : on renonce, on ne gonfle jamais le risque.
    return 0.0 if q <= 0 or q < paire["min"] or q * prix < paire["min_devise"] else q


def limites(now, capital, plus_haut, debut_jour, debut_semaine, trades, cfg):
    """Liste des limites atteintes. `trades` = trades fermés [{entree, sortie, pnl}] triés."""
    r = []
    if capital <= plus_haut * (1 - cfg["drawdown_max"] / 100):
        r.append("DRAWDOWN")
    if capital <= debut_jour * (1 - cfg["perte_jour"] / 100):
        r.append("Perte maximale du jour atteinte")
    if capital <= debut_semaine * (1 - cfg["perte_semaine"] / 100):
        r.append("Perte maximale sur 7 jours atteinte")
    if sum(1 for t in trades if t["entree"] >= now - now % JOUR) >= cfg["trades_jour"]:
        r.append("Nombre maximal de trades du jour atteint")
    if trades and trades[-1]["pnl"] < 0:
        if now - trades[-1]["sortie"] < cfg["repos_perte"] * HEURE:
            r.append("Repos après une perte")
        n = 0
        while n < len(trades) and trades[-1 - n]["pnl"] < 0:
            n += 1
        if n >= cfg["pertes_suite"] and now - trades[-1]["sortie"] < JOUR:
            r.append(f"{n} pertes d'affilée : repos de 24 h")
    return r


def suivre(pos, haut, atr_actuel, cfg):
    """Remonte le stop si le trade gagne. Un stop ne redescend JAMAIS."""
    pos["plus_haut"] = max(pos["plus_haut"], haut)
    if cfg.get("suiveur") is False:  # stop et objectif fixes, comme les ordres posés chez Revolut X
        return None
    r = pos["entree_prix"] - pos["stop_initial"]
    gain, stop, motif = pos["plus_haut"] - pos["entree_prix"], pos["stop"], None
    if gain >= r and pos["entree_prix"] * (1 + pos["cout_rel"]) > stop:
        stop, motif = pos["entree_prix"] * (1 + pos["cout_rel"]), "Stop remonté au prix d'achat + frais"
    if gain >= 1.5 * r and pos["plus_haut"] - cfg["suivi_atr"] * atr_actuel > stop:
        stop, motif = pos["plus_haut"] - cfg["suivi_atr"] * atr_actuel, "Stop suiveur remonté"
    if stop > pos["stop"]:
        pos["stop"] = stop
        return motif
    return None


def sortie_signal(f, i, pos, now, cfg):
    if now - pos["entree"] >= cfg["duree_max"] * HEURE:
        return "Durée maximale atteinte"
    if cfg.get("suiveur") is not False and f["t4h"][i] == -1:
        return "Signal invalidé : tendance 4 h devenue baissière"
    return None
