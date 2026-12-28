"""L'indicateur BUY / SELL (FVG + OTE) du propriétaire, joué sur Pepe avec de l'argent virtuel et un levier.

Rien ici ne connaît de clé ni de compte : ce module ne lit que des bougies publiques de Revolut X, et ne peut envoyer aucun ordre.
Mêmes règles que son indicateur TradingView, en 15 minutes :
1. le mouvement : plus haut et plus bas des 50 dernières bougies ; 2. l'OTE : 50 à 78,6 % de retour ; 3. un trou (FVG) qui touche l'OTE ;
4. la tendance d'une heure (moyenne exponentielle 50) dans le même sens ; 5. une bougie de la bonne couleur ; 6. un gain d'au moins 2 fois la perte.
Le signal est lu à la fin d'une bougie, et le trade part à l'ouverture de la suivante, frais et écart compris.
"""
PAS, HEURE, JOUR = 15 * 60_000, 3_600_000, 86_400_000
NB, PETIT, GRAND, GAIN_MIN, SLOTS = 50, .15, 3.0, 2.0, 6
HISTOIRE = 1500 * PAS        # assez pour que la moyenne d'une heure soit juste
LEVIERS, LEVIER = (2, 5, 10, 20), 5
MISE = .20                   # part du capital bloquée à chaque trade
FRAIS = .0009                # à l'ouverture et à la fermeture, sur toute la somme avec levier
FINANCEMENT = .0001 / (8 * HEURE)  # coût de garde d'une position avec levier : 0,01 % toutes les 8 heures
RESTE = .05                  # la position est coupée quand il ne reste que 5 % de la mise


def analyser(b):
    """Bougies de 15 min clôturées [t, o, h, l, c, …] -> une lecture par bougie : {sens, prix, stop, but, …}"""
    r, atr, tr, haut_, bas_ = [], None, [], [], []
    heures, e, tendance = [], None, {}
    for x in b:  # l'heure n'est connue qu'une fois finie
        k = x[0] // HEURE
        if heures and heures[-1][0] == k:
            heures[-1][1] = x[4]
        else:
            heures.append([k, x[4]])
    vals, avant = [], {}
    for k, c in heures:
        avant[k] = tendance.get("v", 0)
        vals.append(c)
        e = (sum(vals) / 50 if len(vals) == 50 else None) if e is None else e + 2 / 51 * (c - e)
        tendance["v"] = 0 if e is None else 1 if c > e else -1 if c < e else 0
    for i, (t, o, h, l, c) in enumerate(x[:5] for x in b):
        v = h - l if not i else max(h - l, abs(h - b[i - 1][4]), abs(l - b[i - 1][4]))
        tr.append(v)
        atr = sum(tr) / 14 if len(tr) == 14 else None if atr is None else atr + (v - atr) / 14
        haut_, bas_ = [None if f and l <= f[1] else f for f in haut_], [None if f and h >= f[0] else f for f in bas_]
        if atr and i > 1:
            if PETIT * atr < l - b[i - 2][2] < GRAND * atr:
                haut_ = [(l, b[i - 2][2], i), *haut_][:SLOTS]
            if PETIT * atr < b[i - 2][3] - h < GRAND * atr:
                bas_ = [(b[i - 2][3], h, i), *bas_][:SLOTS]
        x = {"t": t, "sens": 0, "signal": False}
        r.append(x)
        if i < NB or not atr:
            continue
        f = b[i - NB + 1:i + 1]
        hi, lo = max(z[2] for z in f), min(z[3] for z in f)
        dh, dl = next(j for j in range(NB) if b[i - j][2] == hi), next(j for j in range(NB) if b[i - j][3] == lo)
        if dh == dl:
            continue
        up, g = dl > dh, hi - lo
        zh, zb = (hi - .5 * g, hi - .786 * g) if up else (lo + .786 * g, lo + .5 * g)
        trou = next((z for z in (haut_ if up else bas_) if z and z[2] >= i - max(dh, dl) and z[0] > zb and z[1] < zh), None)
        x.update(sens=1 if up else -1, haut=zh, bas=zb, tendance=avant[t // HEURE], pourquoi="pas de trou dans la zone")
        if not trou:
            continue
        prix, stop, but = (min(trou[0], zh), zb - .25 * atr, hi) if up else (max(trou[1], zb), zh + .25 * atr, lo)
        x.update(prix=prix, stop=stop, but=but, ratio=abs(but - prix) / abs(prix - stop) if prix != stop else 0)
        if x["tendance"] != x["sens"]:
            x["pourquoi"] = "tendance contraire"
        elif x["ratio"] < GAIN_MIN:
            x["pourquoi"] = "gain trop petit"
        elif not (l <= prix if up else h >= prix):
            x["pourquoi"] = "le prix n'est pas dans le trou"
        elif not (c > o and c > stop if up else c < o and c < stop):
            x["pourquoi"] = "pas encore la bonne bougie"
        else:
            x.update(pourquoi="", signal=not r[i - 1].get("pret"), pret=True)
    return r


def neuf(somme, now, levier=LEVIER):
    return {"genre": "signaux", "somme": somme, "cash": somme, "levier": levier, "debut": now, "vu": now // PAS * PAS, "pos": None, "trades": [], "courbe": [[now, somme]], "etiquettes": [], "etat": ""}


def pnl(p, prix, t):
    """Gain ou perte d'une position si on la fermait maintenant. La perte s'arrête à la mise."""
    n = p["q"] * p["entree"]
    return max(-p["mise"], p["sens"] * p["q"] * (prix - p["entree"]) - FRAIS * p["q"] * prix - n * FINANCEMENT * max(0, t - p["t"]))


def ouvrir(e, sens, prix, stop, but, t):
    mise = e["cash"] * MISE
    n = mise * e["levier"]
    marge = mise * (1 - RESTE) / n
    p = {"sens": sens, "entree": prix, "stop": stop, "but": but, "mise": mise, "levier": e["levier"], "q": n / prix, "t": t, "coupe": prix * (1 - sens * marge)}
    e["cash"] -= n * FRAIS
    p["frais"] = n * FRAIS
    e["pos"] = p


def fermer(e, prix, t, raison):
    p, g = e["pos"], pnl(e["pos"], prix, t)
    e["cash"] += g
    e["trades"] = [*e["trades"], {"sens": p["sens"], "entree_prix": p["entree"], "sortie_prix": prix, "entree": p["t"], "sortie": t, "pnl": g - p["frais"], "levier": p["levier"], "raison": raison}][-300:]
    e["pos"] = None


def avancer(e, b, demi=0.0):
    """Rejoue les bougies finies depuis le dernier passage. `demi` : moitié de l'écart entre achat et vente."""
    lu = analyser(b)
    for i, x in enumerate(b):
        t, o, h, l = x[:4]
        if t < e["vu"]:
            continue
        a = lu[i - 1] if i else None
        if a and a["signal"] and not e["pos"] and e["cash"] > 1 and t - a["t"] == PAS:
            s = a["sens"]
            entree = o * (1 + s * demi)
            if s * (entree - a["stop"]) > 0 and s * (a["but"] - entree) > 0:  # le prix n'a pas déjà tout sauté
                ouvrir(e, s, entree, a["stop"], a["but"], t)
        p = e["pos"]
        if p:
            s = p["sens"]
            pire, mieux = (l, h) if s > 0 else (h, l)
            coupe = s * (p["coupe"] - p["stop"]) > 0  # le levier coupe avant le stop
            limite = p["coupe"] if coupe else p["stop"]
            if s * (pire * (1 - s * demi) - limite) <= 0:  # dans le doute, la perte passe en premier
                fermer(e, min(limite, o) if s > 0 else max(limite, o), t, "Coupé par le levier" if coupe else "Stop")
            elif s * (mieux * (1 - s * demi) - p["but"]) >= 0:
                fermer(e, p["but"], t, "But")
        if lu[i]["signal"]:
            e["etiquettes"] = [*e["etiquettes"], [t, lu[i]["sens"]]][-60:]
        e["vu"] = t + PAS
    if b:
        z, now = lu[-1], b[-1][0] + PAS
        e["etat"] = z.get("pourquoi", "pas assez de bougies") if not z["signal"] else ""
        e["courbe"] = [*e["courbe"], [now, valeur(e, b[-1][4], now)]][-600:]
    return lu


def valeur(e, prix, t):
    return e["cash"] + (pnl(e["pos"], prix, t) if e["pos"] and prix else 0)
