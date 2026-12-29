import json, statistics as st, time, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
import labo_idees as I, scalp
Z, Q = ZoneInfo("Europe/Paris"), 15 * 60_000
DEMI = {"SOL": .0003, "XRP": .0004, "BNB": .0005, "LTC": .0010}; F = .0009
def lire(c, ans=3):
    b, fin = {}, int(time.time() * 1000) // Q * Q; d = fin - ans * 365 * 96 * Q
    while d < fin:
        for k in range(5):
            try:
                l = json.load(urllib.request.urlopen(f"{I.SOURCE}?symbol={c}USDT&interval=15m&limit=1000&startTime={d}", timeout=30)); break
            except Exception: time.sleep(3)
        for x in l: b[int(x[0])] = [int(x[0]), *map(float, x[1:5])]
        if not l: break
        d = int(l[-1][0]) + Q; time.sleep(.05)
    return [b[t] for t in sorted(b) if t < fin]
def trades(b, demi):
    s, r, p = scalp.supertrend(b), [], None
    for i in range(12, len(b)):
        t, o, h, l, c = b[i]; av, av2 = s[i - 1], s[i - 2]
        if p:
            if av[0] < 0: r.append((t, o * (1 - demi) * (1 - F) / p[1] - 1, "sell")); p = None
            else:
                stop = max(p[2], av[1]); p = (p[0], p[1], stop)
                if l <= stop: r.append((t, min(o, stop) * (1 - demi) * (1 - F) / p[1] - 1, "stop")); p = None
        if not p and av[0] > 0 and av2[0] < 0 and av[1] < o * .999: p = (t, o * (1 + demi) / (1 - F), av[1]); 
        if p and p[0] == t and l <= p[2]: r.append((t, p[2] * (1 - demi) * (1 - F) / p[1] - 1, "stop")); p = None
    return r
tout, parj = [], []
for c in ("SOL", "XRP", "BNB", "LTC"):
    b = lire(c); tr = trades(b, DEMI[c]); j = {}
    for t, g, _ in tr: k = datetime.fromtimestamp(t / 1000, Z).date(); j[k] = j.get(k, 0) + g
    n = (b[-1][0] - b[0][0]) / 86_400_000; vals = sorted([100 * x for x in j.values()] + [0.0] * int(n - len(j)))
    q = lambda p, v=vals: v[min(len(v) - 1, int(p * len(v)))]
    g = [100 * x[1] for x in tr]
    m = {}
    for t, x, _ in tr: k = datetime.fromtimestamp(t / 1000, Z).strftime("%Y-%m"); m[k] = m.get(k, 0) + 100 * x
    ms = sorted(m.values())
    print(f"RES {c}: {len(b)} bougies, {n:.0f} jours, {len(tr)} trades, {len(tr)/n:.2f}/jour, gagnants {100*sum(x>0 for x in g)/len(g):.0f} %, moyen {st.fmean(g):+.3f} %, gain moyen {st.fmean([x for x in g if x>0]):+.2f}, perte moyenne {st.fmean([x for x in g if x<=0]):+.2f}, stops {sum(x[2]=='stop' for x in tr)/len(tr):.0%}")
    print(f"RES   jour: moyen {st.fmean(vals):+.3f}, +:{100*sum(v>.02 for v in vals)/len(vals):.0f} 0:{100*sum(abs(v)<=.02 for v in vals)/len(vals):.0f} -:{100*sum(v<-.02 for v in vals)/len(vals):.0f}, pire {vals[0]:+.1f}, 10% {q(.1):+.2f}, 25% {q(.25):+.2f}, médiane {q(.5):+.2f}, 75% {q(.75):+.2f}, 90% {q(.9):+.2f}, meilleur {vals[-1]:+.1f} | mois: moyen {st.fmean(ms):+.2f}, positifs {100*sum(x>0 for x in ms)/len(ms):.0f} %, pire {ms[0]:+.1f}, meilleur {ms[-1]:+.1f} | an " + str({y: round(sum(v for k, v in m.items() if k[:4] == y), 1) for y in sorted({k[:4] for k in m})}))
    tout += g; parj += vals
parj.sort(); q = lambda p: parj[min(len(parj) - 1, int(p * len(parj)))]
print(f"RES TOUT trades {len(tout)}, gagnants {100*sum(x>0 for x in tout)/len(tout):.0f} %, moyen {st.fmean(tout):+.3f} | jour: moyen {st.fmean(parj):+.3f}, +:{100*sum(v>.02 for v in parj)/len(parj):.0f} 0:{100*sum(abs(v)<=.02 for v in parj)/len(parj):.0f} -:{100*sum(v<-.02 for v in parj)/len(parj):.0f}, pire {parj[0]:+.1f}, 10% {q(.1):+.2f}, 25% {q(.25):+.2f}, médiane {q(.5):+.2f}, 75% {q(.75):+.2f}, 90% {q(.9):+.2f}, meilleur {parj[-1]:+.1f}")
