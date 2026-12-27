/* Les mini-jeux de Pépite. Les points sont pour s'amuser : ils ne s'achètent pas et ne valent rien en argent. */
import { esc } from './ui.js';
const $ = (s, e) => e.querySelector(s), CLE = 'acti.jeux', VIDE = () => ({ pts: 0, top: {}, tenues: [], porte: '' });
const lire = () => { try { return { ...VIDE(), ...JSON.parse(localStorage.getItem(CLE) || '{}') }; } catch { return VIDE(); } };
const garder = d => { try { localStorage.setItem(CLE, JSON.stringify(d)); } catch { /* sans mémoire */ } };
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim(), pl = (n, m) => `${n} ${m}${n > 1 ? 's' : ''}`;
/* Hasard : normal, ou tiré d'une graine pour que le défi du jour soit la même partie pour tous. */
let alea = Math.random; const graine = n => () => { n = n + 0x6D2B79F5 | 0; let t = Math.imul(n ^ n >>> 15, 1 | n); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const NIV = { facile: ['Facile', .78, .7], normal: ['Normal', 1, 1], fou: ['Fou', 1.35, 1.5] }; let F = 1;
const jourNo = () => { const d = new Date(); return Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 864e5); };
const JEUX = {
  briques: { nom: 'Casse-briques', dit: 'Glisse ton doigt pour renvoyer la pièce.', icone: '<rect x="5" y="7" width="11" height="7" rx="2"/><rect x="19" y="7" width="11" height="7" rx="2"/><rect x="33" y="7" width="10" height="7" rx="2"/><rect x="12" y="17" width="11" height="7" rx="2"/><circle cx="29" cy="30" r="4"/><path d="M14 41h20"/>' },
  fusee: { nom: 'Fusée Pépite', dit: 'Maintiens le doigt pour monter, lâche pour descendre.', icone: '<path d="M24 5q9 9 9 21l-3 6H18l-3-6q0-12 9-21zM15 26l-6 7h9M33 26l6 7h-9M22 37v6M26 37v4"/><circle cx="24" cy="20" r="3.500"/>' },
  tour: { nom: 'Tour de pièces', dit: 'Touche pour poser. Vise bien : ce qui dépasse tombe.', icone: '<rect x="12" y="35" width="24" height="7" rx="3"/><rect x="14" y="26" width="22" height="7" rx="3"/><rect x="13" y="17" width="20" height="7" rx="3"/><rect x="22" y="7" width="20" height="7" rx="3" stroke-dasharray="3 3"/>' },
  deuxmille: { nom: '2048 crypto', dit: 'Glisse : deux pièces pareilles fusionnent. Vise le Bitcoin.', icone: '<rect x="6" y="6" width="17" height="17" rx="4"/><rect x="26" y="6" width="17" height="17" rx="4"/><rect x="6" y="26" width="17" height="17" rx="4"/><path d="M34 29v12M28 35h12"/>' },
  peche: { nom: 'Pêche aux pièces', dit: 'Touche pour lancer la ligne. 60 secondes.', icone: '<path d="M8 40L34 8v18"/><path d="M34 26q0 9-6 9t-6-6"/><path d="M4 43q5-4 10 0t10 0 10 0 10 0"/>' },
  pieces: { nom: 'Pluie de pièces', dit: 'Glisse ton doigt. Attrape les pièces, évite les bougies rouges.', icone: '<circle cx="24" cy="28" r="13"/><circle cx="24" cy="28" r="7"/><path d="M12 5v6M24 3v6M36 5v6"/>' },
  courbe: { nom: 'Haut ou bas\u00a0?', dit: 'Dix vraies courbes du passé. Rien à voir avec ton argent.', icone: '<path d="M5 34l10-11 8 6 8-9"/><path d="M31 20l10-9M31 20l10 11" stroke-dasharray="3 4"/>' },
  memory: { nom: 'Memory crypto', dit: 'Retrouve les six paires en peu de coups.', icone: '<rect x="6" y="8" width="16" height="22" rx="3"/><rect x="26" y="18" width="16" height="22" rx="3"/>' },
  course: { nom: 'Course de Pépite', dit: 'Touche pour sauter. Une deuxième fois en l’air : double saut.', icone: '<path d="M5 40h38M13 40V28h7v12M30 40V20h7v20"/><path d="M8 18q9-13 18-3" stroke-dasharray="3 4"/>' },
};
const TENUES = [['noeud', 'Nœud papillon', 60], ['casquette', 'Casquette', 120], ['marseille', 'Écharpe de Marseille', 150], ['lunettes', 'Lunettes de soleil', 180], ['plage', 'Tenue de plage', 220], ['casque', 'Casque audio', 260], ['labo', 'Laborantin', 320], ['chapeau', 'Haut-de-forme', 380], ['pirate', 'Pirate', 450], ['cape', 'Cape de héros', 520], ['aureole', 'Auréole', 700], ['espace', 'Astronaute', 850], ['couronne', 'Couronne', 1000], ...window.AMIS.TENUES].sort((a, b) => a[2] - b[2]);
const TEINTES = [['bleu', 'Saphir', 200], ['vert', 'Émeraude', 200], ['rose', 'Rubis rose', 300], ['nuit', 'Onyx', 500], ...window.AMIS.MATIERES];
const DECORS = [['etoiles', 'Ciel étoilé', 100], ['couchant', 'Coucher de soleil', 160], ['mer', 'Fond marin', 220], ['neon', 'Ville néon', 300]];
const FOND = { etoiles: ['#0a0f24', '#1a1440'], couchant: ['#2a1330', '#7a3b2a'], mer: ['#062530', '#0b4a55'], neon: ['#14071f', '#321052'] };
function decor(x, W, H, t) {
  const k = lire2().decor; if (!FOND[k]) return; const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, FOND[k][0]); g.addColorStop(1, FOND[k][1]); x.fillStyle = g; x.fillRect(0, 0, W, H); x.save(); x.globalAlpha = .5;
  if (k === 'etoiles') for (let i = 0; i < 34; i++) { x.globalAlpha = .25 + .35 * Math.abs(Math.sin(t / 900 + i)); x.fillStyle = '#fff'; x.fillRect((i * i * 37 + i * 97) % W, (i * i * 53 + i * 41) % H, 2, 2); }
  else if (k === 'couchant') { x.fillStyle = '#ffb35c'; x.beginPath(); x.arc(W * .7, H * .72, 46, 0, 7); x.fill(); }
  else if (k === 'mer') { x.strokeStyle = '#9fe3ea'; for (let i = 0; i < 9; i++) { x.globalAlpha = .3; x.beginPath(); x.arc((i * 83 + 20) % W, H - (t / 30 + i * 70) % H, 3 + i % 4, 0, 7); x.stroke(); } }
  else { x.fillStyle = '#c04bff'; for (let i = 0; i < 12; i++) { const h = 40 + i * 53 % 110; x.globalAlpha = .22; x.fillRect(i * W / 12, H - h, W / 12 - 5, h); } } x.restore();
}

const TF = { bleu: 'hue-rotate(165deg) saturate(1.1)', vert: 'hue-rotate(85deg)', rose: 'hue-rotate(-65deg) saturate(1.3)', nuit: 'grayscale(1) brightness(.62)' }; let _l, _t = 0; const lire2 = () => { if (Date.now() - _t > 1000) { _l = lire(); _t = Date.now(); } return _l; };
/* Pépite sur un canevas : mêmes morceaux que dans l'appli, visage dessiné par-dessus. */
const IMG = {};
const charger = () => { for (const n of ['piedg', 'piedd', 'antenne', 'corps', 'brasg', 'brasd']) if (!IMG[n]) { IMG[n] = new Image(); IMG[n].src = `js/pepite/${n}.webp`; } };
function pepite(x, cx, bas, h, { t = 0, joie, triste, saut, court } = {}) {
  const k = h / 124.6, g = cx - 49.4 * k, y0 = bas - h * .985, pas = court ? Math.sin(t / 55) * .3 : 0;
  const im = (n, a, px, py) => { const i = IMG[n]; if (!i?.naturalWidth) return; x.save(); if (TF[lire2().teinte]) x.filter = TF[lire2().teinte]; x.translate(g + px * k, y0 + py * k); x.rotate(a); x.drawImage(i, -px * k, -py * k, 98.7 * k, h); x.restore(); };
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
  const f = t => { if (!vie) return; const dt = vu ? Math.min(40, t - vu) : 16; vu = t; x.setTransform(r, 0, 0, r, 0, 0); x.clearRect(0, 0, W, H); decor(x, W, H, t); tour(x, dt, t, W); if (vie) id = requestAnimationFrame(f); };
  id = requestAnimationFrame(f); return { c, W, stop() { vie = false; cancelAnimationFrame(id); } };
}
const hauteur = m => Math.max(280, Math.min(m, innerHeight - 400));

function pieces(zone, fini, hud) {
  const H = hauteur(500), rouge = css('--down'), sol = css('--line'); let px, cible, l = [], pts = 0, vies = 3, temps = 0, proch = 500, humeur = 0, fin = false, tm;
  const s = scene(zone, H, (x, dt, t, W) => {
    px ??= cible ??= W / 2; temps += dt; proch -= dt; const v = (.13 + Math.min(.24, temps / 260000)) * F;
    if (proch < 0 && !fin) { proch = Math.max(300, 820 - temps / 110); const m = alea(); l.push({ x: 22 + alea() * (W - 44), y: -24, k: m < .28 + Math.min(.2, temps / 220000) ? 'b' : m > .95 ? 'e' : 'p', v: v * (.85 + alea() * .4) }); }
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
    const v = fin ? 0 : (.2 + Math.min(.2, d / 90000)) * (F > 1 ? 1.18 : F < 1 ? .85 : 1); d += v * dt; vy += .0021 * dt; y = Math.min(0, y + vy * dt); if (y === 0 && vy > 0) { vy = 0; sauts = 0; } joie = Math.max(0, joie - dt); proch -= v * dt * 4;
    if (proch < 0 && !fin) { proch = 1150 + alea() * 1000; const h = 28 + alea() * 32; obs.push({ x: W + 30, h }); if (alea() < .7) or.push({ x: W + 30 + (alea() < .5 ? 0 : 95), y: sol - h - 40 - alea() * 24 }); }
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
  const SY = [['BTC', '#f0a03c'], ['ETH', '#8c9bea'], ['SOL', '#b48cf5'], ['XRP', '#7fb6d6'], ['ADA', '#7ba0f0'], ['DOGE', '#d6bd5a']], j = [...SY, ...SY].map(c => ({ c, r: alea() })).sort((a, b) => a.r - b.r).map(x => x.c); let ouv = [], ok = 0, coups = 0, bloque = false, tm;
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

/* --- casse-briques --- */
function briques(zone, fini, hud) {
  const H = hauteur(500), rouge = css('--down'), or = '#ffd24a'; let px, vies = 3, pts = 0, niv = 1, b, br = [], tm, fin = false, joie = 0, colle = true;
  const mur = W => { br = []; const n = 6, w = (W - 20) / n; for (let l = 0; l < Math.min(7, 3 + niv); l++) for (let c = 0; c < n; c++) { const m = alea(); if (m > .1) br.push({ x: 10 + c * w + 3, y: 34 + l * 24, w: w - 6, h: 18, k: m > .92 ? 'o' : 'r' }); } }, poser = W => { b = { x: W / 2, y: H - 108, vx: (alea() < .5 ? -1 : 1) * .11 * F, vy: -.24 * F * (1 + .07 * (niv - 1)) }; colle = true; };
  const s = scene(zone, H, (x, dt, t, W) => {
    if (px == null) { px = W / 2; mur(W); poser(W); } joie = Math.max(0, joie - dt);
    if (colle) { b.x = px; b.y = H - 104; } else if (!fin) for (let e = 0; e < 3; e++) {
      const d = dt / 3; b.x += b.vx * d; b.y += b.vy * d; if (b.x < 9 && b.vx < 0 || b.x > W - 9 && b.vx > 0) b.vx *= -1; if (b.y < 9 && b.vy < 0) b.vy *= -1;
      if (b.vy > 0 && b.y > H - 96 && b.y < H - 74 && Math.abs(b.x - px) < 46) { const v = Math.hypot(b.vx, b.vy), a = (b.x - px) / 46 * 1.05; b.vx = v * Math.sin(a); b.vy = -v * Math.cos(a); window.PEPITE?.son('pop'); }
      const i = br.findIndex(q => b.x > q.x - 8 && b.x < q.x + q.w + 8 && b.y > q.y - 8 && b.y < q.y + q.h + 8);
      if (i >= 0) { const q = br[i]; if (b.x < q.x || b.x > q.x + q.w) b.vx = Math.abs(b.vx) * (b.x < q.x ? -1 : 1); else b.vy = Math.abs(b.vy) * (b.y < q.y + q.h / 2 ? -1 : 1); br.splice(i, 1); pts += q.k === 'o' ? 5 : 1; joie = 300; window.PEPITE?.son('note'); hud(pl(pts, 'point'), vies); if (!br.length) { niv++; mur(W); poser(W); } }
      if (b.y > H + 12) { vies--; hud(pl(pts, 'point'), vies); window.PEPITE?.son('triste'); window.PEPITE?.vibre(40); if (!vies) { fin = true; tm = setTimeout(() => fini(pts, `Niveau ${niv}.`), 600); } else poser(W); break; }
    }
    for (const q of br) { x.fillStyle = q.k === 'o' ? or : rouge; x.beginPath(); x.roundRect(q.x, q.y, q.w, q.h, 5); x.fill(); }
    x.fillStyle = css('--accent'); x.beginPath(); x.roundRect(px - 42, H - 86, 84, 9, 5); x.fill(); pepite(x, px, H - 4, 72, { t, joie: joie > 0, triste: fin, saut: true }); if (!fin) piece(x, b.x, b.y, 8, 0);
  });
  const va = e => { px = Math.max(44, Math.min(s.W - 44, e.clientX - s.c.getBoundingClientRect().left)); }; s.c.onpointermove = va; s.c.onpointerdown = va; s.c.onpointerup = () => { colle = false; };
  const k = e => { if (e.key === 'ArrowLeft') px = Math.max(44, px - 40); if (e.key === 'ArrowRight') px = Math.min(s.W - 44, px + 40); if (e.key === ' ') { e.preventDefault(); colle = false; } }; addEventListener('keydown', k); hud('0 point', 3);
  return () => { s.stop(); clearTimeout(tm); removeEventListener('keydown', k); };
}
/* --- fusée --- */
function fusee(zone, fini, hud) {
  const H = hauteur(440), rouge = css('--down'), vert = css('--up'); let y = H * .4, vy = 0, appui = false, parti = false, l = [], or = [], proch = 0, pts = 0, fin = false, tm, joie = 0, d = 0;
  const s = scene(zone, H, (x, dt, t, W) => {
    const v = fin || !parti ? 0 : (.15 + Math.min(.13, d / 160000)) * F, X = W * .26, trou = Math.max(146, 206 - d / 600); if (parti && !fin) { d += v * dt; vy += (appui ? -.0009 : .00075) * dt; vy = Math.max(-.27, Math.min(.3, vy)); y += vy * dt; } joie = Math.max(0, joie - dt); proch -= v * dt;
    if (parti && proch < 0) { proch = 205; const c = d < 250 ? H / 2 : trou / 2 + 14 + alea() * (H - trou - 28); l.push({ x: W + 30, a: c - trou / 2, b: c + trou / 2, ok: false }); if (alea() < .6) or.push({ x: W + 30 + 102, y: 40 + alea() * (H - 80) }); }
    l = l.filter(o => { o.x -= v * dt; for (const [h0, h1, c] of [[0, o.a, vert], [o.b, H, rouge]]) { x.fillStyle = c; x.beginPath(); x.roundRect(o.x - 17, h0 - 6, 34, h1 - h0 + 12, 8); x.fill(); } if (!fin && Math.abs(o.x - X) < 34 && (y - 24 < o.a || y + 27 > o.b)) mort(); if (!o.ok && o.x < X) { o.ok = true; pts += 2; hud(pl(pts, 'point')); } return o.x > -40; });
    or = or.filter(o => { o.x -= v * dt; if (Math.abs(o.x - X) < 30 && Math.abs(o.y - y) < 38) { pts += 3; joie = 450; hud(pl(pts, 'point')); window.PEPITE?.son('note'); return false; } piece(x, o.x, o.y, 11, t); return o.x > -30; });
    if (!fin && (y < 20 || y > H - 20)) mort();
    s.c.etat = [y, vy, (l.find(o => o.x > X - 34) || { a: 0, b: H }).a / 2 + (l.find(o => o.x > X - 34) || { a: 0, b: H }).b / 2];
    x.save(); x.translate(X, y); x.rotate(Math.max(-.35, Math.min(.45, vy))); if (appui && !fin) { x.fillStyle = '#f0892f'; x.beginPath(); x.ellipse(0, 36, 11, 15 + Math.random() * 8, 0, 0, 7); x.fill(); x.fillStyle = '#ffe08a'; x.beginPath(); x.ellipse(0, 33, 6, 9, 0, 0, 7); x.fill(); } pepite(x, 0, 32, 66, { t, joie: joie > 0, triste: fin, saut: true }); x.restore();
    if (!parti) { x.fillStyle = css('--mut'); x.font = '16px Geist,system-ui'; x.textAlign = 'center'; x.fillText('Touche pour décoller', W / 2, H * .75); }
  });
  function mort() { if (fin) return; fin = true; window.PEPITE?.son('triste'); window.PEPITE?.vibre(50); tm = setTimeout(() => fini(pts), 700); }
  s.c.onpointerdown = e => { parti = appui = true; s.c.setPointerCapture?.(e.pointerId); }; s.c.onpointerup = s.c.onpointercancel = () => { appui = false; };
  const k = e => { if (e.key !== ' ') return; e.preventDefault(); if (e.type === 'keydown') parti = appui = true; else appui = false; }; addEventListener('keydown', k); addEventListener('keyup', k); hud('0 point');
  return () => { s.stop(); clearTimeout(tm); removeEventListener('keydown', k); removeEventListener('keyup', k); };
}
/* --- tour de pièces --- */
function tour(zone, fini, hud) {
  const H = hauteur(480), h = 24; let pile, cours, dir = 1, cam = 0, fin = false, tm, chutes = [], parfait = 0, joie = 0;
  const s = scene(zone, H, (x, dt, t, W) => {
    if (!pile) { pile = [{ x: W / 2 - 70, w: 140 }]; neuf(W); } joie = Math.max(0, joie - dt); const v = (.13 + Math.min(.2, pile.length * .006)) * F; if (!fin) { cours.x += dir * v * dt; if (cours.x < 4) dir = 1; if (cours.x + cours.w > W - 4) dir = -1; }
    const but = Math.max(0, pile.length * h - H * .5); cam += (but - cam) * Math.min(1, dt / 160); const Y = i => H - 16 - (i + 1) * h + cam;
    const bloc = (a, y, w, i) => { const g = i % 3; x.fillStyle = ['#ffd24a', '#e9b63c', '#f7dd8a'][g]; x.strokeStyle = '#a8741d'; x.lineWidth = 1.5; x.beginPath(); x.roundRect(a, y, w, h - 3, 7); x.fill(); x.stroke(); };
    pile.forEach((p, i) => { const y = Y(i); if (y < H + h) bloc(p.x, y, p.w, i); }); if (!fin) bloc(cours.x, Y(pile.length), cours.w, pile.length); chutes = chutes.filter(c => { c.y += (c.v += .0016 * dt) * dt; bloc(c.x, c.y, c.w, 1); return c.y < H + 40; });
    const p = pile.at(-1); pepite(x, W - 40, H - 6, 62, { t, joie: joie > 0, triste: fin, saut: joie > 0 });
  });
  function neuf(W) { const p = pile.at(-1); cours = { x: alea() < .5 ? 4 : W - p.w - 4, w: p.w }; dir = cours.x < 10 ? 1 : -1; }
  function poser() { if (fin || !pile) return; const p = pile.at(-1), W = s.W, Yc = H - 16 - (pile.length + 1) * h + cam; let a = Math.max(p.x, cours.x), z = Math.min(p.x + p.w, cours.x + cours.w); if (z - a <= 2) { fin = true; chutes.push({ x: cours.x, w: cours.w, y: Yc, v: 0 }); window.PEPITE?.son('triste'); tm = setTimeout(() => fini(Math.round((pile.length - 1) * 1.6) + parfait * 2, `Tour de ${pl(pile.length - 1, 'étage')}.`), 900); return; }
    if (Math.abs(cours.x - p.x) < 5) { a = p.x; z = p.x + p.w; parfait++; joie = 500; window.PEPITE?.son('gagne'); if (z - a < 136) z += 4; } else { chutes.push(cours.x < p.x ? { x: cours.x, w: p.x - cours.x, y: Yc, v: 0 } : { x: p.x + p.w, w: cours.x - p.x, y: Yc, v: 0 }); window.PEPITE?.son('pop'); } pile.push({ x: a, w: z - a }); hud(pl(pile.length - 1, 'étage'), null, parfait ? pl(parfait, 'parfait') : ''); neuf(W); }
  s.c.onpointerdown = poser; const k = e => { if (e.key === ' ') { e.preventDefault(); poser(); } }; addEventListener('keydown', k); hud('0 étage'); return () => { s.stop(); clearTimeout(tm); removeEventListener('keydown', k); };
}
/* --- 2048 --- */
function deuxmille(zone, fini, hud) {
  const N = ['', 'DOGE', 'TRX', 'XLM', 'ADA', 'XRP', 'LTC', 'LINK', 'AVAX', 'SOL', 'ETH', 'BTC', 'PÉPITE'], C = ['', '#4a4638', '#574f38', '#665a38', '#776738', '#8b7638', '#a18639', '#b8963b', '#cfa53f', '#e0b54a', '#eec25a', '#ffd24a', '#fff1b8']; let g = Array(16).fill(0), score = 0, tm, fin = false, neuves = [];
  const vide = () => g.map((v, i) => v ? -1 : i).filter(i => i >= 0), ajoute = () => { const v = vide(); if (!v.length) return; const i = v[alea() * v.length | 0]; g[i] = alea() < (F > 1 ? .25 : .1) ? 2 : 1; neuves.push(i); };
  const dessin = () => { zone.innerHTML = `<div class="g2048">${g.map((v, i) => `<div class="${neuves.includes(i) ? 'nv' : ''}" style="${v ? `background:${C[v]};color:${v > 5 ? '#17130a' : '#f0efec'}` : ''}">${v ? N[v] : ''}</div>`).join('')}</div>`; hud(`${score} de score`, null, `Meilleure : ${N[Math.max(...g)]}`); neuves = []; };
  const lignes = d => [0, 1, 2, 3].map(a => [0, 1, 2, 3].map(b => d === 'g' ? a * 4 + b : d === 'd' ? a * 4 + 3 - b : d === 'h' ? b * 4 + a : (3 - b) * 4 + a));
  const glisse = d => { if (fin) return; const av = g.join(); for (const l of lignes(d)) { const v = l.map(i => g[i]).filter(Boolean), o = []; while (v.length) { const a = v.shift(); if (v[0] === a) { v.shift(); o.push(a + 1); score += 2 ** (a + 1); } else o.push(a); } l.forEach((i, k) => { g[i] = o[k] || 0; }); } if (g.join() === av) return; ajoute(); window.PEPITE?.son('pop'); dessin(); if (!vide().length && !['g', 'd', 'h', 'b'].some(z => lignes(z).some(l => l.some((i, k) => k && g[i] === g[l[k - 1]])))) { fin = true; tm = setTimeout(() => fini(Math.round(score / 45), `Meilleure pièce : ${N[Math.max(...g)]}.`), 1100); } };
  let p; zone.style.touchAction = 'none'; zone.onpointerdown = e => { p = [e.clientX, e.clientY]; zone.setPointerCapture?.(e.pointerId); }; zone.onpointerup = e => { if (!p) return; const x = e.clientX - p[0], y = e.clientY - p[1]; p = null; if (Math.max(Math.abs(x), Math.abs(y)) < 22) return; glisse(Math.abs(x) > Math.abs(y) ? x > 0 ? 'd' : 'g' : y > 0 ? 'b' : 'h'); };
  const k = e => { const d = { ArrowLeft: 'g', ArrowRight: 'd', ArrowUp: 'h', ArrowDown: 'b' }[e.key]; if (d) { e.preventDefault(); glisse(d); } }; addEventListener('keydown', k); ajoute(); ajoute(); dessin();
  const arret = document.createElement('button'); arret.className = 'ghost'; arret.textContent = 'Finir et garder mes points'; arret.style.marginTop = '12px'; arret.onclick = () => { if (!fin) { fin = true; fini(Math.round(score / 45), `Meilleure pièce : ${N[Math.max(...g)]}.`); } }; zone.after(arret); return () => { clearTimeout(tm); removeEventListener('keydown', k); zone.onpointerdown = zone.onpointerup = null; };
}
/* --- pêche --- */
function peche(zone, fini, hud) {
  const H = hauteur(460), rouge = css('--down'), eau = H * .3; let reste = 6e4, l = [], proch = 0, pts = 0, ligne = 0, sens = 0, prise = null, fin = false, joie = 0, tm;
  const s = scene(zone, H, (x, dt, t, W) => {
    if (!fin) reste -= dt; if (reste <= 0 && !fin) { fin = true; tm = setTimeout(() => fini(pts), 500); } const X = W * .5 + 27, fond = H - eau - 46; joie = Math.max(0, joie - dt); proch -= dt;
    if (proch < 0) { proch = 620 / F; const m = alea(), g = alea() < .5, p = alea(); l.push({ y: eau + 34 + p * (H - eau - 62), x: g ? -20 : W + 20, v: (g ? 1 : -1) * (.05 + alea() * .09) * F, k: m < .22 ? 'b' : m > .93 ? 'e' : 'p', r: p }); }
    x.fillStyle = 'rgba(80,150,200,.16)'; x.fillRect(0, eau, W, H - eau); x.strokeStyle = 'rgba(140,200,235,.6)'; x.lineWidth = 2; x.beginPath(); for (let q = 0; q <= W; q += 8) x.lineTo(q, eau + Math.sin(q / 22 + t / 500) * 3); x.stroke();
    x.fillStyle = '#8a5a2c'; x.beginPath(); x.moveTo(W * .5 - 50, eau - 16); x.lineTo(W * .5 + 50, eau - 16); x.quadraticCurveTo(W * .5 + 36, eau + 12, W * .5 + 18, eau + 12); x.lineTo(W * .5 - 18, eau + 12); x.quadraticCurveTo(W * .5 - 36, eau + 12, W * .5 - 50, eau - 16); x.fill(); pepite(x, W * .5 - 8, eau - 8, 64, { t, joie: joie > 0, triste: fin && !pts });
    ligne += sens * .5 * dt; if (ligne > fond) sens = -1; if (ligne < 0) { ligne = 0; if (sens < 0 && prise) { const v = prise.k === 'b' ? -2 : prise.k === 'e' ? 8 : 1 + Math.round(prise.r * 3); pts = Math.max(0, pts + v); if (v > 0) { joie = 500; window.PEPITE?.son('note'); } else { window.PEPITE?.son('triste'); window.PEPITE?.vibre(30); } } prise = null; sens = 0; }
    const Yh = eau - 34 + ligne + (ligne ? 34 : 0); x.strokeStyle = '#d6d9dc'; x.lineWidth = 1.5; x.beginPath(); x.moveTo(W * .5 + 10, eau - 28); x.lineTo(X, eau - 62); x.lineTo(X, Yh); x.stroke(); x.beginPath(); x.arc(X - 4, Yh, 4, 0, Math.PI); x.stroke();
    const des = o => { if (o.k === 'b') bougie(x, o.x, o.y - 10, 13, 22, rouge); else if (o.k === 'e') { x.fillStyle = '#7fd4ff'; x.beginPath(); x.arc(o.x, o.y, 10, 0, 7); x.fill(); x.fillStyle = '#e8f8ff'; x.beginPath(); x.arc(o.x - 3, o.y - 3, 3, 0, 7); x.fill(); } else piece(x, o.x, o.y, 11, t + o.x); };
    l = l.filter(o => { o.x += o.v * dt; if (!prise && sens && Math.abs(o.x - X) < 17 && Math.abs(o.y - Yh) < 17) { prise = o; sens = -1; return false; } des(o); return o.x > -30 && o.x < W + 30; }); if (prise) { prise.x = X; prise.y = Yh + 8; des(prise); }
    hud(pl(pts, 'point'), null, `${Math.max(0, Math.ceil(reste / 1000))} s`);
  });
  const lance = () => { if (!sens && !fin) { sens = 1; window.PEPITE?.son('pop'); } }; s.c.onpointerdown = lance; const k = e => { if (e.key === ' ') { e.preventDefault(); lance(); } }; addEventListener('keydown', k); return () => { s.stop(); clearTimeout(tm); removeEventListener('keydown', k); };
}
const LANCE = { pieces, courbe, memory, course, briques, fusee, tour, deuxmille, peche }, DEFIS = ['briques', 'fusee', 'pieces', 'tour', 'course', 'peche', 'memory'];


const article = (d, type, k, n, p, dessin) => { const cle = type + ':' + k, a = d.tenues.includes(cle), m = d[type] === k; return `<button data-ar="${type}" data-k="${k}" data-prix="${p}" aria-pressed="${m}" ${!a && d.pts < p ? 'disabled' : ''}>${dessin}<b>${n}</b><small class="mut">${m ? 'Choisi' : a ? 'Mettre' : `${p} points`}</small></button>`; };
export function jeux(el, ctx) {
  let stop = null, d = lire(); charger();
  const corps = (() => { const c = document.querySelector('#pepite svg')?.cloneNode(true); if (!c) return ''; c.querySelectorAll('.o,.cp,.zzz,.etoiles,.bulles,.loupe,.oh,.larme').forEach(z => z.remove()); return c.outerHTML; })();  // allégé : une trentaine de copies à l'écran
  const quitter = () => { stop?.(); stop = null; window.PEPITE?.masquer(false); };
  function menu() {
    quitter(); d = lire();
    el.innerHTML = `<section class="card jx"><div class="pts-l"><h2>Mes points</h2><b>${d.pts}</b></div><button class="defi" data-defi ${d.defi === jourNo() ? 'disabled' : ''}><b>Défi du jour</b><small>${d.defi === jourNo() ? `Fait : ${d.defiS} points. À demain !` : `${JEUX[DEFIS[jourNo() % DEFIS.length]].nom}, une seule partie, points doublés`}${d.serie > 1 ? `<br>${d.serie} jours de suite` : ''}</small></button><div class="jeux">${Object.entries(JEUX).map(([k, j]) => `<button data-j="${k}"><svg viewBox="0 0 48 48" aria-hidden="true">${j.icone}</svg><b>${j.nom}</b><small class="mut">${d.top[k]?.length ? `Record : ${d.top[k][0].s}` : 'À découvrir'}</small></button>`).join('')}</div></section>
<section class="card"><h2>Difficulté</h2><div class="seg">${Object.entries(NIV).map(([k, v]) => `<button data-nv="${k}" aria-pressed="${(d.niv || 'normal') === k}">${v[0]}</button>`).join('')}</div><p class="small mut">Fou rapporte 1,5 fois plus. Facile, un peu moins.</p></section>
<section class="card"><h2>Ses compagnons</h2><div class="tenues">${window.AMIS.NOMS.map(([k, n, p]) => article(d, 'ami', k, n, p, window.AMIS.seul(k))).join('')}</div></section>
<section class="card"><h2>Les tenues de Pépite</h2><div class="tenues">${TENUES.map(([k, n, p]) => { const a = d.tenues.includes(k), m = d.porte === k; return `<button data-tn="${k}" aria-pressed="${m}" ${!a && d.pts < p ? 'disabled' : ''}><span class="pep fige ${k === 'lunettes' ? 'lunettes' : ''}" data-t="${k}">${corps}</span><b>${n}</b><small class="mut">${m ? 'Portée' : a ? 'Mettre' : `${p} points`}</small></button>`; }).join('')}</div></section>
<section class="card"><h2>Ses couleurs et matières</h2><div class="tenues">${TEINTES.map(([k, n, p]) => article(d, 'teinte', k, n, p, `<span class="pep fige tn-${k}" data-c="${k}">${corps}</span>`)).join('')}</div><h2>Décors des jeux</h2><div class="tenues">${DECORS.map(([k, n, p]) => article(d, 'decor', k, n, p, `<i class="dec" style="background:linear-gradient(${FOND[k].join(',')})"></i>`)).join('')}</div><p class="small mut">Les points se gagnent en jouant. Ils ne valent rien en argent.</p></section>
<section class="card"><h2>Mes records</h2>${Object.entries(JEUX).map(([k, j]) => `<div class="rec"><b>${j.nom}</b><span>${d.top[k]?.length ? d.top[k].map(r => `${r.s} <small class="mut">${new Date(r.t).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })}</small>`).join('') : '<small class="mut">Aucun</small>'}</span></div>`).join('')}</section>`;
  }
  let defi = false;
  function jouer(k, def) {
    defi = !!def; alea = defi ? graine(jourNo() * 7919) : Math.random; F = NIV[defi ? 'normal' : lire().niv || 'normal'][1];
    stop?.(); window.PEPITE?.masquer(true); el.innerHTML = `<section class="card jx"><div class="pts-l"><h2>${JEUX[k].nom}</h2><button class="ghost" data-menu>Quitter</button></div><div class="hud"><b></b><span></span></div><div class="zone"></div><p class="small mut">${JEUX[k].dit}</p></section>`; scrollTo(0, 0);
    const hud = (t, v, droite = '') => { const h = $('.hud', el); if (!h) return; h.firstChild.textContent = t; h.lastChild.innerHTML = v == null ? droite : `<span role="img" aria-label="${pl(v, 'vie')}">${[0, 1, 2].map(i => `<i class="${i < v ? 'v' : ''}"></i>`).join('')}</span>`; };
    stop = LANCE[k]($('.zone', el), (s, mot) => fin(k, s, mot), hud, ctx);
  }
  function fin(k, s, mot) {
    quitter(); d = lire(); const jeu = defi; if (jeu) { d.serie = d.defi === jourNo() - 1 ? (d.serie || 1) + 1 : 1; d.defi = jourNo(); d.defiS = s; s *= 2; } else s = Math.round(s * NIV[d.niv || 'normal'][2]); defi = false; const record = s > 0 && s > (d.top[k]?.[0]?.s ?? 0), avant = d.pts; d.pts += s; if (s) d.top[k] = [...(d.top[k] || []), { s, t: Date.now() }].sort((a, b) => b.s - a.s).slice(0, 3); garder(d);
    if (record) { window.PEPITE?.jouer('gagne'); window.PEPITE?.son('gagne'); }
    const neuve = TENUES.find(([n, , p]) => !d.tenues.includes(n) && avant < p && d.pts >= p);
    el.innerHTML = `<section class="card jx bilan"><h2>${jeu ? 'Défi du jour terminé' : record ? 'Nouveau record !' : 'Partie finie'}</h2><b class="gros">+${s}</b><p>${mot ? esc(mot) + '<br>' : ''}Tu as ${pl(d.pts, 'point')}.</p>${neuve ? `<p>Tu peux prendre : <b>${neuve[1]}</b>.</p>` : ''}<div class="deux">${jeu ? '' : `<button class="primary" data-j="${k}">Rejouer</button>`}<button class="ghost" data-menu>Menu</button></div></section>`; scrollTo(0, 0);
  }
  el.onclick = e => {
    const b = e.target.closest('button'), z = b?.dataset; if (!b) return;
    if (z.j) jouer(z.j); else if ('defi' in z) { const n = lire(); if (n.defi === jourNo()) return; jouer(DEFIS[jourNo() % DEFIS.length], 1); } else if (z.nv) { d = lire(); d.niv = z.nv; garder(d); const y = scrollY; menu(); scrollTo(0, y); } else if (z.ar) { d = lire(); const c = z.ar + ':' + z.k; if (!d.tenues.includes(c)) { if (d.pts < +z.prix) return; d.pts -= +z.prix; d.tenues.push(c); d[z.ar] = z.k; window.PEPITE?.son('gagne'); } else d[z.ar] = d[z.ar] === z.k ? '' : z.k; garder(d); _t = 0; const c2 = ctx(); window.VIE?.habiller(c2.S, c2.mode); const y = scrollY; menu(); scrollTo(0, y); } else if ('menu' in z) menu(); else if (z.tn) {
      d = lire(); const t = TENUES.find(x => x[0] === z.tn); if (!d.tenues.includes(t[0])) { if (d.pts < t[2]) return; d.pts -= t[2]; d.tenues.push(t[0]); d.porte = t[0]; window.PEPITE?.son('gagne'); } else d.porte = d.porte === t[0] ? '' : t[0];
      garder(d); const { S, mode } = ctx(); window.VIE?.habiller(S, mode); window.PEPITE?.jouer('danse'); const y = scrollY; menu(); scrollTo(0, y); }
  };
  menu(); return { fin: quitter };
}
