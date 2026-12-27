import multiprocessing as mp, statistics as st, datetime as D
from concurrent.futures import ProcessPoolExecutor
import labo_grille as G
JOUR = G.JOUR
C = ("BTC", "ETH")
B, J, V, CL, I0 = {}, {}, {}, {}, {}


def suite(a):
    """Grille calme lancée le lendemain de s. Coupe tout si le prix passe sous `stop` % du départ, puis attend le vote. Sert au seuil, au prix du seuil (ou à l'ouverture si elle est plus basse)."""
    c, s, stop = a
    g, libre, jour, r, base, coupe = G.Grille(.35, .04, "garde", G.DEMI_ECART[c]), True, None, {}, None, False
    for t, o, h, l, k in B[c][I0[c][s + 1]:]:
        j = t // JOUR
        if j > s + 100:
            break
        if j != jour:
            jour, oui = j, V[c].get(j - 1, 0) >= 2
            libre = libre and not oui
            if (oui or libre) and not g.niv:
                g.ouvrir(o)
            elif not (oui or libre) and g.niv:
                g.fermer(o)
        if g.niv:
            haut = g.niv[-1]
            base = g.niv[len(g.niv) // 2]
            if stop < 100 and l < base * (1 - stop / 100):
                # la baisse remplit d'abord les étages au-dessus du seuil
                g.bougie(o, h, max(l, base * (1 - stop / 100)), max(l, base * (1 - stop / 100)))
                if g.niv:
                    g.fermer(min(o, base * (1 - stop / 100)))
                libre, coupe = False, True
            else:
                g.bougie(o, h, l, k)
        r[j] = g.valeur(k)
    return a, r, coupe


if __name__ == "__main__":
    for c in C:
        B[c] = G.telecharger(c); J[c] = G.journees(B[c]); V[c] = G.votes(J[c]); CL[c] = {x[0] // JOUR: x[4] for x in J[c]}; I0[c] = {}
        for i, x in enumerate(B[c]):
            I0[c].setdefault(x[0] // JOUR, i)
    chute = lambda c, d: 1 - CL[c][d] / max(CL[c].get(q, 0) for q in range(d - 59, d + 1))
    fin = J["BTC"][-1][0] // JOUR
    S = [d for d in sorted(CL["ETH"]) if d in V["ETH"] and d in V["BTC"] and d + 100 <= fin and all(chute(c, d) >= .30 and V[c][d] < 2 for c in C) and d % 2 == 0]
    an = lambda d: D.date.fromtimestamp(d * 86400).year
    STOPS = (8, 12, 16, 20, 25, 30, 33, 40, 50, 100)
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as ex:
        R = {a: (r, k) for a, r, k in ex.map(suite, [(c, s, x) for c in C for s in S for x in STOPS], chunksize=20)}
    print("RES departs", len(S), {y: sum(an(s) == y for s in S) for y in sorted({an(s) for s in S})})
    q = lambda l, p: sorted(l)[min(len(l) - 1, int(p * len(l)))]
    for x in STOPS:
        f, bas, co = [], [], []
        for s in S:
            v = [R[c, s, x][0] for c in C]
            w = [st.fmean(z[j] for z in v) for j in sorted(v[0])]
            f.append(w[-1] - 1); bas.append(min(w) - 1); co += [R[c, s, x][1] for c in C]
        a, b = [y for y, s in zip(f, S) if an(s) < 2022], [y for y, s in zip(f, S) if an(s) >= 2022]
        print(f"RES stop {x:3d} % | moyenne {100*st.fmean(f):+5.1f} % (avant 2022 {100*st.fmean(a):+5.1f}, depuis {100*st.fmean(b):+5.1f}) | gagnants {100*sum(y>0 for y in f)/len(f):3.0f} % | 1 cas sur 10 : {100*q(f,.1):+5.1f} % | pire fin {100*min(f):+5.1f} % | pire creux {100*min(bas):+5.1f} % | coupe a perte {100*sum(co)/len(co):3.0f} %")
