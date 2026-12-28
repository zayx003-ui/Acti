/* N'importe quel graphique en plein écran, couché. Téléphone tenu droit : on tourne le dessin. Téléphone déjà couché : rien à tourner. */
window.PLEIN = (() => {
  let d = null, tic = 0, finir = null;
  const droit = () => innerHeight > innerWidth, taille = () => { const l = Math.max(innerWidth, innerHeight), h = Math.min(innerWidth, innerHeight), k = 1.2; return droit() ? [l / k, h / k] : [innerWidth / k, innerHeight / k]; };
  /* Ce qu'on regarde : n points, en laissant `off` points plus récents hors de l'écran, sur N en tout. Un doigt déplace, deux doigts zooment. */
  let v = null, prevu = 0;
  const borner = () => { v.n = Math.max(Math.min(v.min, v.N), Math.min(v.N, v.n)); v.off = Math.max(0, Math.min(v.N - v.n, v.off)); };
  const redessiner = () => { if (prevu) return; prevu = requestAnimationFrame(() => { prevu = 0; if (!v) return; borner(); v.maj(); const b = d.querySelector('[data-gp="fin"]'); if (b) b.hidden = v.off < 1; }); };
  const vue = () => { borner(); return { n: Math.round(v.n), off: Math.round(v.off) }; };
  /* k > 1 : on voit plus de points. Le point sous les doigts (0 à gauche, 1 à droite) ne bouge pas. */
  const zoomer = (k, ou = 1) => { const n = v.n; v.n *= k; borner(); v.off -= (v.n - n) * (1 - ou); redessiner(); };
  function gestes() {
    const T = new Map(); let dep = null; const libre = () => v && !(v.brut && !droit()), loin = e => droit() ? e.clientY : e.clientX, long = () => droit() ? innerHeight : innerWidth;
    const poser = () => { const p = [...T.values()]; dep = p.length ? { x: p.reduce((a, b) => a + b, 0) / p.length, e: p.length > 1 ? Math.abs(p[0] - p[1]) : 0, n: v.n, off: v.off } : null; };
    d.addEventListener('pointerdown', e => { if (!libre() || e.target.closest('button')) return; T.set(e.pointerId, loin(e)); try { d.setPointerCapture(e.pointerId); } catch { /* sans gravité */ } poser(); });
    d.addEventListener('pointermove', e => {
      if (!T.has(e.pointerId) || !libre()) return; T.set(e.pointerId, loin(e)); const p = [...T.values()], x = p.reduce((a, b) => a + b, 0) / p.length, l = long();
      if (p.length > 1 && dep.e > 20) { const ou = dep.x / l; v.n = dep.n * dep.e / Math.max(20, Math.abs(p[0] - p[1])); borner(); v.off = dep.off - (v.n - dep.n) * (1 - ou) + (x - dep.x) / l * v.n; } else v.off = dep.off + (x - dep.x) / l * v.n;
      redessiner();
    });
    for (const t of ['pointerup', 'pointercancel']) d.addEventListener(t, e => { if (T.delete(e.pointerId) && v) poser(); });
    d.addEventListener('wheel', e => { if (!libre()) return; e.preventDefault(); if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { v.off -= e.deltaX / long() * v.n; redessiner(); } else zoomer(e.deltaY > 0 ? 1.15 : .87, loin(e) / long()); }, { passive: false });
    d.addEventListener('close', () => { T.clear(); });
  }
  function boite(titre, cl = '') {
    if (!d) {
      d = document.createElement('dialog'); d.id = 'grandc'; document.body.append(d); gestes(); d.addEventListener('close', () => { clearInterval(tic); tic = 0; v = null; finir?.(); finir = null; d.innerHTML = ''; });
      d.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if (b.classList.contains('rond')) return d.close(); if (!v) return; if (b.dataset.gp === 'fin') { v.off = 0; redessiner(); } else zoomer(b.dataset.gp === '+' ? .7 : 1.43); });
    } else if (d.open) d.close();
    d.innerHTML = `<div class="tour ${cl}"><div class="gp-t">${titre}</div><div class="gp-o" hidden><button data-gp="fin" hidden>Maintenant</button><button data-gp="-" aria-label="Voir plus large">−</button><button data-gp="+" aria-label="Voir de plus près">+</button></div><button class="rond" aria-label="Fermer">×</button><div class="gp-z"></div></div>`; d.classList.add('anime'); d.showModal(); return d.querySelector('.gp-z');
  }
  const suivre = x => { v = { off: 0, min: 15, ...x }; d.querySelector('.gp-o').hidden = false; };
  /* Un graphique qui vit : on le redessine à la bonne taille, chaque seconde s'il a changé. */
  function vivant(titre, dessin, combien, apres) {
    const z = boite(titre()), t = d.querySelector('.gp-t'); let vu = '', tv = '', ou = 0;
    const maj = () => {
      if (document.hidden || !v) return; const N = combien(); if (N !== v.N) { if (v.off && ou && N - v.N < 5 && N > v.N) v.off += N - v.N; v.N = N; } ou = 1; if (N < 4) return;
      const [L, H] = taille(), h = dessin(Math.round(L - 24), Math.round(H - 66), vue()), n = titre(); if (h !== vu) { vu = h; z.innerHTML = `<div class="gp-w">${h}<div class="ppt" role="img" hidden></div></div>`; } if (n !== tv) { tv = n; t.innerHTML = n; } apres?.(z);
    };
    suivre({ N: combien(), n: Math.round(taille()[0] / 6), maj }); maj(); tic = setInterval(maj, 1000);
  }
  /* Une courbe : [heure, valeur]. `tout` : de quoi reculer plus loin que ce que montrait la page. */
  function courbe(o) {
    const z = boite(E(o.nom || '')), tout = o.tout?.length > o.pts.length ? o.tout : o.pts, q = PLUS.quand, c = o.c || 'var(--mode)';
    const maj = premier => {
      const { n, off } = vue(), pts = tout.slice(Math.max(0, tout.length - off - n), tout.length - off), x0 = pts[0][0], x1 = pts.at(-1)[0], [L0, H0] = taille(), L = Math.round(L0 - 24), H = Math.round(H0 - 60), ys = pts.map(p => p[1]); let a = Math.min(...ys), y = Math.max(...ys); const m = (y - a) * .1 || Math.abs(y) * .01 || 1; a -= m; y += m;
      const X = t => 4 + (t - x0) / (x1 - x0 || 1) * (L - 8), Y = w => 26 + (y - w) / (y - a) * (H - 60), l = pts.map(p => X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('L'), long = x1 - x0 > 5 * 864e5;
      z.innerHTML = `<svg viewBox="0 0 ${L} ${H}" data-gc="${gc({ ...o, pts, x0, x1, L, H, X, Y })}"><path d="M${l}L${X(x1)} ${H - 30}L${X(x0)} ${H - 30}Z" fill="${c}" opacity=".12"/><path ${premier === true ? 'class="trace"' : ''} pathLength="1" d="M${l}" fill="none" stroke="${c}" stroke-width="2.5" stroke-linejoin="round"/>${(o.et || []).filter(p => p > a && p < y).map(p => `<path d="M4 ${Y(p)}H${L - 4}" stroke="var(--doux)" stroke-dasharray="2 4" opacity=".7"/>`).join('')}${(o.fl || []).filter(e => e[0] >= x0 && e[0] <= x1 && e[1] > a && e[1] < y).map(e => `<path d="M${X(e[0])} ${Y(e[1]) + (e[2] ? 8 : -8)}l-6 ${e[2] ? 10 : -10}h12Z" fill="${e[2] ? 'var(--texte)' : 'var(--fond)'}" stroke="var(--texte)" stroke-width="1.5"/>`).join('')}<text x="4" y="20">${o.f(y - m)}</text><text x="4" y="${H - 36}">${o.f(a + m)}</text>${[0, .25, .5, .75, 1].map(k => `<text x="${4 + k * (L - 8)}" y="${H - 8}" text-anchor="${k === 0 ? 'start' : k === 1 ? 'end' : 'middle'}">${q(x0 + k * (x1 - x0), long)}</text>`).join('')}</svg>`;
    };
    suivre({ N: tout.length, n: o.pts.length, min: 8, maj }); maj(true);
  }
  /* Le graphique complet est déplacé tel quel, puis remis à sa place. Tourné, il ne comprend pas le doigt : on lui dit nous-mêmes où aller. */
  function deplacer(n, ch, N) {
    const m = document.createComment(''); n.before(m); const z = boite('', 'brut'); z.append(n); finir = () => { if (m.isConnected) m.replaceWith(n); }; if (!ch?.vue) return;
    setTimeout(() => { const r = ch.vue(); if (!r || !d.open) return; suivre({ brut: true, N: N + 4, n: r.to - r.from, off: Math.max(0, N + 4 - r.to), min: 12, maj: () => ch.vue({ from: v.N - v.off - v.n, to: v.N - v.off }) }); }, 250);
  }
  function ouvrir(x) {
    const b = x.closest('.bou'), g = x.matches('svg[data-gc]') ? COURBES[x.dataset.gc] : null, pr = x.closest('.prog');
    if (b?.vide) return; if (b?.closest('#sc-g')) return vivant(SCALP.titre, SCALP.graphe, SCALP.combien, z => SCALP.montrer(z.querySelector('.ppt')));
    if (b) { const k = b.closest('[data-j]')?.dataset.j; if (k) { window.DIRECT?.reculer(k); vivant(() => GRILLE.titre(k), (L, H, w) => GRILLE.fil(k, L, H, w), () => window.DIRECT?.toutes(k)?.length || 0); } return; }
    if (g) return courbe(g); if (pr?._plein) return courbe(pr._plein);
    if (x.matches?.('svg')) { const c = x.cloneNode(true); c.removeAttribute('style'); boite('').append(c); }
  }
  /* Les heures sous les bougies : le jour en plus dès que ce n'est pas aujourd'hui. */
  const temps = (l, L, y, fin) => { const h = (t, a) => { const o = new Date(t), j = o.toDateString() === new Date().toDateString(); return (j ? '' : o.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }) + ' ') + o.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }); }, n = l.length - 1; return [0, .25, .5, .75, 1].map(k => `<text x="${(k * L).toFixed(1)}" y="${y}" text-anchor="${k === 0 ? 'start' : k === 1 ? 'end' : 'middle'}">${h(k === 1 && fin ? Date.now() : l[Math.round(k * n)][0])}</text>`).join(''); };
  /* Un simple toucher ouvre ; faire glisser le doigt sert toujours à lire les prix. */
  const CIBLE = '.bou:not(.vide),svg[data-gc],.prog,svg[data-plein]'; let bas = null;
  addEventListener('pointerdown', e => { bas = [e.clientX, e.clientY, Date.now()]; }, { passive: true });
  document.addEventListener('click', e => {
    if (e.target.closest('#grandc') || typeof S !== 'object' || !S) return; const bt = e.target.closest('[data-plein-ici]'), z = bt ? bt.closest('.zc,.jg,.sc')?.querySelector(CIBLE) : e.target.closest(CIBLE);
    if (!z || !bt && (e.target.closest('button,a') || bas && (Math.hypot(e.clientX - bas[0], e.clientY - bas[1]) > 8 || Date.now() - bas[2] > 500))) return; e.stopPropagation(); ouvrir(z);
  });
  addEventListener('resize', () => { if (d?.open && v) setTimeout(redessiner, 60); });
  const bouton = '<button class="rond gp-b" data-plein-ici aria-label="Plein écran"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 15v5h-5M15 4h5v5M9 20H4v-5"/></svg></button>';
  return { ouvrir, deplacer, bouton, temps };
})();
