/* Scalper : SuperTrend dit BUY ou SELL, la personne décide. En vrai, BUY envoie une commande chiffrée au bot ; Pepe, lui, est en argent virtuel et reste sur ce téléphone.
   Dans l'appli Android, le graphique lit les bougies de Revolut X, les mêmes que le bot. Ailleurs, la page n'y a pas droit : elle montre Kraken, et le dit.
   Pepe reste sur Kraken. L'achat, lui, est toujours revérifié par le bot sur les prix de Revolut X. */
window.SCALP = (() => {
  const API = 'https://api.kraken.com/0/public/', PEPE = 'PEPE', AUTO = 15, FRAIS = .0009, MONTRE = 56, VIEUX = 3;
  const e = { mode: 'reel', k: null, m: { reel: 15, pepe: 15 }, somme: { reel: 5, pepe: 100 }, notif: false, pos: null, trades: [], total: 0, nb: 0, gagnants: 0 };
  try { Object.assign(e, JSON.parse(localStorage.getItem('acti.scalp')) || {}); } catch { /* sans mémoire */ }
  const garder = () => { try { localStorage.setItem('acti.scalp', JSON.stringify(e)); } catch { /* sans mémoire */ } };
  const vus = {}; let occupe = false, rates = 0, saut = 0;
  const X = () => S.scalp, reel = () => e.mode === 'reel', nom = k => X()?.noms?.[k] || (k === PEPE ? 'Pepe' : k), heure = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  const crypto_ = () => { if (!reel()) return PEPE; const x = X(); if (x?.pos) return x.pos.k; if (x?.cherche) return x.cherche; return x?.possibles.includes(e.k) ? e.k : x?.auto?.k || x?.possibles[0]; };
  const minutes = () => (reel() ? X()?.pos?.minutes : e.pos?.m) || e.m[e.mode], cle = () => crypto_() + minutes();
  const court = x => x >= 1000 ? x.toLocaleString('fr-FR', { maximumFractionDigits: 0 }) : nP(x);
  const pc = x => (x < -.00005 ? '−' : x > .00005 ? '+' : '') + N(Math.abs(x) * 100, 2) + ' %';

  /* Même calcul que scalp.py et que l'indicateur de TradingView : amplitude moyenne de Wilder sur 10 bougies, × 3. */
  function supertrend(b) {
    const r = []; let atr = null, som = 0, bas = null, haut = null, sens = 1;
    b.forEach(([, , h, l, c], i) => {
      const av = i ? b[i - 1][4] : c, v = i ? Math.max(h - l, Math.abs(h - av), Math.abs(l - av)) : h - l; som += v;
      atr = i === 9 ? som / 10 : atr === null ? null : atr + (v - atr) / 10; if (atr === null) { r.push(null); return; }
      const m = (h + l) / 2; let b1 = bas, h1 = haut; bas = m - 3 * atr; haut = m + 3 * atr; b1 ??= bas; h1 ??= haut;
      if (av > b1) bas = Math.max(bas, b1); if (av < h1) haut = Math.min(haut, h1);
      sens = sens < 0 && c > h1 ? 1 : sens > 0 && c < b1 ? -1 : sens; r.push([sens, sens > 0 ? bas : haut]);
    }); return r;
  }
  /* Où on en est, sur les bougies finies seulement : un signal affiché ne disparaît pas. */
  function lire() {
    const d = vus[cle()], pas = minutes() * 6e4; if (!d?.b?.length || Date.now() - d.t > 18e4) return null;
    const f = d.b.filter(x => x[0] + pas <= Date.now()), s = supertrend(f), n = s.length - 1; if (n < 60 || Date.now() - f[n][0] > 5 * pas) return null;
    let i = n; while (i > 10 && s[i - 1][0] === s[n][0]) i--;
    return { sens: s[n][0], ligne: s[n][1], depuis: f[i][0] + pas, age: n - i, prix: d.prix || f[n][4], f, s, src: d.src };
  }

  /* L'appli Android va chercher les bougies de Revolut X et répond ici. */
  const demandes = {}; let sansRevolut = 0, sansT = 0;
  function recu(k, m, b) { const f = demandes[k + m]; delete demandes[k + m]; if (f) f(b); }
  const viaRevolut = () => reel() && !!window.Acti?.bougies && (sansRevolut < 3 || Date.now() - sansT > 3e5);  // trois ratés : Kraken pendant 5 minutes, en le disant
  async function deRevolut(k, m) {
    const b = await new Promise(ok => { demandes[k + m] = ok; setTimeout(() => ok(null), 14e3); Acti.bougies(k, m); });
    if (!b?.length) { sansRevolut++; sansT = Date.now(); throw Error('Revolut X'); } sansRevolut = 0; vus[k + m] = { b, t: Date.now(), prix: b.at(-1)[4], src: 'Revolut X' };
  }
  const source = () => vus[cle()]?.src || (viaRevolut() ? 'Revolut X' : 'Kraken');

  async function prendre() {
    const k = crypto_(); if (!k) return; const m = minutes(), c = k + m; if (viaRevolut()) return deRevolut(k, m); const p = `${k === 'BTC' ? 'XBT' : k}EUR`;
    const r = await fetch(`${API}OHLC?pair=${p}&interval=${m}`, { referrerPolicy: 'no-referrer', credentials: 'omit' }), j = await r.json(); if (j.error?.length) throw Error(j.error[0]);
    const b = Object.entries(j.result).find(([n]) => n !== 'last')?.[1]; if (!b?.length) throw Error('vide');
    vus[c] = { b: b.map(x => [x[0] * 1000, +x[1], +x[2], +x[3], +x[4]]), t: Date.now(), prix: +b.at(-1)[4], src: 'Kraken' };
  }
  /* Pepe virtuel : la ligne sert de stop, même quand l'appli était fermée. On relit les bougies depuis l'achat. */
  function suivrePepe() {
    const p = e.pos, d = vus[PEPE + p?.m]; if (!p || !d) return; const pas = p.m * 6e4, f = d.b.filter(x => x[0] + pas <= Date.now()), s = supertrend(f);
    let stop = p.stop; for (let i = 1; i < f.length; i++) {
      if (f[i][0] + pas <= p.t || !s[i]) continue; if (f[i][0] >= p.t && f[i][3] <= stop) return vendrePepe(Math.min(stop, f[i][1]), f[i][0] + pas, 'La ligne a été touchée');
      if (s[i][0] < 0) return vendrePepe(f[i][4], f[i][0] + pas, 'SuperTrend est passé en SELL'); stop = Math.max(stop, s[i][1]);
    }
    if (stop !== p.stop) { p.stop = stop; garder(); } if (d.prix <= stop) vendrePepe(stop, Date.now(), 'La ligne a été touchée');
  }
  const gainPepe = prix => { const p = e.pos, q = p.somme * (1 - FRAIS) / p.prix; return q * prix * (1 - FRAIS) - p.somme; };
  function vendrePepe(prix, t, motif) {
    const g = gainPepe(prix); e.trades = [{ entree: e.pos.t, sortie: t, paye: e.pos.somme, pnl: g, motif }, ...e.trades].slice(0, 300); e.total += g; e.nb++; if (g > 0) e.gagnants++; e.pos = null; garder(); prevenir();
    if (window.PAGE?.ecran() === 'Scalper') vue(1);
  }

  function graphe(L = 340, H = 236, v = { n: MONTRE, off: 0 }) {
    coin = null; const d = vus[cle()], z = lire(); if (!d || !z) return `<div class="bou vide petit doux">${rates > 2 ? `${source()} ne répond pas. Je réessaie.` : 'Les bougies arrivent…'}</div>`;
    const pas = minutes() * 6e4, fin_ = d.b.length - v.off, tous = d.b.slice(Math.max(0, fin_ - v.n), fin_), de = fin_ - tous.length, st = i => z.s[Math.min(i, z.s.length - 1)], pos = reel() ? X()?.pos : e.pos, en = pos && (pos.entree_prix || pos.prix);
    const yp0 = d.prix, lig = tous.map((_, i) => st(de + i)?.[1]).filter(Boolean), D = 58, lo = Math.min(...tous.map(x => x[3]), ...lig), hi = Math.max(...tous.map(x => x[2]), ...lig), y = v => 26 + (H - 70) * (hi - v) / (hi - lo || 1), l = (L - D) / tous.length, f = v => v.toFixed(1);
    const bou = tous.map(([, o, u, v, c], i) => { const g = i * l + l / 2, w = Math.max(1.6, l * .68), a = y(Math.max(o, c)); return `<g class="${c >= o ? 'up' : 'dn'}"><rect x="${f(g - .4)}" y="${f(y(u))}" width=".8" height="${f(Math.max(.8, y(v) - y(u)))}"/><rect x="${f(g - w / 2)}" y="${f(a)}" width="${f(w)}" height="${f(Math.max(1, y(Math.min(o, c)) - a))}"/></g>`; }).join('');
    const dans = yp0 >= lo && yp0 <= hi, yp = y(yp0); let traits = '', mots = '', cour = '', sens = 0;
    tous.forEach((x, i) => {
      const q = st(de + i); if (!q) return; const g = i * l + l / 2, neuf = q[0] !== sens;
      if (neuf) { if (cour) traits += `<path class="st ${sens > 0 ? 'h' : 'b'}" d="${cour}"/>`; if (sens && de + i < z.s.length) { const h = q[0] > 0, xx = Math.max(17, Math.min(L - D - 17, g)), yy = Math.max(2, Math.min(H - 32, h ? y(q[1]) + 6 : y(q[1]) - 22)); mots += `<g class="sg ${h ? 'up' : 'dn'}"><rect x="${f(xx - 17)}" y="${f(yy)}" width="34" height="16" rx="3"/><text x="${f(xx)}" y="${f(yy + 12)}" text-anchor="middle">${h ? 'BUY' : 'SELL'}</text></g>`; } cour = `M${f(g)} ${f(y(q[1]))}`; sens = q[0]; }
      else cour += `L${f(g)} ${f(y(q[1]))}`;
    }); traits += `<path class="st ${sens > 0 ? 'h' : 'b'}" d="${cour}"/>`;
    /* Pépite montre l'achat : elle se met du côté où elle cache le moins de bougies. */
    coin = null; if (en && (pos.entree || pos.t) < tous.at(-1)[0] + pas) {
      const t = pos.entree || pos.t, i = tous.findLastIndex(x => x[0] <= t), avant = i < 0, X0 = avant ? 3 : i * l + l / 2, Y0 = Math.max(8, Math.min(H - 30, y(en))), W = 23, T = 34, M = L - D;
      const vide = (a, b) => tous.reduce((n, x, j) => { const g = j * l + l / 2; return n + (g > a - 2 && g < a + W + 2 && y(x[2]) < b + T && y(x[3]) > b ? 2 : 0) + (lig[j] && g > a && g < a + W && y(st(de + j)?.[1]) > b && y(st(de + j)?.[1]) < b + T ? 1 : 0); }, 0);
      const l0 = [[X0 + 10, Y0 + 8], [X0 + 10, Y0 - T - 8], [X0 - W - 10, Y0 + 8], [X0 - W - 10, Y0 - T - 8], [X0 + 22, Y0 - 16], [X0 - W - 22, Y0 - 16], [X0 + 30, Y0 + 22], [X0 - W - 30, Y0 - T - 22]].map(([a, b]) => [Math.max(0, Math.min(M - W, a)), Math.max(0, Math.min(H - T - 16, b))]).filter(([a, b]) => X0 < a - 4 || X0 > a + W + 4 || Y0 < b - 4 || Y0 > b + T + 4);
      const [a, b] = l0.sort((p, q) => vide(...p) - vide(...q))[0] || [Math.min(M - W, X0 + 12), 20], dr = X0 > a + W / 2, k = W / 120, ex = dr ? a + W - 31 * k : a + 31 * k, ey = b + 78 * k, dx = (X0 - ex) * (dr ? -1 : 1), dy = Y0 - ey;
      coin = { a: a / L * 100, b: b / H * 100, w: W / L * 100, dr, ang: Math.atan2(-dx, dy) * 180 / Math.PI, t: avant ? `avant ${heure(tous[0][0])}` : `vers ${heure(Math.round(t / 3e5) * 3e5)}` };
      const lg = Math.hypot(dx, dy) || 1, f0 = Math.min(.8, 9 / lg); mots += `<path class="mont" d="M${f(ex + (X0 - ex) * f0)} ${f(ey + (Y0 - ey) * f0)}L${f(X0)} ${f(Y0)}"/><circle class="ici" cx="${f(X0)}" cy="${f(Y0)}" r="2.6"/>`;
    }
    const eti = (v, yy, c) => `<rect class="${c}" x="${L - D + 2}" y="${f(yy - 9)}" width="${D - 2}" height="18" rx="2"/><text class="et-t" x="${L - D / 2 + 1}" y="${f(yy + 4)}" text-anchor="middle" textLength="${Math.min(D - 8, court(v).length * 6.4)}" lengthAdjust="spacingAndGlyphs">${court(v)}</text>`, yl = y(z.ligne), yl2 = Math.abs(yl - yp) < 19 ? yp + (yl >= yp ? 19 : -19) : yl;
    return `<div class="bou sig"><svg viewBox="0 0 ${L} ${H}" role="img" aria-label="${nom(crypto_())}, bougies de ${minutes()} minutes. SuperTrend est en ${z.sens > 0 ? 'BUY' : 'SELL'}.">${bou}${traits}${mots}${en && en > lo && en < hi ? `<path class="ent" d="M0 ${f(y(en))}H${L - D}"/><text x="${L - D - 2}" y="${f(y(en) + (y(en) - 14 < yp && y(en) > yp ? 13 : -4))}" text-anchor="end">Ton achat</text>` : ''}${dans ? `<path class="fin" d="M0 ${f(yp)}H${L - D + 2}"/>` : ''}${v.off ? '' : eti(z.ligne, yl2, z.sens > 0 ? 'et-h' : 'et-b')}${dans ? eti(d.prix, yp, 'et-p') : ''}${L > 400 ? PLEIN.temps(tous, L - D, H - 3, !v.off) : `<text x="0" y="${H - 3}">${heure(tous[0][0])}</text><text x="${L - D}" y="${H - 3}" text-anchor="end">${heure(Date.now())}</text>`}</svg></div>`;
  }
  let coin = null;
  function montrer(z = document.getElementById('sc-pp')) {
    if (!z) return; const la = coin && z.parentNode.querySelector('.bou svg') && window.PEPITE?.dessin && PEPITE.affiche(); z.hidden = !la; if (!la) return;
    if (!z.firstChild) z.innerHTML = `<span class="pep" data-a="montrer">${PEPITE.dessin}</span><b></b>`;
    const p = z.firstChild; p.dataset.t = PEPITE.tenue(); z.style.cssText = `left:${coin.a.toFixed(2)}%;top:${coin.b.toFixed(2)}%;width:${coin.w.toFixed(2)}%`; p.style.setProperty('--ang', coin.ang.toFixed(0) + 'deg'); p.classList.toggle('dr', coin.dr); if (z.lastChild.textContent !== coin.t) z.lastChild.textContent = coin.t; z.setAttribute('aria-label', `Acheté ${coin.t}`);
  }
  const duree = t => { const m = Math.max(0, Math.round((Date.now() - t) / 6e4)); return m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)} h${m % 60 ? ' ' + String(m % 60).padStart(2, '0') : ''}` : `${Math.floor(m / 1440)} j`; };
  /* « 14:00 (7 h 30) », ou « hier 23:45 (…) ». */
  const depuis = t => { const j = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(t).setHours(0, 0, 0, 0)) / 864e5); return `${j === 0 ? '' : j === 1 ? 'hier ' : new Date(t).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }) + ', '}${heure(t)} (${duree(t)})`; };
  /* Le témoin du direct, et le temps avant la prochaine bougie. Les bougies commencent à heure fixe : 21:15, 21:30… */
  const direct = () => { const d = vus[cle()], ok = d && Date.now() - d.t < 3e4; return [ok, d ? `${ok ? `${source()} en direct` : `${source()} ne répond pas, dernier prix`}, ${new Date(d.t).toLocaleTimeString('fr-FR')}` : `Connexion à ${source()}…`]; };
  const reste = () => { const pas = minutes() * 6e4, s = Math.ceil((pas - Date.now() % pas) / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  let bougie = 0;
  function seconde() {
    const a = document.getElementById('sc-t'); if (!a || document.hidden || typeof S !== 'object' || !S?.scalp) return;
    const [ok, t] = direct(); a.querySelector('i').hidden = !ok; a.querySelector('.sc-d span').textContent = t; a.querySelector('b').textContent = reste();
    const n = Math.floor((Date.now() - 1500) / (minutes() * 6e4)); if (bougie && n !== bougie) { const d = vus[cle()]; if (d) d.t = Math.min(d.t, Date.now() - 7e3); saut = 0; battre(); } bougie = n;  // une bougie vient de finir : on relit tout de suite
  }
  setInterval(seconde, 1000);
  function titre() { const z = lire(), p = reel() ? X()?.pos : e.pos, [ok, t] = direct(); return `<b>${LOGO(crypto_())}${E(nom(crypto_()))}, ${minutes()} min</b>${z ? `<b class="${z.sens > 0 ? 'plus' : 'moins'}">${z.sens > 0 ? 'BUY' : 'SELL'}</b>` : ''}${p && z ? `<b>${G(reel() ? p.quantite * z.prix * (1 - S.taker / 100) - p.paye : gainPepe(z.prix))}</b>` : ''}<span>${ok ? '<i class="vif"></i>' : ''}${t.replace(', ', ' ')}</span><span>Prochaine bougie <b>${reste()}</b></span>`; }
  /* L'Auto s'occupe-t-il de ce BUY ? Seulement s'il est arrivé après l'allumage, et depuis moins de 45 minutes. Mêmes règles que scalp.py. */
  const enAuto = () => { const a = reel() && X()?.auto; return a && a.k === crypto_() && minutes() === AUTO ? a : null; }, dejaLa = (a, z) => z.src !== 'Revolut X' && a.lu && a.lu[0] > 0 && a.lu[1] <= Math.max(a.t, a.vu) && a.lu[2] > z.depuis, prend = (a, z) => z.sens > 0 && !dejaLa(a, z) && z.depuis > Math.max(a.t, a.vu) && Date.now() - z.depuis < 27e5;
  function etat() {
    const z = lire(), pos = reel() ? X()?.pos : e.pos, au = enAuto(); if (!z) return '<p class="sg-e"><b>Un instant…</b></p>';
    if (z.sens < 0) return `<p class="sg-e moins"><b>SELL</b></p><p>Ça baisse depuis ${depuis(z.depuis)}. ${pos ? 'La sortie se fait toute seule.' : '<b>Il faut attendre.</b>'}</p>${pos ? '' : `<p class="petit doux">Le bouton s’allume quand une bougie finit au-dessus de ${court(z.ligne)} €.</p>`}`;
    const tard = z.age >= VIEUX;
    return `<p class="sg-e plus"><b>BUY</b></p><p>${pos ? `Ça monte depuis ${depuis(z.depuis)}. ${pos.auto ? 'L’Auto garde.' : 'Tu gardes.'}` : au ? prend(au, z) ? '<b>L’Auto s’en occupe</b> : le bot vérifie sur Revolut X, puis achète.' : `Ça monte depuis ${depuis(z.depuis)}. <b>L’Auto attend le prochain BUY${z.src === 'Revolut X' ? '' : ' de Revolut X'}.</b>` : tard ? `Ça monte depuis ${depuis(z.depuis)} : <b>c’est tard.</b> Mieux vaut attendre le prochain BUY.` : '<b>C’est le bon moment</b>, le signal vient d’arriver. À toi de décider.'}</p>${pos ? '' : `<p class="petit doux">Stop sur la ligne verte : ${court(z.ligne)} € (${pc(z.ligne / z.prix - 1)}).</p>`}`;
  }
  /* D'où vient « disponible » : les euros libres de Revolut X, moins ceux que la grille attend d'utiliser. */
  function dispo() {
    const x = X(), eur = S.solde?.eur, g = eur - x.libre; if (g < .1) return `Tu as ${A(Math.floor(x.libre * 100 + 1e-6) / 100)} disponibles sur Revolut X.`;
    const l = Object.keys(S.grille.cases).filter(k => S.reel.actif && !S.grille.cases[k].niveaux.length).map(k => GRILLE.nom(k));
    return `Revolut X : ${A(eur)} libres, dont ${A(Math.min(g, eur))} gardés pour ta grille${l.length ? ` (${l.join(' et ')} attend${l.length > 1 ? 'ent' : ''} pour acheter)` : ''}. Il te reste ${A(Math.floor(x.libre * 100 + 1e-6) / 100)} pour scalper.`;
  }
  const somme = () => { const i = document.getElementById('sc-s'), v = parseFloat(String(i ? i.value : e.somme[e.mode]).replace(/\s/g, '').replace(',', '.')); return v > 0 ? Math.round(v * 100) / 100 : 0; };
  const risque = () => { const z = lire(); return z?.sens > 0 ? somme() * ((z.prix - z.ligne) / z.prix + 2 * FRAIS) : null; };
  function bouton() {
    const z = lire(), x = X(), s = somme(); if (reel() && attente) return ['Le bot travaille…', false]; if (!z) return ['BUY', false]; if (z.sens < 0) return ['BUY', false];
    if (reel() && (s < x.min || s > x.max || x.libre != null && s > x.libre)) return [`BUY ${A(s)}`, false]; return [`BUY ${A(s)}`, s > 0];
  }
  function aide() {
    const x = X(), s = somme(), r = risque(); if (reel()) { if (s < x.min || s > x.max) return `<span class="moins">Entre ${N(x.min, 0)} et ${N(x.max, 0)} €.</span>`; if (x.libre == null) return E(S.solde?.erreur || 'Solde pas encore lu.'); if (s > x.libre) return `<span class="moins">Trop.</span> ${dispo()}`; }
    return r ? `Si ça touche la ligne tout de suite, tu perds environ ${A(r)}, frais compris.` : reel() ? dispo() : 'Argent virtuel, sans limite.';
  }
  function position() {
    const li = (a, b) => `<div class="ligne entre"><span class="doux">${a}</span><b>${b}</b></div>`, z = lire();
    if (!reel()) { const p = e.pos; if (!p) return ''; const g = gainPepe(z?.prix || p.prix); return `<p class="virt">${G(g)} <span class="petit">(${G(100 * g / p.somme, ' %')})</span></p><div class="liste petit">${li('Mis', A(p.somme))}${li('Acheté à', court(p.prix) + ' €')}${li('Stop', court(p.stop) + ' €')}${li('Depuis', duree(p.t))}</div><button data-sc="vendre" class="large rouge" style="margin-top:12px">Vendre maintenant</button>`; }
    const p = X().pos; if (!p) return ''; const g = z ? p.quantite * z.prix * (1 - S.taker / 100) - p.paye : p.gain;
    return `<p class="virt">${G(g)} <span class="petit">(${G(100 * g / p.paye, ' %')})</span></p><div class="liste petit">${li('Payé', A(p.paye))}${li('Acheté à', court(p.entree_prix) + ' €')}${li('Stop chez Revolut X', p.protege ? court(p.stop) + ' €' : '<span class="moins">pas confirmé</span>')}${li('Depuis', duree(p.entree))}</div><button data-sc="vendre" class="large rouge" style="margin-top:12px" ${attente || p.vente ? 'disabled' : ''}>${p.vente ? 'Vente en cours…' : 'Vendre maintenant'}</button><p class="petit doux">Si le prix touche le stop, Revolut X vend tout seul, même la nuit. Le stop monte avec la ligne verte, à chaque passage du bot.</p>`;
  }
  function notif() {
    const app = window.Acti, ok = !!app?.scalp; return `<h2>Me prévenir quand c’est BUY</h2>${ok ? `<div class="ligne entre"><p class="petit doux" style="flex:1;min-width:0">${e.notif ? `Ce téléphone surveille ${[X()?.possibles.length ? nom(surveillee()) : '', 'Pepe'].filter(Boolean).join(' et ')}, même écran éteint.` : 'Une notification arrive dès que la bougie se termine en BUY.'}</p><button data-sc="notif" class="${e.notif ? '' : 'fort'}">${e.notif ? 'Arrêter' : 'Activer'}</button></div>${e.notif ? '<button data-sc="essai" style="margin-top:10px">Essayer</button>' : ''}` : `<p class="petit doux">${app ? 'Mets l’appli à jour : elle ne sait pas encore le faire.' : 'Seulement dans l’appli installée sur ton téléphone.'}</p>`}`;
  }
  /* Mode Auto : la personne l'allume, le bot attend le prochain BUY, et recommence après chaque vente. */
  function auto() {
    const x = X(), a = x?.auto, k = crypto_(), s = somme(); if (!reel() || a === undefined || !k) return ''; const z = enAuto() && lire(), lu = z?.src === 'Revolut X' ? [z.sens, z.depuis] : a?.lu;
    if (a) return `<div class="carte plein"><div class="ligne entre"><b class="jg-n">${LOGO(a.k)}Allumé sur ${E(nom(a.k))}</b><b>${G(a.cum)}</b></div><p class="petit doux" style="margin-top:8px">${x.pos?.auto ? 'Un trade est en cours. Après la vente, il attend le BUY suivant.' : lu ? `Sur Revolut X, c’est ${lu[0] > 0 ? `<b>BUY</b> depuis ${depuis(lu[1])}. ${lu[1] <= a.t ? 'Ce BUY était déjà là quand tu as allumé : il attend un SELL, puis le prochain BUY.' : lu[1] <= a.vu ? 'Ce BUY est déjà joué : il attend un SELL, puis le prochain BUY.' : Date.now() - lu[1] < 27e5 ? 'Le bot s’en occupe.' : 'C’est trop vieux : il attend le prochain BUY.'}` : `<b>SELL</b> depuis ${depuis(lu[1])}. Il attend le prochain BUY.`}` : 'Il attend le prochain BUY en 15 min.'} ${A(a.mise)} par trade au maximum. ${a.n ? `${a.n} trade${a.n > 1 ? 's' : ''} depuis le ${D(a.t)}.` : `Allumé le ${D(a.t)}.`} Rappel toutes les 1 h 30, de 8 h à minuit.</p>${window.Acti?.scalp && !e.notif ? '<p class="petit moins">Active « Me prévenir quand c’est BUY » juste en dessous. Sans ça, le bot peut acheter jusqu’à 30 minutes après le signal.</p>' : ''}<button data-sc="auto-off" class="large rouge" style="margin-top:12px" ${attente ? 'disabled' : ''}>Éteindre l’Auto</button></div>`;
    const quinze = minutes() === AUTO, ok = quinze && !attente && s >= x.min && s <= x.max && (x.pos || x.libre != null && s <= x.libre);
    return `<p class="petit">Le bot achète tout seul au <b>prochain</b> BUY de ${E(nom(k))}, vend au SELL ou au stop, puis recommence tant que tu ne l’éteins pas. Un BUY déjà là ne compte pas.</p><button data-sc="auto-on" class="large" style="margin-top:12px" ${ok ? '' : 'disabled'}>${quinze ? `Allumer l’Auto avec ${A(s)}` : 'Seulement en 15 min'}</button>`;
  }
  async function allumerAuto() {
    const k = crypto_(), s = somme(); if (!reel() || minutes() !== AUTO || !(s > 0)) return; if (!lireJeton()) return envoyer('scalp_auto_on');
    if (!await demander(`Allumer l’Auto sur ${nom(k)} ?`, `Le bot achète et vend tout seul avec ton vrai argent : ${A(s)} par trade au maximum, au prochain BUY, puis il recommence tant que tu ne l’éteins pas. Dans mon test sur 3 ans, cette règle perdait : 28 trades gagnants sur 100, et environ 6 à 13 % de moins par mois selon la crypto. Au pire, l’Auto peut perdre ces ${A(s)}. Tape ton mot de passe pour confirmer.`, 'Allumer', 1)) return;
    e.somme.reel = s; e.k = k; e.choisie = true; e.notif = true; garder(); envoyer('scalp_auto_on', { k, m: AUTO, somme: s });
    if (window.Acti?.scalp) { try { Acti.reveil(await jeton()); localStorage.setItem('acti.reveil', '1'); } catch { /* la surveillance marche quand même */ } } prevenir(); vue(1);
  }

  const surveillee = () => X()?.pos?.k || (X()?.possibles.includes(e.k) ? e.k : X()?.possibles[0]);
  /* Ce que le téléphone doit surveiller. Aucun montant. */
  function prevenir() { try { const k = surveillee(); if (k) window.Acti?.choix?.(JSON.stringify({ k, n: nom(k), m: X()?.pos?.minutes || e.m.reel })); } catch { /* appli plus ancienne */ } const au = X()?.auto; try { window.Acti?.scalp?.(e.notif ? JSON.stringify([...(surveillee() ? [{ k: surveillee(), n: nom(surveillee()), m: X()?.pos?.minutes || e.m.reel, v: false, tient: false }] : []), ...(au && (au.k !== surveillee() || (X()?.pos?.minutes || e.m.reel) !== AUTO) ? [{ k: au.k, n: nom(au.k), m: AUTO, v: false, tient: false }] : []), { k: PEPE, n: 'Pepe', m: e.pos?.m || e.m.pepe, v: true, tient: !!e.pos }]) : ''); } catch { /* appli plus ancienne */ } }

  /* Celles de la grille restent visibles, en gris : elles reviennent quand la grille ne les utilise plus. */
  function prises(x) { const l = Object.keys(x.noms).filter(c => S.grille.cases[c] || S.reglages.grille.includes(c)).map(nom); return l.length ? `En gris : ${l.join(' et ')}, déjà ${l.length > 1 ? 'utilisés' : 'utilisé'} par ta grille.` : ''; }
  function page() {
    const x = X(); if (!x) return '<p class="doux">Le bot prépare cette page. Reviens dans quelques minutes.</p>'; if (!e.choisie && x.libre >= x.min && x.libre < e.somme.reel) e.somme.reel = Math.floor(x.libre * 10) / 10; const r = reel(), k = crypto_(), pos = r ? x.pos : e.pos, bt = bouton(), fige = pos || r && x.cherche ? 'disabled' : '', t = r ? x.trades : e.trades, tot = r ? x.gagne : e.total, nb = r ? x.nb : e.nb, ga = r ? x.gagnants : e.gagnants;
    setTimeout(() => { montrer(); battre(); }, 40);
    return `<div class="seg" role="group" aria-label="Argent">${[['reel', 'Vrai argent'], ['pepe', 'Pepe virtuel']].map(([v, n]) => `<button data-sm="${v}" aria-pressed="${e.mode === v}">${n}</button>`).join('')}</div>
      ${r ? `<div class="puces">${Object.keys(x.noms).map(c => `<button data-sk="${c}" aria-pressed="${c === k}" ${c === k || x.possibles.includes(c) ? fige : 'disabled'}>${LOGO(c)}${E(nom(c))}</button>`).join('')}</div>${prises(x) ? `<p class="petit doux">${prises(x)}</p>` : ''}` : ''}
      <div class="jg sc"><div class="ligne entre"><b class="jg-n">${LOGO(k)}${E(nom(k))}</b><div class="seg" role="group" aria-label="Durée d’une bougie">${x.minutes.map(m => `<button data-sd="${m}" aria-pressed="${m === minutes()}" ${fige}>${m} min</button>`).join('')}</div></div>
      <p class="petit doux sc-t" id="sc-t"><span class="sc-d"><i class="vif" ${direct()[0] ? '' : 'hidden'}></i><span>${direct()[1]}</span></span><span class="sc-n">Prochaine bougie <b>${reste()}</b></span>${PLEIN.bouton}</p>
      <div class="sc-z"><div id="sc-g">${graphe()}</div><div id="sc-pp" class="ppt" role="img" hidden></div></div><div id="sc-e" aria-live="polite">${etat()}</div></div>
      ${pos ? `<h2>Ton trade</h2><div id="sc-p">${position()}</div>` : r && x.cherche ? '<div class="dit"><h3>Achat en cours de vérification</h3><p class="petit doux">Le bot regarde chez Revolut X si l’ordre est passé.</p></div>' : `<h2>Combien ?</h2><div class="somme"><input id="sc-s" inputmode="decimal" aria-label="Somme en euros" value="${String(e.somme[e.mode]).replace('.', ',')}"><b style="font-size:26px">€</b></div><p class="petit" id="sc-a" style="margin:8px 0 14px">${aide()}</p>${r ? `<button data-a="passage" class="sc-r" ${attente ? 'disabled' : ''}>${attente ? 'Le bot travaille…' : `Relire mon solde (lu à ${heure(S.solde?.t || S.now)})`}</button>` : ''}
      <button data-sc="buy" id="sc-b" class="fort large sc-buy" ${bt[1] ? '' : 'disabled'}>${bt[0]}</button>${r ? '<p class="petit doux" style="margin-top:8px">C’est ton vrai argent. L’ordre part en une à deux minutes, au prix de ce moment-là.</p>' : ''}`}
      ${r && x.auto !== undefined ? `<h2>Auto</h2><div id="sc-au">${auto()}</div>` : ''}
      ${notif()}
      <h2>${r ? 'Mes scalps' : 'Mes trades virtuels'}</h2>${nb ? `<div class="duo"><div><small>Gagné ou perdu</small><b>${G(tot)}</b></div><div><small>Trades gagnants</small><b>${ga} sur ${nb}</b></div></div><div class="liste">${t.slice(0, 8).map(y => `<div class="ligne entre"><span>${r ? `<b class="jg-n">${LOGO(y.paire.split('-')[0])}${E(nom(y.paire.split('-')[0]))}</b><br>` : ''}<span class="${r ? 'petit doux' : ''}">${E(y.motif)}</span><br><span class="petit doux">${D(y.sortie)}, ${A(y.paye)} misés</span></span><b class="n">${G(y.pnl)}</b></div>`).join('')}</div>${r ? '' : '<button data-sc="zero" style="margin-top:12px">Remettre à zéro</button>'}` : '<p class="doux">Aucun pour l’instant.</p>'}
      <p class="petit doux" style="margin-top:16px">SuperTrend se trompe souvent quand le prix fait du surplace. Dans mon test en 15 minutes sur 3 ans (hausse seulement, stop et frais compris), il gagnait 28 trades sur 100 et perdait environ 0,26 % par trade. ${source() === 'Revolut X' ? 'Graphique : prix de Revolut X, les mêmes que ceux du bot.' : r ? '<b>Ce graphique vient de Kraken. Le bot, lui, suit Revolut X : ils peuvent dire BUY à des moments différents.</b> La nouvelle appli Android montre directement Revolut X.' : 'Graphique : prix de Kraken.'}</p>`;
  }
  function vivre() {
    const p = i => document.getElementById(i); if (!p('sc-g')) return; const met = (i, h) => { const z = p(i); if (z && z.innerHTML !== h) z.innerHTML = h; };
    met('sc-g', graphe()); montrer(); met('sc-e', etat()); if (p('sc-p') && !p('sc-p').querySelector(':active')) met('sc-p', position()); met('sc-a', aide()); if (p('sc-au') && !p('sc-au').querySelector(':active')) met('sc-au', auto()); const b = p('sc-b'); if (b) { const [t, ok] = bouton(); b.disabled = !ok; b.textContent = t; }
  }
  async function battre() {
    if (typeof S !== 'object' || !S?.scalp || document.hidden || window.PAGE?.ecran() !== 'Scalper' || occupe) return; if (saut > 0) { saut--; vivre(); return; }
    const d = vus[cle()]; if (d && Date.now() - d.t < 6e3) return vivre(); occupe = true;
    try { await prendre(); rates = 0; if (!reel()) suivrePepe(); } catch { saut = Math.min(6, ++rates); } finally { occupe = false; } vivre(); sortir(); entrer();
  }
  /* Un vrai scalp est ouvert et c'est passé en SELL, ou le stop est touché : on réveille le bot tout de suite, sans attendre son prochain passage. */
  let dit = '';
  function sortir() {
    const p = reel() && X()?.pos, z = p && lire(); if (!z || p.vente || !(z.sens < 0 || z.prix <= p.stop) || !lireJeton() || window.PAGE.occupe()) return;
    const c = `${p.entree}:${Math.floor(Date.now() / 3e5)}`; if (dit === c) return; dit = c; avis('C’est passé en SELL. Le bot vend, une à deux minutes…', 1); envoyer('passage');
  }
  /* Auto allumé et ça vient de passer en BUY : pareil, on réveille le bot tout de suite. */
  function entrer() {
    const a = enAuto(), z = a && !X().pos && !X().cherche && lire(); if (!z || !prend(a, z) || !lireJeton() || window.PAGE.occupe()) return;
    const c = `auto:${z.depuis}:${Math.floor((Date.now() - z.depuis) / 3e5)}`; if (dit === c) return; dit = c; avis('BUY ! L’Auto s’en occupe, une à deux minutes…', 1); envoyer('passage');
  }
  setInterval(battre, 7e3); document.addEventListener('visibilitychange', () => { if (!document.hidden) battre(); });
  addEventListener('load', () => setTimeout(prevenir, 15e3));

  async function acheter() {
    const z = lire(), s = somme(), k = crypto_(), m = minutes(); if (!z || z.sens < 0) return; const tard = z.age >= VIEUX ? `Attention, le signal date de ${duree(z.depuis)} : c’est tard. ` : '';
    if (!reel()) { e.pos = { t: Date.now(), prix: z.prix, somme: s, stop: z.ligne, m }; e.somme.pepe = s; garder(); prevenir(); vue(1); avis('Acheté, en argent virtuel.'); return; }
    if (!lireJeton()) return envoyer('scalp_buy');
    if (!await demander(`Acheter ${nom(k)} ?`, `${tard}${A(s)} de ton vrai argent. Un stop est posé tout de suite sur la ligne verte, vers ${court(z.ligne)} €. Si le prix la touche, tu perds environ ${A(risque())}, un peu plus si ça chute d’un coup. Je vends aussi si SuperTrend passe en SELL.`, 'BUY')) return;
    const n = lire(); if (!n || n.sens < 0) { avis('SuperTrend vient de passer en SELL. Rien n’a été acheté.'); return; } e.somme.reel = s; garder(); envoyer('scalp_buy', { k, m, somme: s, vu: n.prix });
  }
  document.addEventListener('click', async v => {
    const b = v.target.closest('button'); if (!b || typeof S !== 'object' || !S) return; const d = b.dataset, i = document.getElementById('sc-s'); if (i && (d.sm || d.sk || d.sd)) { const s = somme(); if (s) e.somme[e.mode] = s; }
    if (d.sm) e.mode = d.sm; else if (d.sk) { e.k = d.sk; prevenir(); } else if (d.sd) { e.m[e.mode] = +d.sd; prevenir(); } else if (!d.sc) return;
    if (!d.sc) { garder(); vue(1); return; }
    if (d.sc === 'buy') return acheter();
    if (d.sc === 'auto-on') return allumerAuto();
    if (d.sc === 'auto-off') { if (await demander('Éteindre l’Auto ?', X()?.pos ? 'Le bot n’achètera plus tout seul. Ton trade en cours reste suivi : il se vend au SELL ou au stop.' : 'Le bot n’achètera plus tout seul.', 'Éteindre')) envoyer('scalp_auto_off'); return; }
    if (d.sc === 'vendre') { if (!reel()) { const z = lire(); if (z) vendrePepe(z.prix, Date.now(), 'Vendu par toi'); return; } if (await demander('Vendre maintenant ?', 'Je retire le stop et je vends tout au prix du moment, en une à deux minutes. Pour aller plus vite, fais-le dans l’appli Revolut X.', 'Vendre')) envoyer('scalp_sell'); return; }
    if (d.sc === 'zero') { if (await demander('Remettre à zéro ?', 'J’efface tes trades virtuels. Ton vrai argent n’est pas concerné.', 'Effacer')) { Object.assign(e, { trades: [], total: 0, nb: 0, gagnants: 0 }); garder(); vue(1); } return; }
    if (d.sc === 'essai') { try { Acti.scalpEssai(); } catch { avis('Mets l’appli à jour.'); } return; }
    if (d.sc === 'notif') { e.notif = !e.notif; garder(); if (e.notif && lireJeton()) try { Acti.reveil(await jeton()); localStorage.setItem('acti.reveil', '1'); } catch { /* la surveillance marche quand même */ } prevenir(); avis(e.notif ? 'Je te préviens dès que c’est BUY.' : 'Surveillance arrêtée.'); vue(1); }
  });
  document.addEventListener('input', v => { if (v.target.id === 'sc-s') { const s = somme(); if (s) { e.somme[e.mode] = s; if (reel()) e.choisie = true; garder(); } vivre(); } });
  const faits = S => { const x = S.scalp; return !x ? '' : ` SCALPING (vrais euros ; ${x.auto ? `mode Auto ALLUMÉ sur ${nom(x.auto.k)}, ${A(x.auto.mise)} par trade au maximum, ${x.auto.n} trades depuis, ${A(x.auto.cum)}` : 'mode Auto éteint, la personne appuie elle-même sur BUY'}) : ${x.pos ? `${nom(x.pos.k)} en cours, payé ${A(x.pos.paye)}, stop à ${court(x.pos.stop)} euros` : 'rien en cours'}. ${x.nb} terminés, ${x.gagnants} gagnants, total ${A(x.gagne)}. À PART, Pepe en argent virtuel.`; };
  return { recu, combien: () => vus[cle()]?.b.length || 0, titre, graphe, montrer, page, faits, supertrend, etat: () => e, prevenir };
})();
