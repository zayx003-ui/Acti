"""Contrôle des prix avant usage. Une donnée douteuse n'est ni réparée ni devinée : elle bloque l'achat, avec sa raison."""
import strategie as S

HEURE = S.HEURE
SAUT = 0.35        # une heure qui bouge de plus de 35 % et revient aussitôt : prix suspect
ECART_PRIX = 0.10  # prix actuel à plus de 10 % de la dernière bougie : l'un des deux est faux, ou le marché s'emballe
AGE_PRIX = 180_000
MANQUE_48H, MANQUE_30J = 2, 0.02  # au-delà, les indicateurs ne sont plus fiables


def controler(b, cible, prix=None):
    """-> liste de raisons de ne pas acheter. Vide : les données sont utilisables."""
    if not b or b[-1][0] != cible:
        return ["Données périmées ou absentes"]
    r, t = [], {x[0] for x in b}
    manque = lambda h: sum(cible - k * HEURE not in t for k in range(h) if cible - k * HEURE >= b[0][0])
    if manque(48) > MANQUE_48H:
        r.append(f"Prix incomplets : {manque(48)} heures manquent sur les 48 dernières")
    elif manque(720) > MANQUE_30J * 720:
        r.append(f"Prix incomplets : {manque(720)} heures manquent sur 30 jours")
    if sum(not x[5] for x in b[-24:]) > 12:
        r.append("Presque aucun échange depuis 24 heures")
    for a, x, z in zip(b[-49:], b[-48:], b[-47:]):  # pic isolé : part et revient
        if abs(x[4] / a[4] - 1) > SAUT and abs(z[4] / a[4] - 1) < SAUT / 3:
            r.append("Pic de prix suspect dans les 48 dernières heures")
            break
    if prix and abs((prix["bid"] + prix["ask"]) / 2 / b[-1][4] - 1) > ECART_PRIX:
        r.append("Prix actuel trop éloigné de la dernière bougie")
    return r
