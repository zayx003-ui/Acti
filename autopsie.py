"""Autopsie des trades finis : qu'a fait le prix pendant les 24 heures suivantes ? Des faits, pour apprendre des pertes.

Rien ici n'achète, ne vend ou ne change une règle. Les prix viennent des bougies déjà lues pour l'analyse.
"""
from strategie import HEURE

ATTENTE = 24 * HEURE
SEUIL = 0.5  # % : en dessous, on dit que le prix n'a presque pas bougé


def suivre(trades, brut, now):
    """Remplit une seule fois la case « apres » des trades assez anciens. -> nombre de trades examinés."""
    n = 0
    for t in trades:
        if t.get("apres") or not t.get("sortie_prix") or now < t["sortie"] + ATTENTE + HEURE:
            continue
        b = [x for x in brut.get(t["paire"]) or [] if t["entree"] - HEURE < x[0] < t["sortie"] + ATTENTE]
        suite = [x for x in b if x[0] >= t["sortie"]]
        if len(suite) < 20 or b[0][0] > t["entree"] + HEURE:  # il manque des heures : on ne conclut pas
            continue
        pct = lambda x, ref: round(100 * (x / ref - 1), 2)
        pendant = [x for x in b if x[0] < t["sortie"]] or suite[:1]
        t["apres"] = {"h24": pct(suite[-1][4], t["sortie_prix"]), "bas": pct(min(x[3] for x in suite), t["sortie_prix"]),
                      "haut": pct(max(x[2] for x in suite), t["sortie_prix"]), "sommet": pct(max(x[2] for x in pendant), t["entree_prix"])}
        n += 1
    return n


def verdict(t):
    """Un mot sur une perte : le stop a évité pire, il est parti trop tôt, ou ça n'a rien changé."""
    a = t.get("apres")
    if not a or t["pnl"] >= 0:
        return None
    return "utile" if a["h24"] < -SEUIL else "tot" if a["h24"] > SEUIL else "neutre"


def resume(trades):
    v = [(verdict(t), t["apres"]["h24"]) for t in trades if verdict(t)]
    return {"n": len(v), **{k: sum(x == k for x, _ in v) for k in ("utile", "tot", "neutre")}, "h24": round(sum(x for _, x in v) / len(v), 2) if v else None}
