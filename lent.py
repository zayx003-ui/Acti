"""Essai en direct des règles qui ont réussi au Labo, avec 100 € inventés par règle. Aucun ordre ne part d'ici : ce fichier
ne connaît pas le compte réel.

Une décision par jour, à partir des prix quotidiens Revolut X, aux vrais prix d'achat et de vente du moment, frais compris.
"""
import labo_idees as I
import labo_lent as L

JOUR = L.JOUR
CRYPTOS = ("BTC", "ETH")
PETITES = ("BTC", "ETH", "XRP", "XLM", "LTC", "TRX", "ADA")  # celles du test « petit creux » que Revolut X propose
DEPART = 100.0
# id, nom, cryptos, règle. Les trois premières ont réussi les quatre contrôles. La dernière non (2 sur 4) : elle est
# suivie parce qu'elle achète souvent et a peu baissé dans le test.
SUIVIES = [("duo100", "Bitcoin et Ether, moyenne de 100 jours", CRYPTOS, ("moyenne", 100)), ("record", "Bitcoin et Ether, record sur 55 jours", CRYPTOS, ("record", 55)),
           ("vote", "Vote de trois moyennes", CRYPTOS, "vote"), ("creux", "Petit creux dans une longue hausse", PETITES, "creux")]


def complete(b, jour):
    """Tous les jours sont là, jusqu'à hier."""
    return bool(b) and b[-1][0] == (jour - 1) * JOUR and len(b) >= 150 and b[-1][0] - b[0][0] == (len(b) - 1) * JOUR


def cibles(regle, b):
    """Part de l'argent voulue sur chaque crypto, décidée à la clôture d'hier."""
    if isinstance(regle, tuple):
        return {k: (L.positions(x, *regle, False)[-1] > 0) / len(b) for k, x in b.items()}
    t, d = I.aligner({k: [x[:5] for x in v] for k, v in b.items()}, JOUR)
    return {k: w[-1] for k, w in I.poids(regle, t, d).items()}


def valeur(c, prix):
    return c["cash"] + sum(q * prix[f"{k}-EUR"]["bid"] for k, q in c["q"].items())


def passer(e, prix, lire_jours, now, frais):
    """À chaque passage : valeur du moment. Une fois par jour : décision de chaque règle. -> liste des ordres virtuels du jour."""
    if any(f"{k}-EUR" not in prix for k in CRYPTOS):
        return []
    s = e.get("lent")
    if not s:
        s = e["lent"] = {"debut": now, "jour": 0, "depart": {k: prix[f"{k}-EUR"]["ask"] for k in CRYPTOS}, "comptes": {}}
    for ident, nom, cryptos, _ in SUIVIES:  # une règle ajoutée plus tard commence à sa date, pas à celle des autres
        c = s["comptes"].setdefault(ident, {"cash": DEPART, "q": {}, "ordres": 0, "frais": 0.0, "courbe": [[now, DEPART]], "debut": now, "jour": 0})
        c["nom"] = nom
        c.setdefault("w", {k: 1 / len(cryptos) for k in c["q"]})
    faits, jour = [], now // JOUR
    if s["jour"] == jour and all(c.get("jour", s["jour"]) == jour for c in s["comptes"].values()):
        return []
    b = {k: lire_jours(k) for k in CRYPTOS}
    if not all(complete(x, jour) for x in b.values()):
        return []  # il manque un jour : on ne décide pas, nouvel essai au prochain passage
    for ident, _, cryptos, regle in SUIVIES:
        c = s["comptes"][ident]
        if c.get("jour", 0) == jour:
            continue
        for k in cryptos:
            if k not in b and f"{k}-EUR" in prix:
                b[k] = lire_jours(k)
        ici = {k: b[k] for k in cryptos if k in b and complete(b[k], jour) and f"{k}-EUR" in prix}
        veut = cibles(regle, ici)
        if len(ici) < len(cryptos):  # crypto absente aujourd'hui : on n'y touche pas, et les autres gardent leur part prévue
            veut = {k: w * len(ici) / len(cryptos) for k, w in veut.items()}
        total = valeur(c, {**prix, **{f"{k}-EUR": prix.get(f"{k}-EUR", {"bid": 0}) for k in c["q"]}})
        for k, w in sorted(veut.items(), key=lambda x: x[1] - c["w"].get(x[0], 0)):  # les ventes d'abord
            avant = c["w"].get(k, 0)
            if abs(w - avant) < 1e-9:
                continue
            t = prix[f"{k}-EUR"]
            if w > avant:
                m = min(c["cash"], total * (w - avant))
                c["q"][k] = c["q"].get(k, 0) + m * (1 - frais) / t["ask"]
                c["cash"] -= m
            else:
                q = c["q"].get(k, 0) * (1 - w / avant)
                m = q * t["bid"]
                c["q"][k] = c["q"].get(k, 0) - q
                c["cash"] += m * (1 - frais)
                if not w:
                    c["q"].pop(k)
            c["w"][k] = w
            if not w:
                c["w"].pop(k)
            c["frais"] += m * frais
            c["ordres"] += 1
            faits.append((ident, k, w > avant))
        c["jour"] = jour
        if all(f"{k}-EUR" in prix for k in c["q"]):
            c["courbe"] = (c["courbe"] + [[now, round(valeur(c, prix), 3)]])[-800:]
    s["jour"] = jour
    return faits


def vue(e, prix):
    s = e.get("lent")
    if not s or any(f"{k}-EUR" not in prix for k in CRYPTOS):
        return None
    garder = 100 * (sum(prix[f"{k}-EUR"]["bid"] / s["depart"][k] for k in CRYPTOS) / len(CRYPTOS) - 1)
    return {"debut": s["debut"], "decide": bool(s["jour"]), "garder": garder,
            "comptes": [{"id": i, "nom": c["nom"], "gain": 100 * (valeur(c, prix) / DEPART - 1) if all(f"{k}-EUR" in prix for k in c["q"]) else None, "tient": sorted(c["q"]),
                         "ordres": c["ordres"], "debut": c.get("debut", s["debut"]), "courbe": c["courbe"][-200:]} for i, c in s["comptes"].items()]}
