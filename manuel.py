"""« Trader » : la personne achète et vend elle-même, avec de l'argent inventé, aux vrais prix Revolut X.

Aucun lien avec le compte réel : ce fichier ne reçoit que le courtier virtuel.
"""
DEPART, MINI, MAXI, POSITIONS = 1000.0, 1.0, 100_000.0, 8


def neuf(somme, now, trades=()):
    return {"somme": somme, "cash": somme, "debut": now, "pos": [], "trades": list(trades), "courbe": [[now, somme]], "vu": now, "n": 0}


def nombre(x, a, z, nom):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not a <= x <= z:
        raise ValueError(f"{nom} : entre {a:g} et {z:g}")
    return float(x)


def valeur(m, prix, frais):
    return m["cash"] + sum(p["quantite"] * prix.get(p["paire"], {}).get("bid", p["dernier"]) * (1 - frais) for p in m["pos"])


def acheter(m, courtier, paire, montant, stop, objectif, prix, now):
    montant = nombre(montant, MINI, MAXI, "Montant")
    stop = None if stop is None else nombre(stop, 0.5, 50, "Stop")
    objectif = None if objectif is None else nombre(objectif, 0.5, 500, "Objectif")
    t = prix.get(paire)
    if not t:
        raise ValueError("Prix absent pour cette crypto, réessaie plus tard")
    if montant > m["cash"] + 0.005:
        raise ValueError(f"Il te reste {m['cash']:.2f} € virtuels".replace(".", ","))
    if len(m["pos"]) >= POSITIONS:
        raise ValueError(f"{POSITIONS} positions au maximum")
    montant = min(montant, m["cash"])
    a = courtier.acheter(None, paire, montant / (t["ask"] * 1.01), t["ask"] * 1.01, None)  # on descend dans le vrai carnet, 1 % au plus
    if not a or a["paye"] < 0.5 * montant:
        raise ValueError("Pas assez de vendeurs pour ce montant")
    m["n"] += 1
    m["cash"] -= a["paye"]
    p = {"id": f"m{m['n']}", "paire": paire, "entree": now, "quantite": a["quantite"], "paye": a["paye"], "entree_prix": a["prix"], "frais": a["frais"], "dernier": t["bid"],
         "stop": a["prix"] * (1 - stop / 100) if stop else 0.0, "objectif": a["prix"] * (1 + objectif / 100) if objectif else 1e18, "vu": now}
    m["pos"].append(p)
    return p


def _fermer(m, p, v):
    m["pos"].remove(p)
    m["cash"] += v["recu"]
    t = {k: p[k] for k in ("id", "paire", "entree", "paye", "entree_prix")}
    t.update(sortie=v["t"], sortie_prix=v["prix"], pnl=v["recu"] - p["paye"], frais=p["frais"] + v["frais"], motif=v["motif"])
    m["trades"] = (m["trades"] + [t])[-300:]
    return t


def vendre(m, courtier, ident, now):
    p = next((p for p in m["pos"] if p["id"] == ident), None)
    if not p:
        raise ValueError("Cette position est déjà vendue")
    return _fermer(m, p, courtier.vendre(p, "Vendue par toi", now, None))


def surveiller(m, courtier, prix, now, frais):
    """Stop et objectif, relus sur les bougies écoulées. -> trades fermés tout seuls."""
    faits = []
    for p in list(m["pos"]):
        if p["paire"] in prix:
            p["dernier"] = prix[p["paire"]]["bid"]
        if p["stop"] or p["objectif"] < 1e17:
            v = courtier.verifier(p, p["vu"], now, None)
            if v:
                faits.append(_fermer(m, p, v))
                continue
        p["vu"] = now
    m["courbe"] = m["courbe"] + [[now, round(valeur(m, prix, frais), 4)]]
    if len(m["courbe"]) > 1500:
        m["courbe"] = m["courbe"][:700:2] + m["courbe"][700:]
    return faits


def vue(m, prix, frais):
    if not m:
        return None
    pas = max(1, len(m["courbe"]) // 300)
    return {**{k: m[k] for k in ("somme", "cash", "debut")}, "valeur": valeur(m, prix, frais), "courbe": m["courbe"][::pas] + m["courbe"][-1:], "trades": m["trades"][::-1][:100],
            "pos": [{**p, "objectif": p["objectif"] if p["objectif"] < 1e17 else None, "stop": p["stop"] or None,
                     "gain": p["quantite"] * p["dernier"] * (1 - frais) - p["paye"]} for p in m["pos"]]}
