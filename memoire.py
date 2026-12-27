"""Mémoire des décisions. Chaque signal est gardé tel qu'il était à l'instant de la décision, jamais réécrit ensuite.

Plus tard, seule la case « suite » est remplie : ce qu'un achat aurait donné, frais compris. Elle sert à juger les refus.
"""
import backtest as B
import strategie as S

MAX = 800


def _court(x):
    return float(f"{x:.5g}") if isinstance(x, float) else x


def noter(e, d, cfg, ecart):
    """Enregistre un signal (achat ou refus). Les heures sans signal ne sont pas gardées : elles se recalculent."""
    if not d.get("strategie"):
        return None
    l = e.setdefault("memoire", [])
    ident = f"{d['paire']}:{d['bougie']}"
    if any(m["id"] == ident for m in l[-200:]):
        return None
    m = {"id": ident, "t": d["bougie"] + S.HEURE, "p": d["paire"], "v": S.VERSION, "strat": d["strategie"], "note": d["score"], "dec": d["decision"],
         "raisons": list(d["blocages"]), "pour": d["pour"], "contre": d["contre"], "prix": d.get("prix"), "stop": _court(100 * d["stop_rel"]),
         "but": _court(100 * d["objectif_rel"]), "min": cfg["score_min"], "ecart": _court(ecart),
         "ind": {k: _court(v) for k, v in d["indicateurs"].items() if k in ("rsi", "adx", "rvol", "atr_pct", "agite", "t4h", "t1j")}, "refus": {}, "suite": None}
    l.append(m)
    e["memoire"] = l[-MAX:]
    return m


def suivre(e, p, f, cfg):
    """Remplit « suite » pour les signaux passés de cette crypto dont l'histoire est terminée."""
    index = None
    for m in e.get("memoire", []):
        if m["p"] != p or m["suite"] is not None:
            continue
        index = index or {t: i for i, t in enumerate(f["t"])}
        i = index.get(m["t"] - S.HEURE)
        r = B.suite(f, i, m["stop"] / 100, m["but"] / 100, cfg, m["ecart"]) if i is not None else None
        if r:
            m["suite"] = [round(r[0], 2), r[1], r[2]]


def resume(e):
    """Les refus ont-ils évité des pertes ? Moyennes simples, avec le nombre de cas."""
    fini = [m for m in e.get("memoire", []) if m["suite"]]
    pris = [m["suite"][0] for m in fini if m["dec"] == "BUY"]
    non = [m["suite"][0] for m in fini if m["dec"] != "BUY"]
    moy = lambda l: round(sum(l) / len(l), 2) if l else None
    return {"signaux": len(e.get("memoire", [])), "gardes": [len(pris), moy(pris)], "refuses": [len(non), moy(non)]}
