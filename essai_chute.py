"""Essai temporaire : ouvrir la grille sans attendre le vote, juste après une grosse chute.
Règle écrite AVANT le résultat. Départ possible : clôture au moins 30 % sous le plus haut des 60 derniers jours, vote à 0 ou 1 sur 3.
La grille s'ouvre le lendemain. Sortie par le bas : elle vend tout et attend le vote. Dès que le vote a dit oui une fois, il reprend la main. Durée : 100 jours.
Idée acceptable si, sur Bitcoin et Ether, la moyenne à 100 jours est positive dans les deux moitiés de l'histoire et si elle fait mieux que d'attendre dans les deux."""
import multiprocessing as mp, statistics as st, datetime as D
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import labo_grille as G
JOUR = G.JOUR
B, J, V = {}, {}, {}
R = {"calme": (.35, .04), "actif": (.20, .02), "1 %": (.20, .01)}


class Une(G.Grille):
    bloque = False

    def bougie(self, o, h, l, c):
        bas = self.niv and l < self.niv[0] * (1 - self.pas)
        self.bloque = bool(bas)
        super().bougie(o, h, l, c)
        if self.bloque:
            self.sortie, self.bloque = True, False

    def ouvrir(self, prix):
        if self.bloque:
            self.niv = None
            return
        super().ouvrir(prix)


def partie(a):
    c, s, r, attendre = a
    z, p = R[r]
    g = Une(z, p, "stop", G.DEMI_ECART.get(c, G.DEMI_AUTRES))
    g.sortie, libre, jour, bas, ouvert, sorti = False, not attendre, None, 1.0, 0, False
    for t, o, h, l, k in B[c][I0[c].get(s + 1, 10**9):]:
        j = t // JOUR
        if j > s + 100:
            break
        if j != jour:
            jour, oui = j, V[c].get(j - 1, 0) >= 2
            if oui:
                libre = False  # le vote reprend la main
            veut = oui or libre
            if veut and not g.niv:
                g.ouvrir(o)
            elif not veut and g.niv:
                g.fermer(o)
            ouvert += bool(g.niv)
        g.bougie(o, h, l, k)
        if g.sortie:
            g.sortie, libre, sorti = False, False, True
        bas = min(bas, g.valeur(k))
    return a, g.valeur(k) - 1, bas - 1, g.ordres, sorti


if __name__ == "__main__":
    C = ("BTC", "ETH", "LTC", "XRP", "BNB", "ADA", "LINK", "SOL")
    with ThreadPoolExecutor(4) as ex:
        B.update(zip(C, ex.map(G.telecharger, C)))
    I0 = {c: {} for c in C}
    T = []
    for c in C:
        for i, x in enumerate(B[c]):
            I0[c].setdefault(x[0] // JOUR, i)
        J[c] = G.journees(B[c]); V[c] = G.votes(J[c]); fin = J[c][-1][0] // JOUR
        cl = {x[0] // JOUR: x[4] for x in J[c]}
        for d in sorted(cl):
            w = [cl[q] for q in range(d - 59, d + 1) if q in cl]
            if d in V[c] and len(w) == 60 and cl[d] <= .7 * max(w) and V[c][d] < 2 and d + 100 <= fin and d % 3 == 0:
                T += [(c, d, r, at) for r in R for at in (False, True)]
    print({c: sum(x[0] == c for x in T) // 6 for c in C})
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as ex:
        res = {x[0]: x[1:] for x in ex.map(partie, T, chunksize=20)}
    date = lambda d: D.date.fromtimestamp(d * 86400)
    for nom, l in (("BTC", ("BTC",)), ("ETH", ("ETH",)), ("BTC+ETH", ("BTC", "ETH")), ("autres", C[2:])):
        for r in R:
            for per, f in (("tout", lambda d: True), ("avant 2022", lambda d: date(d).year < 2022), ("2022 et après", lambda d: date(d).year >= 2022)):
                k = [a for a in T if a[0] in l and a[2] == r and not a[3] and f(a[1])]
                if not k:
                    continue
                x, y = [res[a] for a in k], [res[(*a[:3], True)] for a in k]
                m = lambda q, i: 100 * st.fmean(z[i] for z in q)
                print(f"RES {nom} | {r} | {per} | {len(k)} départs | tout de suite : moyenne {m(x,0):+.1f} %, médiane {100*st.median(z[0] for z in x):+.1f} %, gagnants {100*sum(z[0]>0 for z in x)/len(x):.0f} %, pire {100*min(z[0] for z in x):+.0f} %, creux moyen {m(x,1):+.0f} %, pire creux {100*min(z[1] for z in x):+.0f} %, sortie par le bas {100*sum(z[3] for z in x)/len(x):.0f} %, ordres {st.fmean(z[2] for z in x):.0f} | attendre : moyenne {m(y,0):+.1f} %, pire {100*min(z[0] for z in y):+.0f} %, ordres {st.fmean(z[2] for z in y):.0f}")
    # épisodes séparés d'au moins 60 jours, un par un
    for c in ("BTC", "ETH"):
        avant = -999
        for a in [a for a in T if a[0] == c and a[2] == "actif" and not a[3]]:
            if a[1] - avant > 45:
                deb = a[1]
                ep = [b for b in T if b[0] == c and b[2] == "actif" and not b[3] and deb <= b[1] <= deb + 100]
                q = [res[b][0] for b in ep]; q2 = [res[(b[0], b[1], "calme", False)][0] for b in ep]; w = [res[(*b[:3], True)][0] for b in ep]
                print(f"EPI {c} {date(deb)} | {len(ep)} départs | actif {100*st.fmean(q):+.1f} % (de {100*min(q):+.0f} à {100*max(q):+.0f}) | calme {100*st.fmean(q2):+.1f} % | attendre {100*st.fmean(w):+.1f} %")
            avant = a[1]
