"""La Garde : elle a le dernier mot avant tout achat, simulé ou réel. Elle ne connaît pas les signaux et n'en crée jamais.

Elle ne sait que refuser. Les ventes, elles, ne passent pas par ici : on doit toujours pouvoir sortir.
"""
import strategie as S
from controle import AGE_PRIX

HEURE, JOUR = S.HEURE, S.JOUR
PLAFOND = 50.0        # € : le réel ne peut jamais engager plus, même par erreur de réglage
ECART_INDICE = 0.005  # le stop de Revolut X suit un prix indice : on exige qu'il soit proche
ECART_ACHAT = 0.30    # % : écart achat-vente au moment d'acheter
SANS_PREUVE = "Aucune règle prouvée au Labo"
PAUSE_INCIDENT = 6    # heures sans achat après un ordre qui s'est mal passé


def interdits(e, reglages, trades, now, reel=False):
    """Ce que l'état du compte interdit, quel que soit le signal."""
    r = []
    if not e["actif"]:
        r.append(e["raison"] or "Éteint")
    if reel and reglages.get("preuve"):  # choix de la personne : attendre qu'une règle réussisse les contrôles du Labo
        r.append(SANS_PREUVE)
    if e["position"] or e["intention"]:
        r.append("Une position est déjà ouverte")
    if sum(t["entree"] >= now - now % JOUR for t in trades) >= reglages["trades_jour"]:
        r.append("Nombre de trades du jour atteint")
    limite = reglages.get("perte_jour")
    if limite and sum(t["pnl"] for t in trades if t["sortie"] >= now - now % JOUR) <= -e["somme"] * limite / 100:
        r.append("Limite de perte du jour atteinte")
    if trades and trades[-1]["pnl"] < 0:
        n = next((i for i, t in enumerate(reversed(trades)) if t["pnl"] >= 0), len(trades))
        if now - trades[-1]["sortie"] < (24 if n >= 4 else 6) * HEURE:
            r.append(f"Repos après {n} perte{'s' if n > 1 else ''}")
    if e.get("incident") and now - e["incident"] < PAUSE_INCIDENT * HEURE:
        r.append("Pause de sécurité après un ordre qui s'est mal passé")
    return r


def refus(d, t, reel, now, vu=None):
    """Ce que le marché interdit à cet instant précis. `t` = prix actuel, `vu` = heure de lecture de ce prix."""
    if vu is not None and now - vu > AGE_PRIX:
        return "Prix trop vieux"
    milieu = (t["bid"] + t["ask"]) / 2
    if reel:
        if not t.get("indice"):
            return "Prix indice absent : le stop de Revolut X ne serait pas fiable"
        if abs(t["indice"] / milieu - 1) > ECART_INDICE:
            return "Prix Revolut X trop éloigné du marché mondial"
    if 100 * (t["ask"] - t["bid"]) / milieu > ECART_ACHAT:
        return "Écart achat-vente trop grand en ce moment"
    if t["ask"] > d["prix"] * (1 + 0.5 * d["indicateurs"]["atr_pct"] / 100):
        return "Le prix s'est déjà trop éloigné du signal"
    return None


def etat(e, reglages, trades, now, donnees_ok, donnees_total):
    """Pour l'écran Protections : [nom, valeur, limite, ok]. Des nombres, jamais une phrase inventée."""
    jour = [t for t in trades if t["entree"] >= now - now % JOUR]
    perdu = -min(0, sum(t["pnl"] for t in trades if t["sortie"] >= now - now % JOUR))
    limite = reglages.get("perte_jour")
    return {"trades": [len(jour), reglages["trades_jour"]], "perte_jour": [100 * perdu / e["somme"], limite],
            "position": bool(e["position"]), "stop": bool((e["position"] or {}).get("protection")),
            "incident": e.get("incident") if e.get("incident") and now - e["incident"] < PAUSE_INCIDENT * HEURE else None,
            "preuve": bool(reglages.get("preuve")), "donnees": [donnees_ok, donnees_total], "plafond": PLAFOND}
