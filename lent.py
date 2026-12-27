"""Essai en direct des règles lentes, avec 100 € inventés par règle. Aucun ordre ne part d'ici : ce fichier ne connaît pas le compte réel.

Une décision par jour, à partir des prix quotidiens Revolut X, aux vrais prix d'achat et de vente du moment, frais compris.
"""
import labo_lent as L

JOUR = L.JOUR
CRYPTOS = ("BTC", "ETH")
SUIVIES = [r for r in L.REGLES if r[0] in ("duo100", "record")]  # les deux qui ont réussi les contrôles le 27/12/2026
DEPART = 100.0


def valeur(c, prix):
    return c["cash"] + sum(q * prix[f"{k}-EUR"]["bid"] for k, q in c["q"].items())


def passer(e, prix, lire_jours, now, frais):
    """À chaque passage : valeur du moment. Une fois par jour : décision de chaque règle. -> liste des ordres virtuels du jour."""
    if any(f"{k}-EUR" not in prix for k in CRYPTOS):
        return []
    s = e.get("lent")
    if not s:
        s = e["lent"] = {"debut": now, "jour": 0, "depart": {k: prix[f"{k}-EUR"]["ask"] for k in CRYPTOS},
                         "comptes": {r[0]: {"nom": r[1], "cash": DEPART, "q": {}, "ordres": 0, "frais": 0.0, "courbe": [[now, DEPART]]} for r in SUIVIES}}
    faits, jour = [], now // JOUR
    if s["jour"] != jour:
        b = {k: lire_jours(k) for k in CRYPTOS}
        if any(not x or x[-1][0] != (jour - 1) * JOUR or len(x) < 150 or x[-1][0] - x[0][0] != (len(x) - 1) * JOUR for x in b.values()):
            return []  # il manque un jour : on ne décide pas, nouvel essai au prochain passage
        for ident, _, _, genre, duree, calme in SUIVIES:
            c = s["comptes"][ident]
            for k in CRYPTOS:
                t, dedans = prix[f"{k}-EUR"], L.positions(b[k], genre, duree, calme)[-1] > 0
                if dedans and not c["q"].get(k):
                    m = min(c["cash"], valeur(c, prix) / len(CRYPTOS))
                    c["q"][k] = m * (1 - frais) / t["ask"]
                    c["cash"] -= m
                    c["frais"] += m * frais
                elif not dedans and c["q"].get(k):
                    m = c["q"].pop(k) * t["bid"]
                    c["cash"] += m * (1 - frais)
                    c["frais"] += m * frais
                else:
                    continue
                c["ordres"] += 1
                faits.append((ident, k, dedans))
        s["jour"] = jour
        for c in s["comptes"].values():
            c["courbe"] = (c["courbe"] + [[now, round(valeur(c, prix), 3)]])[-800:]
    return faits


def vue(e, prix):
    s = e.get("lent")
    if not s or any(f"{k}-EUR" not in prix for k in CRYPTOS):
        return None
    garder = 100 * (sum(prix[f"{k}-EUR"]["bid"] / s["depart"][k] for k in CRYPTOS) / len(CRYPTOS) - 1)
    return {"debut": s["debut"], "decide": bool(s["jour"]), "garder": garder,
            "comptes": [{"id": i, "nom": c["nom"], "gain": 100 * (valeur(c, prix) / DEPART - 1), "tient": sorted(c["q"]), "ordres": c["ordres"], "courbe": c["courbe"][-200:]} for i, c in s["comptes"].items()]}
