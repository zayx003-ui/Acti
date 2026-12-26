/* Les mini-jeux de Pépite. Les points sont pour s'amuser : ils ne s'achètent pas et ne valent rien en argent. */
import { esc } from './ui.js';
const $ = (s, e) => e.querySelector(s), CLE = 'acti.jeux', VIDE = () => ({ pts: 0, top: {}, tenues: [], porte: '' });
const lire = () => { try { return { ...VIDE(), ...JSON.parse(localStorage.getItem(CLE) || '{}') }; } catch { return VIDE(); } };
const garder = d => { try { localStorage.setItem(CLE, JSON.stringify(d)); } catch { /* sans mémoire */ } };
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim(), pl = (n, m) => `${n} ${m}${n > 1 ? 's' : ''}`;
const JEUX = {
  pieces: { nom: 'Pluie de pièces', dit: 'Glisse ton doigt. Attrape les pièces, évite les bougies rouges.', icone: '<circle cx="24" cy="28" r="13"/><circle cx="24" cy="28" r="7"/><path d="M12 5v6M24 3v6M36 5v6"/>' },
  courbe: { nom: 'Haut ou bas\u00a0?', dit: 'Dix vraies courbes du passé. Rien à voir avec ton argent.', icone: '<path d="M5 34l10-11 8 6 8-9"/><path d="M31 20l10-9M31 20l10 11" stroke-dasharray="3 4"/>' },
  memory: { nom: 'Memory crypto', dit: 'Retrouve les six paires en peu de coups.', icone: '<rect x="6" y="8" width="16" height="22" rx="3"/><rect x="26" y="18" width="16" height="22" rx="3"/>' },
  course: { nom: 'Course de Pépite', dit: 'Touche pour sauter. Une deuxième fois en l’air : double saut.', icone: '<path d="M5 40h38M13 40V28h7v12M30 40V20h7v20"/><path d="M8 18q9-13 18-3" stroke-dasharray="3 4"/>' },
};
const TENUES = [['noeud', 'Nœud papillon', 60], ['casquette', 'Casquette', 120], ['lunettes', 'Lunettes de soleil', 180], ['casque', 'Casque audio', 260], ['chapeau', 'Haut-de-forme', 380], ['cape', 'Cape de héros', 520], ['aureole', 'Auréole', 700], ['couronne', 'Couronne', 1000]];

/* Pépite sur un canevas : mêmes morceaux que dans l'appli, visage dessiné par-dessus. */
const IMG = {};
const charger = () => { for (const n of ['piedg', 'piedd', 'antenne', 'corps', 'brasg', 'brasd']) if (!IMG[n]) { IMG[n] = new Image(); IMG[n].src = `js/pepite/${n}.webp`; } };
function pepite(x, cx, bas, h, { t = 0, joie, triste, saut, court } = {}) {
  const k = h / 124.6, g = cx - 49.4 * k, y0 = bas - h * .985, pas = court ? Math.sin(t / 55) * .3 : 0;
  const im = (n, a, px, py) => { const i = IMG[n]; if (!i?.naturalWidth) return; x.save(); x.translate(g + px * k, y0 + py * k); x.rotate(a); x.drawImage(i, -px * k, -py * k, 98.7 * k, h); x.restore(); };
  im('piedg', pas, 40, 108); im('piedd', -pas, 58, 108); im('antenne', Math.sin(t / 300) * .08, 42, 27); im('corps', 0, 0, 0); im('brasg', saut ? 1.2 : -pas, 20, 78); im('brasd', saut ? -1.2 : pas, 78, 78);
  const ox = cx, oy = y0 + 54 * k; x.strokeStyle = x.fillStyle = '#ffd980'; x.lineWidth = 3 * k; x.lineCap = 'round';
  for (const s of [-1, 1]) { const ex = ox + s * 11.5 * k; x.beginPath(); if (joie) { x.arc(ex, oy + 2 * k, 5 * k, Math.PI, 0); x.stroke(); } else { x.roundRect(ex - 4.3 * k, oy - (triste ? 1 : 4) * k, 8.6 * k, (triste ? 5 : 9) * k, 2.5 * k); x.fill(); } }
  x.beginPath(); if (triste) x.arc(ox, oy + 18 * k, 5 * k, Math.PI * 1.2, Math.PI * 1.8); else x.arc(ox, oy + 8 * k, 6 * k, Math.PI * .22, Math.PI * .78); x.stroke();
}
const piece = (x, cx, cy, r, t = 0) => { x.save(); x.translate(cx, cy); x.scale(Math.abs(Math.cos(t / 260)) * .75 + .25, 1); x.fillStyle = '#ffd24a'; x.strokeStyle = '#a8741d'; x.lineWidth = 2; x.beginPath(); x.arc(0, 0, r, 0, 7); x.fill(); x.stroke(); x.beginPath(); x.arc(0, 0, r * .58, 0, 7); x.stroke(); x.restore(); };
const bougie = (x, cx, haut, w, h, c) => { x.strokeStyle = x.fillStyle = c; x.lineWidth = 2.5; x.beginPath(); x.moveTo(cx, haut - 9); x.lineTo(cx, haut + h); x.stroke(); x.beginPath(); x.roundRect(cx - w / 2, haut, w, h, 3); x.fill(); };

/* Boucle commune : horloge bornée, pause si l'appli passe derrière, arrêt propre quand on quitte. */
function scene(zone, H, tour) {
  const c = document.createElement('canvas'); c.style.height = H + 'px'; zone.append(c);
  const r = Math.min(devicePixelRatio || 1, 2.5), W = c.clientWidth, x = c.getContext('2d'); c.width = W * r; c.height = H * r; let vu = 0, id, vie = true;
  const f = t => { if (!vie) return; const dt = vu ? Math.min(40, t - vu) : 16; vu = t; x.setTransform(r, 0, 0, r, 0, 0); x.clearRect(0, 0, W, H); tour(x, dt, t, W); if (vie) id = requestAnimationFrame(f); };
  id = requestAnimationFrame(f); return { c, W, stop() { vie = false; cancelAnimationFrame(id); } };
}
const hauteur = m => Math.max(280, Math.min(m, innerHeight - 400));

function pieces(zone, fini, hud) {
  const H = hauteur(500), rouge = css('--down'), sol = css('--line'); let px, cible, l = [], pts = 0, vies = 3, temps = 0, proch = 500, humeur = 0, fin = false, tm;
  const s = scene(zone, H, (x, dt, t, W) => {
    px ??= cible ??= W / 2; temps += dt; proch -= dt; const v = .13 + Math.min(.24, temps / 260000);
    if (proch < 0 && !fin) { proch = Math.max(300, 820 - temps / 110); const m = Math.random(); l.push({ x: 22 + Math.random() * (W - 44), y: -24, k: m < .28 + Math.min(.2, temps / 220000) ? 'b' : m > .95 ? 'e' : 'p', v: v * (.85 + Math.random() * .4) }); }
    const ecart = cible - px; px += ecart * Math.min(1, dt / 70); humeur = Math.max(0, humeur - dt);
    x.strokeStyle = sol; x.lineWidth = 2; x.beginPath(); x.moveTo(0, H - 8); x.lineTo(W, H - 8); x.stroke();
    l = l.filter(o => {
      if (!fin) o.y += o.v * dt;
      if (!fin && o.y > H - 88 && o.y < H - 12 && Math.abs(o.x - px) < 33) {
        if (o.k === 'b') { vies--; humeur = 0; window.PEPITE?.son('triste'); window.PEPITE?.vibre(40); if (!vies) { fin = true; tm = setTimeout(() => fini(pts), 700); } } else { pts += o.k === 'e' ? 5 : 1; humeur = 500; window.PEPITE?.son('note'); }
        hud(pl(pts, 'point'), vies); return false; }
      if (o.k === 'b') bougie(x, o.x, o.y - 16, 15, 32, rouge); else if (o.k === 'e') { x.fillStyle = '#7fd4ff'; x.beginPath(); x.moveTo(o.x, o.y - 14); x.lineTo(o.x + 12, o.y); x.lineTo(o.x, o.y + 14); x.lineTo(o.x - 12, o.y); x.fill(); } else piece(x, o.x, o.y, 13, t + o.x * 9);
      return o.y < H + 30; });
    pepite(x, px, H - 8, 78, { t, joie: humeur > 0, triste: fin, court: Math.abs(ecart) > 4 });
  });
  const borne = v => Math.max(30, Math.min(s.W - 30, v)); s.c.onpointerdown = s.c.onpointermove = e => { cible = borne(e.clientX - s.c.getBoundingClientRect().left); };
  const k = e => { if (e.key === 'ArrowLeft') cible = borne(cible - 60); if (e.key === 'ArrowRight') cible = borne(cible + 60); }; addEventListener('keydown', k); hud('0 point', 3);
  return () => { s.stop(); clearTimeout(tm); removeEventListener('keydown', k); };
}

function course(zone, fini, hud) {
  const H = hauteur(340), sol = H - 26, rouge = css('--down'), ligne = css('--line'), fond = css('--grid'), X = 64; let y = 0, vy = 0, sauts = 0, obs = [], or = [], d = 0, pts = 0, gagne = 0, proch = 1300, fin = false, joie = 0, tm;
  const s = scene(zone, H, (x, dt, t, W) => {
    const v = fin ? 0 : .2 + Math.min(.2, d / 90000); d += v * dt; vy += .0021 * dt; y = Math.min(0, y + vy * dt); if (y === 0 && vy > 0) { vy = 0; sauts = 0; } joie = Math.max(0, joie - dt); proch -= v * dt * 4;
    if (proch < 0 && !fin) { proch = 1150 + Math.random() * 1000; const h = 28 + Math.random() * 32; obs.push({ x: W + 30, h }); if (Math.random() < .7) or.push({ x: W + 30 + (Math.random() < .5 ? 0 : 95), y: sol - h - 40 - Math.random() * 24 }); }
    x.strokeStyle = fond; x.lineWidth = 3; x.beginPath(); for (let q = -4; q < W + 12; q += 8) { const m = q + d * .25; x.lineTo(q, H * .42 + Math.sin(m / 47) * 26 + Math.sin(m / 19) * 9); } x.stroke();
    x.strokeStyle = ligne; x.lineWidth = 2; x.beginPath(); x.moveTo(0, sol); x.lineTo(W, sol); x.stroke();
    obs = obs.filter(o => { o.x -= v * dt; bougie(x, o.x, sol - o.h, 20, o.h, rouge); if (!fin && Math.abs(o.x - X) < 26 && y > 8 - o.h) { fin = true; window.PEPITE?.son('triste'); window.PEPITE?.vibre(50); tm = setTimeout(() => fini(pts), 800); } return o.x > -40; });
    or = or.filter(o => { o.x -= v * dt; if (!fin && Math.abs(o.x - X) < 30 && Math.abs(o.y - (sol + y - 38)) < 44) { gagne += 3; joie = 450; window.PEPITE?.son('note'); return false; } piece(x, o.x, o.y, 11, t); return o.x > -30; });
    const p = Math.floor(d / 160) + gagne; if (p !== pts) { pts = p; hud(pl(pts, 'point')); }
    pepite(x, X, sol + y + 2, 74, { t, court: y === 0 && !fin, saut: y < 0, joie: joie > 0, triste: fin });
  });
  const saute = () => { if (fin || sauts > 1) return; vy = sauts ? -.6 : -.72; sauts++; window.PEPITE?.son('pop'); }; s.c.onpointerdown = saute;
  const k = e => { if (e.key === ' ' || e.key === 'ArrowUp') { e.preventDefault(); saute(); } }; addEventListener('keydown', k); hud('0 point');
  return () => { s.stop(); clearTimeout(tm); removeEventListener('keydown', k); };
}

function memory(zone, fini, hud) {
  const SY = [['BTC', '#f0a03c'], ['ETH', '#8c9bea'], ['SOL', '#b48cf5'], ['XRP', '#7fb6d6'], ['ADA', '#7ba0f0'], ['DOGE', '#d6bd5a']], j = [...SY, ...SY].map(c => ({ c, r: Math.random() })).sort((a, b) => a.r - b.r).map(x => x.c); let ouv = [], ok = 0, coups = 0, bloque = false, tm;
  zone.innerHTML = `<div class="mem">${j.map((c, i) => `<button data-c="${i}" aria-label="Carte ${i + 1}"><span class="dos">?</span><span class="face" style="background:${c[1]}">${c[0]}</span></button>`).join('')}</div>`; hud('0 coup');
  zone.onclick = e => { const b = e.target.closest('[data-c]'); if (!b || bloque || b.classList.contains('vue')) return; b.classList.add('vue'); b.setAttribute('aria-label', j[b.dataset.c][0]); ouv.push(b); window.PEPITE?.son('pop'); if (ouv.length < 2) return; hud(pl(++coups, 'coup')); const [a, z] = ouv; ouv = [];
    if (j[a.dataset.c] === j[z.dataset.c]) { a.classList.add('bon'); z.classList.add('bon'); window.PEPITE?.son('note'); if (++ok === 6) tm = setTimeout(() => fini(Math.max(5, 46 - 2 * coups), `Terminé en ${pl(coups, 'coup')}.`), 700); return; }
    bloque = true; tm = setTimeout(() => { for (const q of [a, z]) { q.classList.remove('vue'); q.setAttribute('aria-label', `Carte ${+q.dataset.c + 1}`); } bloque = false; }, 850); };
  return () => { clearTimeout(tm); zone.onclick = null; };
}

function courbe(zone, fini, hud, ctx) {
  let n = 0, bon = 0, donnees = [], q, tm, mort = false; const S = ctx().S;
  zone.innerHTML = '<i class="os" style="display:block;height:260px"></i>';
  Promise.all([...S.univers].sort(() => Math.random() - .5).slice(0, 6).map(c => fetch(`bougies/${c}.json?${S.now}`).then(r => r.ok ? r.json() : null).then(b => b && { c, h: b.h.map(z => z[4]) }).catch(() => null))).then(l => { if (mort) return; donnees = l.filter(x => x?.h.length > 80); if (donnees.length) suite(); else zone.innerHTML = '<p>Les courbes arrivent au prochain passage du bot.</p>'; });
  const dessin = (p, a, fin) => { const t = [...p, ...a], b = Math.min(...(fin ? t : p)), z = Math.max(...(fin ? t : p)), X = i => 4 + i / (t.length - 1) * 332, Y = v => 12 + (z - v) / (z - b || 1) * 196, tr = (l, o) => l.map((v, i) => `${i ? 'L' : 'M'}${X(i + o).toFixed(1)} ${Y(v).toFixed(1)}`).join(''), k = p.length - 1;
    return `<svg viewBox="0 0 340 220" role="img" aria-label="Courbe à deviner"><rect x="${X(k)}" y="0" width="${340 - X(k)}" height="220" fill="var(--raise)" opacity=".6"/><path d="${tr(p, 0)}" fill="none" stroke="var(--accent)" stroke-width="2.6" stroke-linejoin="round"/>${fin ? `<path d="${tr([p.at(-1), ...a], k)}" fill="none" stroke="var(--${a.at(-1) > p.at(-1) ? 'up' : 'down'})" stroke-width="3" stroke-linejoin="round"/>` : `<text x="${(X(k) + 340) / 2}" y="122" font-size="34" text-anchor="middle" fill="var(--mut)">?</text>`}</svg>`; };
  function suite() {
    if (n >= 10) { fini(bon * 4, `${bon} sur 10. Au hasard, on en a 5 en moyenne : personne ne devine le marché à coup sûr.`); return; }
    n++; let d, p, a, g = 0; do { d = donnees[Math.random() * donnees.length | 0]; const i = Math.random() * (d.h.length - 54) | 0; p = d.h.slice(i, i + 42); a = d.h.slice(i + 42, i + 54); } while (++g < 60 && Math.abs(a.at(-1) / p.at(-1) - 1) < .004); q = { p, a, fait: false }; hud(`${n} sur 10`, null, pl(bon, 'bonne') + (bon > 1 ? ' réponses' : ' réponse'));
    zone.innerHTML = `<p class="mut">${esc(d.c)}, 42 heures du passé. Et les 12 suivantes&nbsp;?</p><div class="gr">${dessin(p, a)}</div><div class="deux"><button class="primary" data-g="1">Ça monte</button><button class="primary" data-g="0">Ça baisse</button></div><p class="verdict" role="status">&nbsp;</p>`; }
  zone.onclick = e => { const b = e.target.closest('[data-g]'); if (!b || !q || q.fait) return; q.fait = true; const v = 100 * (q.a.at(-1) / q.p.at(-1) - 1), juste = (b.dataset.g === '1') === v > 0; if (juste) bon++; $('.gr', zone).innerHTML = dessin(q.p, q.a, 1); $('.verdict', zone).innerHTML = `<b class="${juste ? 'up' : 'down'}">${juste ? 'Bien vu' : 'Raté'}</b> : ${v > 0 ? '+' : ''}${v.toFixed(1).replace('.', ',')} %`; window.PEPITE?.son(juste ? 'note' : 'triste'); for (const z of zone.querySelectorAll('[data-g]')) z.disabled = true; tm = setTimeout(suite, 1900); };
  return () => { mort = true; clearTimeout(tm); zone.onclick = null; };
}
const LANCE = { pieces, courbe, memory, course };

export function jeux(el, ctx) {
  let stop = null, d = lire(); charger();
  const corps = document.querySelector('#pepite svg')?.outerHTML || '';
  const quitter = () => { stop?.(); stop = null; window.PEPITE?.masquer(false); };
  function menu() {
    quitter(); d = lire();
    el.innerHTML = `<section class="card jx"><div class="pts-l"><h2>Mes points</h2><b>${d.pts}</b></div><div class="jeux">${Object.entries(JEUX).map(([k, j]) => `<button data-j="${k}"><svg viewBox="0 0 48 48" aria-hidden="true">${j.icone}</svg><b>${j.nom}</b><small class="mut">${d.top[k]?.length ? `Record : ${d.top[k][0].s}` : 'À découvrir'}</small></button>`).join('')}</div></section>
<section class="card"><h2>Les tenues de Pépite</h2><div class="tenues">${TENUES.map(([k, n, p]) => { const a = d.tenues.includes(k), m = d.porte === k; return `<button data-tn="${k}" aria-pressed="${m}" ${!a && d.pts < p ? 'disabled' : ''}><span class="pep fige ${k === 'lunettes' ? 'lunettes' : ''}" data-t="${k}">${corps}</span><b>${n}</b><small class="mut">${m ? 'Portée' : a ? 'Mettre' : `${p} points`}</small></button>`; }).join('')}</div><p class="small mut">Les points se gagnent en jouant. Ils ne valent rien en argent.</p></section>
<section class="card"><h2>Mes records</h2>${Object.entries(JEUX).map(([k, j]) => `<div class="rec"><b>${j.nom}</b><span>${d.top[k]?.length ? d.top[k].map(r => `${r.s} <small class="mut">${new Date(r.t).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })}</small>`).join('') : '<small class="mut">Aucun</small>'}</span></div>`).join('')}</section>`;
  }
  function jouer(k) {
    stop?.(); window.PEPITE?.masquer(true); el.innerHTML = `<section class="card jx"><div class="pts-l"><h2>${JEUX[k].nom}</h2><button class="ghost" data-menu>Quitter</button></div><div class="hud"><b></b><span></span></div><div class="zone"></div><p class="small mut">${JEUX[k].dit}</p></section>`; scrollTo(0, 0);
    const hud = (t, v, droite = '') => { const h = $('.hud', el); if (!h) return; h.firstChild.textContent = t; h.lastChild.innerHTML = v == null ? droite : `<span role="img" aria-label="${pl(v, 'vie')}">${[0, 1, 2].map(i => `<i class="${i < v ? 'v' : ''}"></i>`).join('')}</span>`; };
    stop = LANCE[k]($('.zone', el), (s, mot) => fin(k, s, mot), hud, ctx);
  }
  function fin(k, s, mot) {
    quitter(); d = lire(); const record = s > 0 && s > (d.top[k]?.[0]?.s ?? 0), avant = d.pts; d.pts += s; if (s) d.top[k] = [...(d.top[k] || []), { s, t: Date.now() }].sort((a, b) => b.s - a.s).slice(0, 3); garder(d);
    if (record) { window.PEPITE?.jouer('gagne'); window.PEPITE?.son('gagne'); }
    const neuve = TENUES.find(([n, , p]) => !d.tenues.includes(n) && avant < p && d.pts >= p);
    el.innerHTML = `<section class="card jx bilan"><h2>${record ? 'Nouveau record !' : 'Partie finie'}</h2><b class="gros">+${s}</b><p>${mot ? esc(mot) + '<br>' : ''}Tu as ${pl(d.pts, 'point')}.</p>${neuve ? `<p>Tu peux prendre : <b>${neuve[1]}</b>.</p>` : ''}<div class="deux"><button class="primary" data-j="${k}">Rejouer</button><button class="ghost" data-menu>Menu</button></div></section>`; scrollTo(0, 0);
  }
  el.onclick = e => {
    const b = e.target.closest('button'), z = b?.dataset; if (!b) return;
    if (z.j) jouer(z.j); else if ('menu' in z) menu(); else if (z.tn) {
      d = lire(); const t = TENUES.find(x => x[0] === z.tn); if (!d.tenues.includes(t[0])) { if (d.pts < t[2]) return; d.pts -= t[2]; d.tenues.push(t[0]); d.porte = t[0]; window.PEPITE?.son('gagne'); } else d.porte = d.porte === t[0] ? '' : t[0];
      garder(d); const { S, mode } = ctx(); window.VIE?.habiller(S, mode); window.PEPITE?.jouer('danse'); const y = scrollY; menu(); scrollTo(0, y); }
  };
  menu(); return { fin: quitter };
}
