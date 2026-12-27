"""Essai temporaire : combien de temps avant le prochain ordre de la grille ? Aucune direction, seulement une durée.
Règle écrite AVANT le résultat : réglée sur la première moitié, l'estimation est gardée si, sur la seconde, « 1 chance sur 2 » arrive entre 45 et 55 % des fois
et « 8 chances sur 10 » entre 75 et 85 %, et si, coupé en trois (marché calme, moyen, agité) et selon la distance (proche, loin), « 1 chance sur 2 » reste entre 38 et 62 %."""
import math, random, statistics as st
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import labo_grille as G
B, S = {}, {}


def survie(tau, x):
    """Chance de n'avoir touché aucun bord : bande de largeur 1, départ en x, temps réduit tau = sigma² t / L²."""
    return sum(4 / math.pi / n * math.sin(n * math.pi * x) * math.exp(-n * n * math.pi ** 2 * tau / 2) for n in range(1, 40, 2)) if tau > 0 else 1


def quantile(p, x):
    a, b = 0.0, 5.0
    for _ in range(40):
        m = (a + b) / 2
        a, b = (m, b) if survie(m, x) > 1 - p else (a, m)
    return (a + b) / 2


def tirer(a):
    c, graine, n = a
    b, r, out = B[c], random.Random(graine), []
    for _ in range(n):
        i = r.randrange(1500, len(b) - 24 * 120)
        p = b[i][4]
        L, x = math.log(1.04) * 2, r.uniform(.06, .94)
        if r.random() < .25:
            L = math.log(1.04) * r.choice((1, 3))  # juste après une vente, avant le passage du bot, ou plusieurs étages d'un coup
        haut, bas = p * math.exp(L * (1 - x)), p * math.exp(-L * x)
        t = next((j - i for j in range(i + 1, min(len(b), i + 24 * 119)) if b[j][2] >= haut or b[j][3] <= bas), 24 * 119)
        out.append((c, i, i / len(b), t, L, x, *(S[c][w][i] for w in (24, 72, 168, 720))))
    return out


if __name__ == "__main__":
    for c in ("BTC", "ETH", "ADA", "LINK"):
        B[c] = G.telecharger(c)
        r = [0.0] + [math.log(b[4] / a[4]) for a, b in zip(B[c], B[c][1:])]
        cum = [0.0]
        for v in r:
            cum.append(cum[-1] + v * v)
        S[c] = {w: [0.0] * w + [math.sqrt((cum[i + 1] - cum[i + 1 - w]) / w) for i in range(w, len(r))] for w in (24, 72, 168, 720)}
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as ex:
        D = [z for l in ex.map(tirer, [(c, g, 1500) for c in B for g in range(8)]) for z in l]
    MOD = {"24 h": lambda z: z[6], "3 j": lambda z: z[7], "7 j": lambda z: z[8], "30 j": lambda z: z[9], "7 j et 30 j": lambda z: math.sqrt((z[8] ** 2 + z[9] ** 2) / 2), "3 j et 30 j": lambda z: math.sqrt((z[7] ** 2 + z[9] ** 2) / 2)}
    Q = {(p, round(k / 50, 2)): quantile(p, max(.01, min(.99, k / 50))) for p in (.5, .8) for k in range(51)}
    q = lambda p, x: Q[p, round(round(x * 50) / 50, 2)]
    A, Z = [z for z in D if z[2] < .5], [z for z in D if z[2] >= .5]
    dans = lambda l, s, f, p: 100 * sum(z[3] <= max(1, f * q(p, z[5]) * z[4] ** 2 / s(z) ** 2) for z in l) / len(l)
    for nom, s in MOD.items():
        best = {}
        for p in (.5, .8):
            a, b = .2, 6.0
            for _ in range(26):
                m = (a + b) / 2
                a, b = (m, b) if dans(A, s, m, p) < 100 * p else (a, m)
            best[p] = (a + b) / 2
        v = sorted(s(z) for z in Z); t1, t2 = v[len(v) // 3], v[2 * len(v) // 3]
        d = lambda z: min(z[5], 1 - z[5]) * z[4]
        part = {"calme": lambda z: s(z) < t1, "moyen": lambda z: t1 <= s(z) < t2, "agité": lambda z: s(z) >= t2, "proche": lambda z: d(z) < .012, "loin": lambda z: d(z) >= .03, **{c: (lambda z, c=c: z[0] == c) for c in B}}
        print(f"RES {nom} | facteurs {best[.5]:.2f} et {best[.8]:.2f} | seconde moitié : 1 sur 2 -> {dans(Z, s, best[.5], .5):.0f} %, 8 sur 10 -> {dans(Z, s, best[.8], .8):.0f} % | 1 sur 2 par groupe : " + ", ".join(f"{k} {dans([z for z in Z if f(z)], s, best[.5], .5):.0f}" for k, f in part.items()) + " | 8 sur 10 : " + ", ".join(f"{k} {dans([z for z in Z if f(z)], s, best[.8], .8):.0f}" for k, f in part.items()))
    print("RES durée réelle, départ au milieu :", {p: sorted(z[3] for z in Z if .4 < z[5] < .6 and z[4] > .07 and z[4] < .09)[int(p * sum(.4 < z[5] < .6 and .07 < z[4] < .09 for z in Z))] for p in (.1, .25, .5, .8, .9)}, "heures")
