/* Le prix en direct sur l'écran de la grille. Pour les yeux seulement : le bot, lui, ne lit et n'utilise que les prix de Revolut X.
   Revolut X n'autorise pas une page web à lire ses prix : on regarde donc ceux de Kraken, en euros. Rien n'est envoyé, à part le nom des cryptos. */
window.DIRECT = (() => {
  const API = 'https://api.kraken.com/0/public/', vu = {}, courbe = {}, k2 = k => k === 'BTC' ? 'XBT' : k, trouve = (r, k) => r[`X${k2(k)}ZEUR`] || r[k2(k) + 'EUR'];
  /* Bougies : [minutes par bougie, nombre de bougies]. */
  const DUREES = { '1 h': [1, 60], '6 h': [5, 72], '24 h': [15, 96] }; let duree = '1 h'; try { duree = DUREES[localStorage.getItem('acti.duree')] ? localStorage.getItem('acti.duree') : duree; } catch { /* sans mémoire */ }
  const pas = () => DUREES[duree][0] * 6e4;
  let t = 0, tour = 0, rates = 0, saut = 0; let occupe = false; const absents = new Set();
  const lire = async chemin => { const r = await fetch(API + chemin, { referrerPolicy: 'no-referrer', credentials: 'omit' }), j = await r.json(); if (j.error?.length) throw Error(j.error[0]); return j.result; };
  const liste = () => [...new Set(Object.keys(S.grille.cases).filter(k => k && !absents.has(k)))];
  const prix = k => vu[k] && Date.now() - vu[k][1] < 45e3 ? vu[k][0] : null, bougies = k => courbe[k]?.length > 3 ? courbe[k] : null;
  async function prendre() {
    const l = liste(); if (!l.length) return;
    try {
      const r = await lire('Ticker?pair=' + l.map(k => k2(k) + 'EUR').join(','));
      for (const k of l) { const x = trouve(r, k), p = x && (+x.a[0] + +x.b[0]) / 2, bot = GRILLE.bot(k); if (p > 0 && (!bot || Math.abs(p / bot - 1) < .25)) { vu[k] = [p, Date.now()]; avancer(k, p); } }
      t = Date.now(); rates = 0;
    } catch (e) {
      if (/Unknown asset pair/.test(e.message) && l.length > 1) { for (const k of l) try { await lire(`Ticker?pair=${k2(k)}EUR`); } catch (z) { if (/Unknown/.test(z.message)) absents.add(k); } }
      else saut = Math.min(12, 2 * ++rates);  // en cas de souci, on insiste de moins en moins
    }
    if (tour++ % 12 === 0) await charger(l);
  }
  /* Une fois par minute, les vraies bougies de Kraken ; entre deux, la dernière avance toute seule. */
  async function charger(l) {
    const [m, n] = DUREES[duree], voulue = duree;
    for (const k of l) try {
      const r = await lire(`OHLC?pair=${k2(k)}EUR&interval=${m}&since=${Math.floor(Date.now() / 1000) - (n + 1) * m * 60}`), b = trouve(r, k); if (voulue !== duree) return;
      if (b?.length) { courbe[k] = b.map(x => [x[0] * 1000, +x[1], +x[2], +x[3], +x[4]]).slice(-n); if (prix(k)) avancer(k, prix(k)); }
    } catch { /* les bougies attendront */ }
  }
  /* Plein écran : toutes les bougies que Kraken veut bien donner (720), pour reculer dans le passé. */
  const passe = {};
  async function reculer(k) { const d = duree; if (passe[k]?.d === d && Date.now() - passe[k].t < 3e5) return; try { const b = trouve(await lire(`OHLC?pair=${k2(k)}EUR&interval=${DUREES[d][0]}`), k); if (b?.length) passe[k] = { d, t: Date.now(), b: b.map(x => [x[0] * 1000, +x[1], +x[2], +x[3], +x[4]]) }; } catch { /* on garde les bougies du moment */ } }
  const toutes = k => { const b = bougies(k), p = passe[k]; if (!b) return null; if (p?.d !== duree) return b; const v = p.b.filter(x => x[0] < b[0][0]); return v.length && b[0][0] - v.at(-1)[0] <= pas() * 2 ? [...v, ...b] : b; };
  function avancer(k, p) {
    const b = courbe[k]; if (!b?.length) return; const d = Math.floor(Date.now() / pas()) * pas(), z = b.at(-1);
    if (z[0] < d) { b.push([d, z[4], Math.max(z[4], p), Math.min(z[4], p), p]); if (b.length > DUREES[duree][1]) b.shift(); } else { z[4] = p; z[2] = Math.max(z[2], p); z[3] = Math.min(z[3], p); }
  }
  async function choisir(d) { if (!DUREES[d] || d === duree) return; duree = d; try { localStorage.setItem('acti.duree', d); } catch { /* sans mémoire */ } for (const k in courbe) delete courbe[k]; GRILLE.vivre(); await charger(liste()); GRILLE.vivre(); }

  /* L'appli est ouverte et un ordre de la vraie grille vient d'être touché : on demande au bot de vérifier, sans rien attendre de la personne. */
  const faits = {};
  function verifier() {
    if (!S.reel.actif || attente || window.PAGE.occupe() || !lireJeton()) return;
    for (const [k, c] of Object.entries(S.grille.cases)) {
      const p = prix(k); if (!p) continue;
      for (let i = 0; i < c.etages.length; i++) {
        const e = c.etages[i]; if (!e.ordre) continue; const v = e.ordre === 'sell', n = c.niveaux[v ? i + 1 : i], id = k + e.ordre + n, f = faits[id] || { n: 0, t: 0 }, m = f.n ? .003 : .0003;
        if ((v ? p >= n * (1 + m) : p <= n * (1 - m)) && Date.now() - f.t > 6e5) { faits[id] = { n: f.n + 1, t: Date.now() }; window.PAGE.verifier(); return; }
      }
    }
  }
  async function battre() {
    if (typeof S !== 'object' || !S?.grille || document.hidden || window.PAGE?.ecran() !== 'Argent') return; if (saut > 0) { saut--; GRILLE.vivre(); return; } if (occupe) return;
    occupe = true; try { await prendre(); GRILLE.vivre(); verifier(); } finally { occupe = false; }
  }
  setInterval(battre, 5e3); document.addEventListener('visibilitychange', () => { if (!document.hidden) battre(); });
  return { reculer, toutes, prix, bougies, duree: () => duree, durees: Object.keys(DUREES), choisir, battre, eveil: () => { if (Date.now() - t > 4e3) setTimeout(battre, 60); }, t: () => Date.now() - t < 45e3 ? t : 0 };
})();
