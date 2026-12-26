// Indicateurs techniques. Fonctions pures : une bougie = {t (ms UTC), o, h, l, c, v}.
// Chaque série renvoyée a la même longueur que l'entrée, avec null tant qu'il manque des données.

export function sma(x, n) {
  const out = Array(x.length).fill(null); let s = 0;
  for (let i = 0; i < x.length; i++) { s += x[i]; if (i >= n) s -= x[i - n]; if (i >= n - 1) out[i] = s / n; }
  return out;
}

// EMA amorcée par la moyenne simple des n premières valeurs (convention courante).
export function ema(x, n) {
  const out = Array(x.length).fill(null); if (x.length < n) return out;
  const k = 2 / (n + 1); let e = x.slice(0, n).reduce((a, b) => a + b, 0) / n; out[n - 1] = e;
  for (let i = n; i < x.length; i++) { e = x[i] * k + e * (1 - k); out[i] = e; }
  return out;
}

// RSI de Wilder.
export function rsi(x, n = 14) {
  const out = Array(x.length).fill(null); if (x.length <= n) return out;
  let g = 0, p = 0;
  for (let i = 1; i <= n; i++) { const d = x[i] - x[i - 1]; if (d > 0) g += d; else p -= d; }
  g /= n; p /= n;
  const val = () => (p === 0 ? (g === 0 ? 50 : 100) : 100 - 100 / (1 + g / p));
  out[n] = val();
  for (let i = n + 1; i < x.length; i++) {
    const d = x[i] - x[i - 1];
    g = (g * (n - 1) + Math.max(d, 0)) / n; p = (p * (n - 1) + Math.max(-d, 0)) / n; out[i] = val();
  }
  return out;
}

export function macd(x, fast = 12, slow = 26, sig = 9) {
  const a = ema(x, fast), b = ema(x, slow);
  const line = x.map((_, i) => (a[i] == null || b[i] == null ? null : a[i] - b[i]));
  const start = line.findIndex(v => v != null), signal = Array(x.length).fill(null);
  if (start >= 0) ema(line.slice(start), sig).forEach((v, i) => { signal[start + i] = v; });
  return { line, signal, hist: line.map((v, i) => (v == null || signal[i] == null ? null : v - signal[i])) };
}

export function bollinger(x, n = 20, k = 2) {
  const mid = sma(x, n), up = Array(x.length).fill(null), low = Array(x.length).fill(null);
  for (let i = n - 1; i < x.length; i++) {
    let s = 0; for (let j = i - n + 1; j <= i; j++) s += (x[j] - mid[i]) ** 2;
    const d = Math.sqrt(s / n); up[i] = mid[i] + k * d; low[i] = mid[i] - k * d;
  }
  return { mid, up, low };
}

// Intraday : VWAP remis à zéro chaque jour UTC. En jours/semaines : VWAP glissant sur 20 bougies.
export function vwap(c, intraday, n = 20) {
  const tp = b => (b.h + b.l + b.c) / 3;
  if (!c.some(b => b.v > 0)) return Array(c.length).fill(null);
  if (intraday) {
    let day = null, pv = 0, v = 0;
    return c.map(b => {
      const d = Math.floor(b.t / 864e5); if (d !== day) { day = d; pv = 0; v = 0; }
      pv += tp(b) * b.v; v += b.v; return v ? pv / v : null;
    });
  }
  return c.map((_, i) => {
    if (i < n - 1) return null; let pv = 0, v = 0;
    for (let j = i - n + 1; j <= i; j++) { pv += tp(c[j]) * c[j].v; v += c[j].v; }
    return v ? pv / v : null;
  });
}

// Volume de la dernière bougie terminée comparé à la moyenne des 20 précédentes.
export function relVolume(c, n = 20, now = Date.now()) {
  if (c.length < 3) return null; const step = Math.min(c.at(-1).t - c.at(-2).t, c.at(-2).t - c.at(-3).t), i = c.at(-1).t + step <= now ? c.length - 1 : c.length - 2; if (i < n) return null;
  let s = 0; for (let j = i - n; j < i; j++) s += c[j].v || 0;
  return s ? { last: c[i].v, avg: s / n, ratio: c[i].v / (s / n) } : null;
}

export function atr(c, n = 14) {
  if (c.length <= n) return null;
  const tr = c.slice(1).map((b, i) => Math.max(b.h - b.l, Math.abs(b.h - c[i].c), Math.abs(b.l - c[i].c)));
  let a = tr.slice(0, n).reduce((x, y) => x + y, 0) / n;
  for (let i = n; i < tr.length; i++) a = (a * (n - 1) + tr[i]) / n;
  return a;
}

// Supports et résistances : sommets et creux locaux, regroupés s'ils sont proches (0,6 ATR).
export function levels(c, w = 3, max = 3) {
  if (c.length < w * 2 + 5) return { supports: [], resistances: [] };
  const pts = [];
  for (let i = w; i < c.length - w; i++) {
    const s = c.slice(i - w, i + w + 1);
    if (c[i].h === Math.max(...s.map(b => b.h))) pts.push({ p: c[i].h, i });
    if (c[i].l === Math.min(...s.map(b => b.l))) pts.push({ p: c[i].l, i });
  }
  pts.sort((a, b) => a.p - b.p);
  const tol = (atr(c) || (c.at(-1).c * 0.01)) * 0.6, g = [];
  for (const q of pts) {
    const k = g.at(-1);
    if (k && q.p - k.sum / k.n <= tol) { k.sum += q.p; k.n++; k.last = Math.max(k.last, q.i); }
    else g.push({ sum: q.p, n: 1, last: q.i });
  }
  const px = c.at(-1).c, all = g.map(k => ({ price: k.sum / k.n, touches: k.n }));
  return {
    supports: all.filter(k => k.price < px).sort((a, b) => b.price - a.price).slice(0, max),
    resistances: all.filter(k => k.price > px).sort((a, b) => a.price - b.price).slice(0, max),
  };
}

// Points pivots classiques à partir de la séance précédente.
export function pivots({ h, l, c }) {
  const p = (h + l + c) / 3;
  return { p, r1: 2 * p - l, s1: 2 * p - h, r2: p + (h - l), s2: p - (h - l) };
}

// Tendance : vote de critères simples, chacun affiché à l'utilisateur.
export function trend(c) {
  const x = c.map(b => b.c), i = x.length - 1; if (i < 20) return null;
  const e20 = ema(x, 20), e50 = ema(x, 50), e200 = ema(x, 200), votes = [];
  const add = (ok, up, down) => votes.push({ up: ok, text: ok ? up : down });
  add(x[i] > e20[i], 'Prix au-dessus de l’EMA 20', 'Prix sous l’EMA 20');
  if (e20[i - 5] != null) add(e20[i] > e20[i - 5], 'EMA 20 orientée à la hausse', 'EMA 20 orientée à la baisse');
  if (e50[i] != null) { add(x[i] > e50[i], 'Prix au-dessus de l’EMA 50', 'Prix sous l’EMA 50'); add(e20[i] > e50[i], 'EMA 20 au-dessus de l’EMA 50', 'EMA 20 sous l’EMA 50'); }
  if (e200[i] != null) add(x[i] > e200[i], 'Prix au-dessus de l’EMA 200', 'Prix sous l’EMA 200');
  const s = votes.reduce((a, v) => a + (v.up ? 1 : -1), 0) / votes.length;
  return { dir: s >= 0.5 ? 'up' : s <= -0.5 ? 'down' : 'flat', score: s, votes, short: e50[i] == null };
}

export function computeAll(c, intraday) {
  const x = c.map(b => b.c);
  return { ema20: ema(x, 20), ema50: ema(x, 50), ema200: ema(x, 200), rsi: rsi(x), macd: macd(x), bb: bollinger(x), vwap: vwap(c, intraday), vol: relVolume(c), atr: atr(c), levels: levels(c), trend: trend(c) };
}
