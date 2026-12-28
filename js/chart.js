// Graphique interactif (Lightweight Charts 5). Bougies, indicateurs, niveaux, zones, tracés.
import { computeAll } from './indicators.js'; import { IND } from './explain.js'; import { price } from './ui.js';
const css = n => { let v = n; for (let i = 0; i < 3 && v.startsWith('--'); i++) { v = getComputedStyle(document.documentElement).getPropertyValue(v).trim(); const m = /^var\((--[\w-]+)\)$/.exec(v); if (m) v = m[1]; } return /^#\w{3}$/.test(v) ? '#' + [...v.slice(1)].map(c => c + c).join('') : v; }; // toujours #rrggbb : la bibliothèque ajoute parfois la transparence derrière
class ZonePrim { // rectangle horizontal entre deux prix
  constructor(a, b, color) { Object.assign(this, { a, b, color }); }
  attached({ series }) { this.s = series; }
  paneViews() { return [{ zOrder: () => 'bottom', renderer: () => ({ draw: t => t.useBitmapCoordinateSpace(({ context: x, bitmapSize: z, verticalPixelRatio: v }) => { const y1 = this.s.priceToCoordinate(this.a), y2 = this.s.priceToCoordinate(this.b); if (y1 == null || y2 == null) return; x.fillStyle = this.color; x.fillRect(0, Math.min(y1, y2) * v, z.width, Math.max(2, Math.abs(y1 - y2) * v)); }) }) }]; }
}
export function createChart(el, { onPick }) {
  const LW = window.LightweightCharts; if (!LW) throw { message: 'La bibliothèque de graphiques n’a pas pu se charger.' };
  const ch = LW.createChart(el, { autoSize: true, localization: { locale: 'fr-FR', priceFormatter: price }, crosshair: { mode: 0 }, timeScale: { timeVisible: true, secondsVisible: false, rightOffset: 4 } });
  let main, extra = [], prims = [], lines = [], cur = null, shown = '';
  const theme = () => ch.applyOptions({ layout: { background: { color: css('--panel') }, textColor: css('--mut'), fontFamily: 'Plex, system-ui, sans-serif', fontSize: 12, panes: { separatorColor: css('--line') } }, grid: { vertLines: { color: css('--grid') }, horzLines: { color: css('--grid') } }, rightPriceScale: { borderColor: css('--line') }, timeScale: { borderColor: css('--line') } });
  // La bibliothèque affiche l'UTC : on décale pour montrer l'heure locale en intraday.
  const T = (t, intra) => Math.floor((intra ? t - new Date(t).getTimezoneOffset() * 6e4 : t) / 1000);
  // Clics lus directement : la bibliothèque ignore deux touches rapprochées.
  let dn0 = null; el.addEventListener('pointerdown', e => { dn0 = [e.clientX, e.clientY]; });
  el.addEventListener('click', e => { if (!main || !dn0 || Math.hypot(e.clientX - dn0[0], e.clientY - dn0[1]) > 8) return; const y = e.clientY - el.getBoundingClientRect().top; if (y < ch.panes()[0].getHeight()) { const v = main.coordinateToPrice(y); if (v > 0) onPick?.(v); } });
  return {
    draw({ candles: c, intraday, on, drawings, trades, etages = [], marks = [], key }) {
      theme(); extra.forEach(s => ch.removeSeries(s)); extra = []; if (main) ch.removeSeries(main); while (ch.panes().length > 1) ch.removePane(ch.panes().length - 1); lines = []; prims = [];
      const up = css('--up'), dn = css('--down'), A = (cur = computeAll(c, intraday)), last = c.at(-1).c, prec = last >= .1 ? 2 : last >= .01 ? 3 : Math.min(10, 2 - Math.floor(Math.log10(last))), fmt = { type: 'price', precision: prec, minMove: 10 ** -prec };
      main = ch.addSeries(LW.CandlestickSeries, { upColor: up, downColor: dn, wickUpColor: up, wickDownColor: dn, borderVisible: false, priceFormat: fmt });
      main.setData(c.map(b => ({ time: T(b.t, intraday), open: b.o, high: b.h, low: b.l, close: b.c })));
      const ser = (a, color, pane = 0, o = {}) => { const s = ch.addSeries(LW.LineSeries, { color: css(color), lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, priceFormat: fmt, ...o }, pane); s.setData(a.map((v, i) => (v == null ? { time: T(c[i].t, intraday) } : { time: T(c[i].t, intraday), value: v }))); extra.push(s); return s; };
      const ink = css('--ink');
      if (on.ema20) ser(A.ema20, IND.ema20.color); if (on.ema50) ser(A.ema50, IND.ema50.color, 0, { lineStyle: 2, lineWidth: 2 }); if (on.ema200 && A.ema200.some(v => v != null)) ser(A.ema200, ink, 0, { lineWidth: 2 }); if (on.vwap && A.vwap.some(v => v != null)) ser(A.vwap, IND.vwap.color, 0, { lineStyle: 1, lineWidth: 2 });
      if (on.bb) [A.bb.up, A.bb.low].forEach(a => ser(a, IND.bb.color)), ser(A.bb.mid, IND.bb.color, 0, { lineStyle: 1 });
      if (on.vol && c.some(b => b.v > 0)) { const s = ch.addSeries(LW.HistogramSeries, { priceScaleId: 'vol', priceFormat: { type: 'volume' }, priceLineVisible: false, lastValueVisible: false }); s.priceScale().applyOptions({ scaleMargins: { top: .84, bottom: 0 } }); s.setData(c.map(b => ({ time: T(b.t, intraday), value: b.v, color: (b.c >= b.o ? up : dn) + '55' }))); extra.push(s); }
      let pane = 1; if (on.rsi && A.rsi.some(v => v != null)) { const s = ser(A.rsi, IND.rsi.color, pane, { lastValueVisible: true, priceFormat: { type: 'price', precision: 1, minMove: .1 }, title: 'RSI' }); [70, 30].forEach(v => s.createPriceLine({ price: v, color: css('--mut'), lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: '' })); ch.panes()[pane].setHeight(90); pane++; }
      if (on.macd && A.macd.hist.some(v => v != null)) { const h = ch.addSeries(LW.HistogramSeries, { priceLineVisible: false, lastValueVisible: false, priceFormat: fmt }, pane); h.setData(A.macd.hist.map((v, i) => (v == null ? { time: T(c[i].t, intraday) } : { time: T(c[i].t, intraday), value: v, color: (v >= 0 ? up : dn) + '99' }))); extra.push(h); ser(A.macd.line, IND.macd.color, pane, { title: 'MACD', priceFormat: fmt }); ser(A.macd.signal, IND.ema50.color, pane); ch.panes()[pane].setHeight(90); }
      const line = (p, color, title, style = 2) => lines.push(main.createPriceLine({ price: p, color, title, lineStyle: style, lineWidth: 1, axisLabelVisible: true }));
      if (on.sr) { A.levels.supports.slice(0, 2).forEach((x, i) => line(x.price, up, 'S' + (i + 1), 1)); A.levels.resistances.slice(0, 2).forEach((x, i) => line(x.price, dn, 'R' + (i + 1), 1)); }
      for (const d of drawings) { const col = css('--accent'); if (d.kind === 'zone') { const z = new ZonePrim(d.a, d.b, col + '2e'); main.attachPrimitive(z); prims.push(z); line((d.a + d.b) / 2, col + '88', d.label || 'Zone', 4); } else line(d.a, col, d.label || 'Niveau', 0); }
      for (const t of trades) { line(t.entry, ink, 'Achat', 0); if (t.sl) line(t.sl, dn, 'Stop'); if (t.tp) line(t.tp, up, 'Objectif'); }
      for (const p of etages) lines.push(main.createPriceLine({ price: p, color: css('--mut') + '66', title: '', lineStyle: 1, lineWidth: 1, axisLabelVisible: false }));
      // Achats et ventes : chaque flèche est posée sur la bougie qui contient l'instant.
      const pas = c.length > 1 ? c.at(-1).t - c.at(-2).t : 36e5, posees = marks.map(m => { let i = c.length - 1; while (i >= 0 && c[i].t > m.t) i--; return i < 0 || m.t > c.at(-1).t + 2 * pas ? null : { time: T(c[i].t, intraday), position: m.achat ? 'belowBar' : 'aboveBar', shape: m.achat ? 'arrowUp' : 'arrowDown', color: css(m.bot ? '--accent' : m.achat ? '--up' : '--down'), text: m.txt, size: m.bot ? 2 : 1.2 }; }).filter(Boolean).sort((a, b) => a.time - b.time);
      if (posees.length) LW.createSeriesMarkers(main, posees);
      if (shown !== key) { shown = key; ch.timeScale().setVisibleLogicalRange({ from: Math.max(-1, c.length - (el.clientWidth < 600 ? 55 : 120)), to: c.length + 3 }); }
      return A;
    },
    vue(r) { if (!r) return ch.timeScale().getVisibleLogicalRange(); ch.timeScale().setVisibleLogicalRange(r); },
    pick(on) { el.classList.toggle('picking', on); }, fit: () => ch.timeScale().fitContent(),
    shot: () => new Promise(r => ch.takeScreenshot().toBlob(r, 'image/png')), destroy: () => ch.remove(), get data() { return cur; },
  };
}
export function miniLine(vals, w = 110, h = 34) { if (!vals || vals.length < 2) return ''; const a = Math.min(...vals), b = Math.max(...vals), y = v => h - 3 - (b === a ? .5 : (v - a) / (b - a)) * (h - 6); return `<svg class="spark ${vals.at(-1) >= vals[0] ? 'up' : 'down'}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><path d="${vals.map((v, i) => (i ? 'L' : 'M') + (i / (vals.length - 1) * w).toFixed(1) + ' ' + y(v).toFixed(1)).join('')}"/></svg>`; }
// Courbe de progression accessible : survol ou toucher pour lire la valeur.
export function progress(el, pts, o) {
  const { base, fmt, label, tone } = o; el._plein = pts.length > 1 ? { nom: label, pts: pts.map(p => [p.t, p.v]), f: fmt, c: `var(--${tone === 'down' ? 'moins' : 'plus'})` } : null;
  const draw = () => { const W = el.clientWidth, H = el.clientHeight || 220; if (!W) return; const v = pts.map(p => p.v), lo = Math.min(...v, base), hi = Math.max(...v, base), pad = (hi - lo) * .08 || 1, all = [{ t: null, v: base }, ...pts], X = i => 8 + i / (all.length - 1) * (W - 84), Y = x => 10 + (hi + pad - x) / (hi - lo + 2 * pad) * (H - 20);
    const d = all.map((p, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(p.v).toFixed(1)).join(''), last = all.at(-1);
    const far = [...new Set([lo, hi])].filter(x => Math.abs(Y(x) - Y(last.v)) > 16 && Math.abs(Y(x) - Y(base)) > 16);
    el.innerHTML = `<svg width="${W}" height="${H}" role="img" aria-label="${label}"><line x1="8" x2="${W - 76}" y1="${Y(base)}" y2="${Y(base)}" class="base"/><path d="${d}L${X(all.length - 1)} ${Y(base)}L8 ${Y(base)}Z" class="area ${tone}"/><path d="${d}" class="curve ${tone}"/><circle cx="${X(all.length - 1)}" cy="${Y(last.v)}" r="4" class="dot ${tone}"/><text x="${W - 70}" y="${Y(last.v) + 4}" class="lab">${fmt(last.v)}</text>${far.map(x => `<text x="${W - 70}" y="${Y(x) + 4}" class="lab mut">${fmt(x)}</text>`).join('')}<g class="hov" hidden><line y1="6" y2="${H - 6}" class="base"/><circle r="4" class="dot ${tone}"/></g></svg><div class="tip" hidden></div>`;
    const g = el.querySelector('.hov'), tip = el.querySelector('.tip'), mv = e => { const x = e.clientX - el.getBoundingClientRect().left, i = Math.max(0, Math.min(all.length - 1, Math.round((x - 8) / (W - 84) * (all.length - 1)))), p = all[i]; g.removeAttribute('hidden'); tip.hidden = false; g.querySelector('line').setAttribute('x1', X(i)); g.querySelector('line').setAttribute('x2', X(i)); g.querySelector('circle').setAttribute('cx', X(i)); g.querySelector('circle').setAttribute('cy', Y(p.v)); tip.textContent = (p.t ? new Date(p.t).toLocaleDateString('fr-FR') + ' : ' : 'Départ : ') + fmt(p.v); tip.style.left = Math.min(W - 170, Math.max(0, X(i) - 60)) + 'px'; };
    el.onpointermove = mv; el.onpointerdown = mv; el.onpointerleave = () => { g.setAttribute('hidden', ''); tip.hidden = true; }; };
  draw(); const ro = new ResizeObserver(draw); ro.observe(el); return () => ro.disconnect();
}
