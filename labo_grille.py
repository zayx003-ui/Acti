"""Le bot en grille (comme celui de KuCoin), testé sur plusieurs années de prix heure par heure. Aucun ordre, aucune clé.

python labo_grille.py RESULTATS.json   (ajoute la partie « grille » au fichier du Labo)
Méthode, écrite le 27/12/2026 AVANT le premier résultat :
1. Une zone de prix autour du prix du moment, coupée en étages. Moitié du capital investi au départ, moitié en ordres d'achat plus bas.
   Chaque étage achète à son prix et revend un étage plus haut. Ordres en attente : 0 % de frais chez Revolut X, mais le prix doit
   DÉPASSER l'étage de la moitié de l'écart achat-vente pour qu'on compte l'ordre comme servi, et un étage n'agit qu'une fois par heure.
2. Le prix sort par le haut : tout est vendu, une nouvelle grille repart du prix du moment.
   Il sort par le bas : on garde et on attend, ou on vend tout et on repart (deux variantes). Ces ventes-là paient les frais immédiats.
3. Trois façons de l'allumer : toujours, seulement si le vote de trois moyennes dit oui (2 sur 3 au moins), ou seulement s'il hésite (1 ou 2 sur 3).
4. Le réglage est choisi sur les 60 premiers pour cent de la période, puis jugé sur la fin, puis essayé sur des cryptos jamais vues.
Une grille n'a d'intérêt que si elle fait mieux que le vote tout seul : c'est le quatrième contrôle.
"""
import json
import statistics as st
import sys
import time
import urllib.request
from datetime import datetime, timezone

import labo_idees as I

HEURE, JOUR = I.HEURE, I.JOUR
DUO, AILLEURS = ("BTC", "ETH"), ("XRP", "LTC", "ADA", "BNB", "LINK", "DOGE", "SOL")
# Ajout du 27/12/2026, demandé par le propriétaire : d'autres cryptos pour la grille, au choix. Règle écrite AVANT le résultat :
# vendue en euros sur Revolut X, pas une crypto-blague, au moins trois ans de prix ; la grille du bot, sans rien régler pour elle, a gagné
# sur le début ET sur la fin de son histoire, avec une pire baisse sous 50 %. Les choisir après coup embellit forcément leur passé.
CANDIDATES = ("XRP", "LTC", "ADA", "BNB", "LINK", "SOL", "TRX", "XLM", "BCH", "DOT", "AVAX", "ATOM", "ETC", "HBAR", "UNI", "AAVE", "NEAR", "ALGO")
BAISSE_MAX, FOLLE = 50, "PEPE"  # PEPE : seulement pour l'essai en argent virtuel
DEMI_ECART = {"BTC": 0.0005, "ETH": 0.0006}  # moitié de l'écart mesuré sur Revolut X
DEMI_AUTRES, FRAIS = 0.0009, 0.0009  # 0,09 % : ordre immédiat (départ, stop, arrêt)
GLISSE = 0.0005
ZONES, PAS, BAS, FILTRES = (0.10, 0.20, 0.35), (0.01, 0.02, 0.04), ("garde", "stop"), ("toujours", "hausse", "hesite")
NOMS = {"toujours": "toujours allumée", "hausse": "allumée si le vote dit oui", "hesite": "allumée si le vote hésite", "garde": "on attend en bas", "stop": "on vend en bas"}
CHAUFFE, PART_REGLAGE = 220, 0.6
CRITERES = [("gain", "Gagne sur les deux périodes, frais compris"), ("baisse", "Pire baisse au moins deux fois plus petite qu'en gardant"),
            ("regulier", "Meilleur gain pour le risque pris qu'en gardant"), ("vote", "Meilleur gain pour le risque pris que le vote seul")]


def telecharger(c, attendre=time.sleep):
    b, debut = {}, 0
    while True:
        with urllib.request.urlopen(f"{I.SOURCE}?symbol={c}USDT&interval=1h&limit=1000&startTime={debut}", timeout=30) as r:
            l = json.load(r)
        for x in l:
            b[int(x[0])] = [int(x[0]), *map(float, x[1:5])]
        if len(l) < 1000:
            break
        debut = int(l[-1][0]) + HEURE
        attendre(.12)
    fin = int(time.time() * 1000)
    return [b[t] for t in sorted(b) if t + HEURE <= fin]


def journees(b):
    """Bougies d'une heure -> bougies d'un jour, dans le même calendrier que le vote."""
    r = {}
    for t, o, h, l, c in b:
        j = r.setdefault(t // JOUR, [t // JOUR * JOUR, o, h, l, c])
        j[2], j[3], j[4] = max(j[2], h), min(j[3], l), c
    return [r[k] for k in sorted(r)]


def votes(jours):
    """Nombre de moyennes qui disent oui (0 à 3) à la clôture de chaque jour. {numéro du jour : votes}"""
    t, d = I.aligner({"X": jours}, JOUR)
    return {x // JOUR: round(3 * w) for x, w in zip(t, I.poids("vote", t, d)["X"])}


class Grille:
    """Une crypto. L'argent commence à 1."""

    def __init__(self, zone, pas, bas, demi):
        self.zone, self.pas, self.bas, self.demi = zone, pas, bas, demi
        self.cash, self.q, self.ordres, self.ventes_grille, self.niv = 1.0, 0.0, 0, 0.0, None

    def valeur(self, prix):
        return self.cash + self.q * prix

    def ouvrir(self, prix):
        n = max(1, round(self.zone / self.pas))  # n étages au-dessus, n en dessous
        self.niv = [prix * (1 + self.pas) ** k for k in range(-n, n + 1)]
        self.mise = self.cash / (2 * n)
        achat = prix * (1 + self.demi + GLISSE)
        # étage k : achète à niv[k], revend à niv[k + 1]. Ceux du haut commencent déjà remplis, achetés au prix du marché.
        self.plein = [self.mise * (1 - FRAIS) / achat if k >= n else 0.0 for k in range(2 * n)]
        self.q = sum(self.plein)
        self.cash -= self.mise * n
        self.prix_achat = [achat / (1 - FRAIS) if k >= n else 0.0 for k in range(2 * n)]
        self.i, self.ordres = n, self.ordres + 1  # self.i : premier étage plein ou à remplir autour du prix

    def fermer(self, prix):
        """Vente immédiate de tout ce qu'on tient, au prix du marché."""
        if self.niv and self.q:
            self.cash += self.q * prix * (1 - self.demi - GLISSE) * (1 - FRAIS)
            self.ordres += 1
        self.q, self.niv = 0.0, None

    def bougie(self, o, h, l, c):
        """Une heure de marché. Le prix passe d'abord par l'extrême le plus défavorable : plus haut puis plus bas si l'heure finit en baisse."""
        if not self.niv:
            return
        faits = set()
        for haut in ((False, True) if c >= o else (True, False)):
            for k in range(len(self.plein)):
                if k in faits:
                    continue
                if haut and self.plein[k] and h > self.niv[k + 1] * (1 + self.demi):
                    v = self.plein[k] * self.niv[k + 1]
                    self.cash += v
                    self.ventes_grille += v - self.plein[k] * self.prix_achat[k]
                    self.q -= self.plein[k]
                    self.plein[k] = 0.0
                elif not haut and not self.plein[k] and l < self.niv[k] * (1 - self.demi):
                    self.plein[k], self.prix_achat[k] = self.mise / self.niv[k], self.niv[k]
                    self.cash -= self.mise
                    self.q += self.plein[k]
                else:
                    continue
                self.ordres += 1
                faits.add(k)
        if not any(self.plein) and h > self.niv[-1]:  # sortie par le haut : tout est vendu
            self.q = 0.0
            self.ouvrir(c)
        elif self.bas == "stop" and l < self.niv[0] * (1 - self.pas):
            self.fermer(min(o, self.niv[0] * (1 - self.pas)))
            self.ouvrir(c)


def rejouer(b, v, zone, pas, bas, filtre, demi, debut, agenda=None):
    """-> {jour: valeur à la clôture}, nombre d'ordres, gains affichés par la grille. Le vote du jour j ne sert qu'à partir de j + 1.
    `agenda`, s'il est donné, reçoit les jours où au moins un ordre a été servi."""
    g, r, jour = Grille(zone, pas, bas, demi), {}, None
    for t, o, h, l, c in b:
        j = t // JOUR
        if j < debut:
            continue
        if j != jour:
            jour, n = j, v.get(j - 1, 0)
            oui = filtre == "toujours" or (n >= 2 if filtre == "hausse" else n in (1, 2))
            if oui and not g.niv:
                g.ouvrir(o)
            elif not oui and g.niv:
                g.fermer(o)
        avant = g.ordres
        g.bougie(o, h, l, c)
        if agenda is not None and g.ordres > avant:
            agenda.add(j)
        r[j] = g.valeur(c)
    return r, g.ordres, g.ventes_grille


def rythme(marches, vote, l, js):
    """À quoi ressemble l'attente : part du temps où au moins une grille est ouverte, plus longue pause sans aucun ordre, ordres par mois ouvert."""
    agenda = set()
    for c in DUO:
        rejouer(marches[c], vote[c], l["zone"] / 100, l["pas"] / 100, l["bas"], l["filtre"], DEMI_ECART.get(c, DEMI_AUTRES), js[0], agenda)
    ouverts = [j for j in js if any(vote[c].get(j - 1, 0) >= 2 for c in DUO)]
    jours = [js[0], *sorted(j for j in agenda if js[0] <= j <= js[-1]), js[-1]]
    pause, fin = max((b - a, b) for a, b in zip(jours, jours[1:]))
    return {"ouvert": 100 * len(ouverts) / len(js), "actifs": 100 * (len(jours) - 2) / len(js), "pause": pause, "pause_debut": (fin - pause) * JOUR, "pause_fin": fin * JOUR}


def candidates(marches, jours, vote, l, js, coupe, ecarts=None):
    """La grille du bot sur d'autres cryptos, avec l'écart achat-vente mesuré sur Revolut X, puis le panier entier comparé à Bitcoin et Ether seuls."""
    demi = lambda c: DEMI_ECART.get(c) or max(DEMI_AUTRES, (ecarts or {}).get(c, 0) / 200)
    une = lambda c, debut, filtre=l["filtre"]: rejouer(marches[c], vote[c], l["zone"] / 100, l["pas"] / 100, l["bas"], filtre, demi(c), debut)[0]
    r, courbes = [], {c: une(c, js[0]) for c in DUO}
    for c in (*CANDIDATES, FOLLE):
        if c not in marches or len(jours[c]) < (1000 if c != FOLLE else 500):
            continue
        j2 = [b[0] // JOUR for b in jours[c]][CHAUFFE:]
        v, k = une(c, j2[0]), int(len(j2) * PART_REGLAGE)
        rv = quotidien([v], j2)
        a, z, tout = (I.mesures(x, 365) for x in (rv[:k], rv[k:], rv))
        x = {"c": c, "debut": a["rendement"], "fin": z["rendement"], "baisse": max(a["baisse"], z["baisse"], tout["baisse"]), "depuis": j2[0] * JOUR, "jours": len(j2)}
        if c == FOLLE:  # l'essai en argent virtuel joue tout le temps, sans le vote
            t = I.mesures(quotidien([une(c, j2[0], "toujours")], j2), 365)
            x["toujours"], x["toujours_baisse"] = t["rendement"], t["baisse"]
            print(f"::notice::{c} sans le vote : {t['rendement']:+.0f} %, pire baisse {t['baisse']:.0f} %")
        x["ok"] = c != FOLLE and x["debut"] > 0 and x["fin"] > 0 and x["baisse"] < BAISSE_MAX
        r.append(x)
        print(f"::notice::{c} : début {x['debut']:+.0f} %, fin {x['fin']:+.0f} %, pire baisse {x['baisse']:.0f} %, {x['jours']} jours{', proposée' if x['ok'] else ''}")
        if x["ok"]:
            courbes[c] = {**{j: 1.0 for j in js if j < j2[0]}, **v}  # avant sa naissance, sa part reste en euros
    paniers = []
    for nom, l2 in (("Bitcoin et Ether", DUO), ("Avec les cryptos proposées", tuple(courbes))):
        x = quotidien([courbes[c] for c in l2], js)
        a, z = I.mesures(x[:coupe], 365), I.mesures(x[coupe:], 365)
        paniers.append({"nom": nom, "cryptos": list(l2), "debut": a["rendement"], "debut_baisse": a["baisse"], "fin": z["rendement"], "fin_baisse": z["baisse"], "ratio": [a["ratio"], z["ratio"]]})
        print(f"::notice::Panier « {nom} » ({', '.join(l2)}) : début {a['rendement']:+.0f} % (baisse {a['baisse']:.0f} %, ratio {a['ratio']:.2f}), fin {z['rendement']:+.0f} % (baisse {z['baisse']:.0f} %, ratio {z['ratio']:.2f})")
    return {"cryptos": r, "paniers": paniers, "baisse_max": BAISSE_MAX}


def quotidien(courbes, js):
    """Moyenne des cryptos, jour après jour."""
    r = []
    for a, z in zip(js, js[1:]):
        r.append(st.fmean(c[z] / c[a] - 1 if a in c and z in c else 0.0 for c in courbes))
    return r


def etudier(marches, ecarts=None):
    jours = {c: journees(b) for c, b in marches.items()}
    vote = {c: votes(j) for c, j in jours.items()}
    t, d = I.aligner({c: jours[c] for c in DUO}, JOUR)
    n = len(t)
    a, coupe, z = CHAUFFE, CHAUFFE + int((n - CHAUFFE) * PART_REGLAGE), n - 1
    js, rv = [x // JOUR for x in t], I.rendements(d)
    parties = (("reglage", a, coupe), ("verification", coupe, z), ("tout", a, z))
    rg, _ = I.jouer(I.garder(d), rv, a, z, 0)
    rw, _ = I.jouer(I.poids("vote", t, d), rv, a, z)
    mes = lambda r: {p: I.mesures(r[x - a:y - a], 365) for p, x, y in parties}
    garder, seul = mes(rg), mes(rw)
    essais = []
    for filtre in FILTRES:
        for bas in BAS:
            for zone in ZONES:
                for pas in PAS:
                    x = [rejouer(marches[c], vote[c], zone, pas, bas, filtre, DEMI_ECART.get(c, DEMI_AUTRES), js[a]) for c in DUO]
                    r = quotidien([y[0] for y in x], js[a:z + 1])
                    p = mes(r)
                    essais.append({"filtre": filtre, "bas": bas, "zone": 100 * zone, "pas": 100 * pas, "periodes": p, "ordres": sum(y[1] for y in x), "affiche": 100 * st.fmean(y[2] for y in x),
                                   "nom": f"Zone de ± {100 * zone:.0f} %, étages de {100 * pas:.0f} %, {NOMS[bas]}", "r": r,
                                   "mini": round(0.10 * 2 * max(1, round(zone / pas)) * len(DUO), 2)})  # 0,10 € par étage au moins
    lignes = []
    for filtre in FILTRES:  # le meilleur réglage de chaque famille, choisi sur le début seulement
        x = max((e for e in essais if e["filtre"] == filtre), key=lambda e: e["periodes"]["reglage"]["ratio"])
        p, q = x["periodes"]["reglage"], x["periodes"]["verification"]
        ans = {}
        for k, y in zip(js[a:z], x["r"]):
            ans.setdefault(datetime.fromtimestamp(k * JOUR / 1000, timezone.utc).year, []).append(y)
        l = {**{k: v for k, v in x.items() if k != "r"}, "id": filtre, "titre": f"Grille {NOMS[filtre]}", "annees": {k: I.mesures(v, 365)["rendement"] for k, v in ans.items()},
             "criteres": {"gain": p["rendement"] > 0 and q["rendement"] > 0, "baisse": q["baisse"] <= garder["verification"]["baisse"] / 2,
                          "regulier": p["ratio"] > garder["reglage"]["ratio"] and q["ratio"] > garder["verification"]["ratio"],
                          "vote": p["ratio"] > seul["reglage"]["ratio"] and q["ratio"] > seul["verification"]["ratio"]}}
        l["reussi"], l["par_mois"] = all(l["criteres"].values()), x["ordres"] / ((z - a) / 365 * 12)
        l["famille"] = [sum(e["periodes"]["verification"]["rendement"] > 0 for e in essais if e["filtre"] == filtre), sum(e["filtre"] == filtre for e in essais),
                        sum(e["periodes"]["verification"]["ratio"] > seul["verification"]["ratio"] for e in essais if e["filtre"] == filtre)]
        if filtre == "hausse":
            l["rythme"] = m = rythme(marches, vote, l, js[a:z + 1])
            print(f"::notice::Rythme : au moins une grille ouverte {m['ouvert']:.0f} % du temps, au moins un ordre {m['actifs']:.0f} % des jours, plus longue pause {m['pause']} jours")
        lignes.append(l)
        print(f"::notice::{l['titre']} ({x['nom']}) : début {p['rendement']:+.0f} % (baisse {p['baisse']:.0f} %), fin {q['rendement']:+.0f} % (baisse {q['baisse']:.0f} %), ratio {p['ratio']:.2f} puis {q['ratio']:.2f}, "
              f"{l['par_mois']:.0f} ordres par mois, contrôles {sum(l['criteres'].values())}/4. Gains de grille affichés {x['affiche']:+.0f} %, vrai résultat {x['periodes']['tout']['rendement']:+.0f} %. "
              f"Famille à la fin : {l['famille'][0]}/{l['famille'][1]} gagnent, {l['famille'][2]} battent le vote. Par an : " + ", ".join(f"{k} {v:+.0f} %" for k, v in l["annees"].items()))
    for nom, m in (("Garder", garder), ("Vote seul", seul)):
        print(f"::notice::{nom} : début {m['reglage']['rendement']:+.0f} % (baisse {m['reglage']['baisse']:.0f} %, ratio {m['reglage']['ratio']:.2f}), fin {m['verification']['rendement']:+.0f} % (baisse {m['verification']['baisse']:.0f} %, ratio {m['verification']['ratio']:.2f})")
    ailleurs, choix = [], max(lignes, key=lambda l: l["periodes"]["reglage"]["ratio"])
    for c in AILLEURS:
        if c not in marches or len(jours[c]) < 800:
            continue
        t2, d2 = I.aligner({c: jours[c]}, JOUR)
        j2, m2 = [x // JOUR for x in t2], len(t2) - 1
        v, _, _ = rejouer(marches[c], vote[c], choix["zone"] / 100, choix["pas"] / 100, choix["bas"], choix["filtre"], DEMI_AUTRES, j2[CHAUFFE])
        x = I.mesures(quotidien([v], j2[CHAUFFE:]), 365)
        g = I.mesures(I.jouer(I.garder(d2), I.rendements(d2), CHAUFFE, m2, 0)[0], 365)
        w = I.mesures(I.jouer(I.poids("vote", t2, d2), I.rendements(d2), CHAUFFE, m2)[0], 365)
        ailleurs.append({"c": c, "rendement": x["rendement"], "baisse": x["baisse"], "garder": g["rendement"], "garder_baisse": g["baisse"], "vote": w["rendement"], "vote_baisse": w["baisse"], "bat_vote": x["ratio"] > w["ratio"]})
    if ailleurs:
        print(f"::notice::{choix['titre']}, sur des cryptos jamais vues : " + ", ".join(f"{x['c']} {x['rendement']:+.0f} % (vote {x['vote']:+.0f} %, garder {x['garder']:+.0f} %)" for x in ailleurs))
    choisie = next(l for l in lignes if l["id"] == "hausse")
    return {"candidates": candidates(marches, jours, vote, choisie, js[a:z + 1], coupe - a, ecarts), "lignes": lignes, "garder": garder, "vote": seul, "criteres": CRITERES, "ailleurs": ailleurs, "choix": choix["id"], "essais": len(essais),
            "debut": t[a], "coupe": t[coupe], "fin": t[-1], "source": "Binance, prix en dollars"}


def main(fichier, marches=None):
    t0 = time.time()
    marches = marches or {c: telecharger(c) for c in dict.fromkeys((*DUO, *AILLEURS, *CANDIDATES, FOLLE))}
    print({c: len(b) for c, b in marches.items()}, f"{time.time() - t0:.0f} s")
    try:
        with open(fichier) as f:
            tout = json.load(f)
    except (OSError, ValueError):
        tout = {}
    ecarts = {p.split("-")[0]: x.get("ecart") or 0 for p, x in (tout.get("donnees") or {}).items()}  # en %, mesurés sur Revolut X par le Labo
    tout["grille"] = {"t": int(time.time() * 1000), **etudier(marches, ecarts)}
    with open(fichier, "w") as f:
        json.dump(tout, f, ensure_ascii=False)
    print(f"Terminé en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1])
