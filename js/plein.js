/* N'importe quel graphique en plein écran, couché. Téléphone tenu droit : on tourne le dessin. Téléphone déjà couché : rien à tourner. */
window.PLEIN = (() => {
  let d = null, tic = 0, finir = null;
  const droit = () => innerHeight > innerWidth, taille = () => { const l = Math.max(innerWidth, innerHeight), h = Math.min(innerWidth, innerHeight), k = 1.2; return droit() ? [l / k, h / k] : [innerWidth / k, innerHeight / k]; };
  function boite(titre, cl = '') {
    if (!d) { d = document.createElement('dialog'); d.id = 'grandc'; document.body.append(d); d.addEventListener('close', () => { clearInterval(tic); tic = 0; finir?.(); finir = null; d.innerHTML = ''; }); d.addEventListener('click', e => { if (e.target.closest('.rond')) d.close(); }); }
    else if (d.open) d.close();
    d.innerHTML = `<div class="tour ${cl}"><div class="gp-t">${titre}</div><button class="rond" aria-label="Fermer">×</button><div class="gp-z"></div></div>`; d.classList.add('anime'); d.showModal(); return d.querySelector('.gp-z');
  }
  /* Un graphique qui vit : on le redessine à la bonne taille, chaque seconde s'il a changé. */
  function vivant(titre, dessin, apres) {
    const z = boite(titre()), t = d.querySelector('.gp-t'); let vu = '', tv = '';
    const maj = () => { if (document.hidden) return; const [L, H] = taille(), h = dessin(Math.round(L - 24), Math.round(H - 66)), n = titre(); if (h !== vu) { vu = h; z.innerHTML = `<div class="gp-w">${h}<div class="ppt" role="img" hidden></div></div>`; } if (n !== tv) { tv = n; t.innerHTML = n; } apres?.(z); };
    maj(); tic = setInterval(maj, 1000);
  }
  function courbe(s) {
    const o = COURBES[s.dataset.gc]; if (!o) return; const [L0, H0] = taille(), L = Math.round(L0 - 24), H = Math.round(H0 - 60), ys = o.pts.map(p => p[1]); let a = Math.min(...ys), z = Math.max(...ys); const m = (z - a) * .1 || 1; a -= m; z += m;
    const X = t => 4 + (t - o.x0) / (o.x1 - o.x0 || 1) * (L - 8), Y = v => 26 + (z - v) / (z - a) * (H - 60), l = o.pts.map(p => X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('L'), c = o.c || 'var(--mode)', q = PLUS.quand, long = o.x1 - o.x0 > 5 * 864e5;
    boite(E(o.nom || '')).innerHTML = `<svg viewBox="0 0 ${L} ${H}" data-gc="${gc({ ...o, L, H, X, Y })}"><path d="M${l}L${X(o.x1)} ${H - 30}L${X(o.x0)} ${H - 30}Z" fill="${c}" opacity=".12"/><path class="trace" pathLength="1" d="M${l}" fill="none" stroke="${c}" stroke-width="2.5" stroke-linejoin="round"/>${(o.et || []).filter(p => p > a && p < z).map(p => `<path d="M4 ${Y(p)}H${L - 4}" stroke="var(--doux)" stroke-dasharray="2 4" opacity=".7"/>`).join('')}${(o.fl || []).map(e => `<path d="M${X(e[0])} ${Y(e[1]) + (e[2] ? 8 : -8)}l-6 ${e[2] ? 10 : -10}h12Z" fill="${e[2] ? 'var(--texte)' : 'var(--fond)'}" stroke="var(--texte)" stroke-width="1.5"/>`).join('')}<text x="4" y="${H - 8}">${q(o.x0, long)}</text><text x="${L - 4}" y="${H - 8}" text-anchor="end">${q(o.x1, long)}</text></svg>`;
  }
  /* Le graphique complet est déplacé tel quel, puis remis à sa place. */
  function deplacer(n) { const m = document.createComment(''); n.before(m); const z = boite('', 'brut'); z.append(n); finir = () => { if (m.isConnected) m.replaceWith(n); }; }
  function ouvrir(x) {
    const b = x.closest('.bou'), g = x.matches('svg[data-gc]') ? x : null, pr = x.closest('.prog');
    if (b?.vide) return; if (b?.closest('#sc-g')) return vivant(SCALP.titre, SCALP.graphe, z => SCALP.montrer(z.querySelector('.ppt')));
    if (b) { const k = b.closest('[data-j]')?.dataset.j; return k && vivant(() => GRILLE.titre(k), (L, H) => GRILLE.fil(k, L, H)); }
    if (g) return courbe(g);
    if (pr?._plein) { const z = boite(E(pr._plein.titre), 'brut'), p = document.createElement('div'); p.className = 'prog'; z.classList.add('ct'); z.append(p); finir = pr._plein.dessiner(p); return; }
    if (x.matches?.('svg')) { const c = x.cloneNode(true); c.removeAttribute('style'); boite('').append(c); }
  }
  /* Un simple toucher ouvre ; faire glisser le doigt sert toujours à lire les prix. */
  const CIBLE = '.bou:not(.vide),svg[data-gc],.prog,svg[data-plein]'; let bas = null;
  addEventListener('pointerdown', e => { bas = [e.clientX, e.clientY, Date.now()]; }, { passive: true });
  document.addEventListener('click', e => {
    if (e.target.closest('#grandc') || typeof S !== 'object' || !S) return; const bt = e.target.closest('[data-plein-ici]'), z = bt ? bt.closest('.zc,.jg,.sc')?.querySelector(CIBLE) : e.target.closest(CIBLE);
    if (!z || !bt && (e.target.closest('button,a') || bas && (Math.hypot(e.clientX - bas[0], e.clientY - bas[1]) > 8 || Date.now() - bas[2] > 500))) return; e.stopPropagation(); ouvrir(z);
  });
  addEventListener('resize', () => { if (d?.open && !tic && d.querySelector('svg[data-gc]')) { const s = d.querySelector('svg[data-gc]'); setTimeout(() => courbe(s), 60); } });
  const bouton = '<button class="rond gp-b" data-plein-ici aria-label="Plein écran"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 15v5h-5M15 4h5v5M9 20H4v-5"/></svg></button>';
  return { ouvrir, deplacer, bouton };
})();
