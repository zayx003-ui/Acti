"""La Garde : elle a le dernier mot avant d'ouvrir une grille. Elle ne sait que refuser.

Les ventes ne passent pas par ici : on doit toujours pouvoir sortir.
"""
from controle import AGE_PRIX

PLAFOND = 50.0        # € : le réel ne peut jamais engager plus, même par erreur de réglage
ECART_INDICE = 0.005  # prix Revolut X et prix mondial doivent être proches
ECART_ACHAT = 0.30    # % : écart achat-vente au moment d'acheter


def refus(t, now, vu=None):
    """Ce que le marché interdit à cet instant précis. `t` = prix actuel, `vu` = heure de lecture de ce prix."""
    if vu is not None and now - vu > AGE_PRIX:
        return "Prix trop vieux"
    milieu = (t["bid"] + t["ask"]) / 2
    if not t.get("indice"):
        return "Prix mondial absent"
    if abs(t["indice"] / milieu - 1) > ECART_INDICE:
        return "Prix Revolut X trop éloigné du marché mondial"
    if 100 * (t["ask"] - t["bid"]) / milieu > ECART_ACHAT:
        return "Écart achat-vente trop grand en ce moment"
    return None
