/* Le prix en direct sur l'écran de la grille. Pour les yeux seulement : le bot, lui, ne lit et n'utilise que les prix de Revolut X.
   Revolut X n'autorise pas une page web à lire ses prix : on regarde donc ceux de Kraken, en euros. Rien n'est envoyé, à part le nom des cryptos. */
window.DIRECT = (() => {
  const API = 'https://api.kraken.com/0/public/', vu = {}, courbe = {}, k2 = k => k === 'BTC' ? 'XBT' : k, trouve = (r, k) => r[`X${k2(k)}ZEUR`] || r[k2(k) + 'EUR'];
  let t = 0, tour = 0, rates = 0, saut = 0; let occupe = false; const absents = new Set();
  const lire = async chemin => { const r = await fetch(API + chemin, { referrerPolicy: 'no-referrer', credentials: 'omit' }), j = await r.json(); if (j.error?.length) throw Error(j.error[0]); return j.result; };
  const liste = () => [...new Set([...Object.keys(S.grille.cases), S.essai?.crypto].filter(k => k && !absents.has(k)))];
  const prix = k => vu[k] && Date.now() - vu[k][1] < 45e3 ? vu[k][0] : null, heure = k => courbe[k]?.length > 5 ? courbe[k] : null;
  async function prendre() {
    const l = liste(); if (!l.length) return;
    try {
      const r = await lire('Ticker?pair=' + l.map(k => k2(k) + 'EUR').join(','));
      for (const k of l) { const x = trouve(r, k), p = x && (+x.a[0] + +x.b[0]) / 2, bot = GRILLE.bot(k); if (p > 0 && (!bot || Math.abs(p / bot - 1) < .25)) vu[k] = [p, Date.now()]; }
      t = Date.now(); rates = 0;
    } catch (e) {
      if (/Unknown asset pair/.test(e.message) && l.length > 1) { for (const k of l) try { await lire(`Ticker?pair=${k2(k)}EUR`); } catch (z) { if (/Unknown/.test(z.message)) absents.add(k); } }
      else saut = Math.min(12, 2 * ++rates);  // en cas de souci, on insiste de moins en moins
    }
    if (tour++ % 6 === 0) for (const k of l) try { const r = await lire(`OHLC?pair=${k2(k)}EUR&interval=1&since=${Math.floor(Date.now() / 1000) - 3660}`), b = trouve(r, k); if (b?.length) courbe[k] = b.map(x => +x[4]); } catch { /* la courbe attendra */ }
  }
  async function battre() {
    if (typeof S !== 'object' || !S?.grille || document.hidden || window.PAGE?.ecran() !== 'Argent') return; if (saut > 0) { saut--; GRILLE.vivre(); return; } if (occupe) return;
    occupe = true; try { await prendre(); GRILLE.vivre(); } finally { occupe = false; }
  }
  setInterval(battre, 10e3); document.addEventListener('visibilitychange', () => { if (!document.hidden) battre(); });
  return { prix, heure, battre, eveil: () => { if (Date.now() - t > 9e3) setTimeout(battre, 60); }, t: () => Date.now() - t < 45e3 ? t : 0 };
})();
