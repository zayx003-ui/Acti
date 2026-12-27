import statistics as st
import labo_grille as G
JOUR = G.JOUR
C = ("BTC", "ETH")


class Une(G.Grille):
    bloque = sortie = False

    def bougie(self, o, h, l, c):
        self.bloque = bool(self.niv and l < self.niv[0] * (1 - self.pas))
        super().bougie(o, h, l, c)
        if self.bloque:
            self.sortie, self.bloque = True, False

    def ouvrir(self, prix):
        if self.bloque:
            self.niv = None
            return
        super().ouvrir(prix)


B = {c: G.telecharger(c) for c in C}; J = {c: G.journees(B[c]) for c in C}; V = {c: G.votes(J[c]) for c in C}
CL = {c: {x[0] // JOUR: x[4] for x in J[c]} for c in C}
I0 = {c: {} for c in C}
for c in C:
    for i, x in enumerate(B[c]):
        I0[c].setdefault(x[0] // JOUR, i)
chute = lambda c, d: 1 - CL[c][d] / max(CL[c].get(q, 0) for q in range(d - 59, d + 1))


def suite(c, s):
    g, libre, jour, r = Une(.35, .04, "stop", G.DEMI_ECART[c]), True, None, {}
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
        g.bougie(o, h, l, k)
        if g.sortie:
            g.sortie = libre = False
        r[j] = (g.valeur(k), bool(g.niv))
    return r


fin = J["BTC"][-1][0] // JOUR
S = [d for d in sorted(CL["ETH"]) if d in V["ETH"] and d in V["BTC"] and d + 100 <= fin and all(chute(c, d) >= .30 and V[c][d] < 2 for c in C) and d % 2 == 0]
tous, finaux = [], []
for s in S:
    a = {c: suite(c, s) for c in C}; v = 1.0
    js = sorted(a["BTC"])
    for j in js:
        w = st.fmean(a[c][j][0] for c in C)
        if any(a[c][j][1] for c in C) or j == js[0]:
            tous.append(w - v)
        v = w
    finaux.append(v - 1)
q = lambda l, p: sorted(l)[min(len(l) - 1, int(p * len(l)))]
print("RES departs", len(S), "jours", len(tous))
print("RES jour en % de la somme de depart:", {p: round(100 * q(tous, p), 2) for p in (0, .01, .05, .1, .25, .5, .75, .9, .95, .99, .9999)}, "moyenne", round(100 * st.fmean(tous), 3), "positifs", round(100 * sum(x > 0 for x in tous) / len(tous)))
print("RES 100 jours:", {p: round(100 * q(finaux, p), 1) for p in (0, .1, .25, .5, .75, .9, .9999)}, "moyenne", round(100 * st.fmean(finaux), 1), "gagnants", round(100 * sum(x > 0 for x in finaux) / len(finaux)))
