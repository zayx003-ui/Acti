/* Pépite, le compagnon d'ACTI : corps en images découpées (js/pepite), visage dessiné, 17 animations, et le chat qui s'ouvre quand on le touche. */
(() => {
  const I = (n, c) => `<g class="${c}"><image href="js/pepite/${n}.webp" x="10.6" y="0" width="98.700" height="124.600"/></g>`;
  /* Un œil : blanc chaud, iris doré, pupille et reflets ; la paupière du haut est un peu baissée, l'air sûr de lui. */
  const OEIL = x => `<g transform="translate(${x} 52)"><path class="blanc" d="M-8.500-2.500Q-1-7.500 8-4.500Q10 7.500 0 8.500Q-9 7.500-8.500-2.500Z"/><g class="iris"><circle class="i1" cx=".5" cy="1.300" r="5.700"/><circle class="i2" cx=".5" cy="1.300" r="2.900"/><circle class="reflet" cx="2.800" cy="-1.300" r="1.700"/><circle class="reflet" cx="-1.600" cy="3.700" r=".8"/></g><path class="cil" d="M-9-2.300Q-1-8 8.500-4.700"/></g>`;
  const DESSIN = `<svg viewBox="0 0 120 130" aria-hidden="true"><ellipse class="ombre" cx="60" cy="123" rx="27" ry="3.500"/>
<g class="tout">${I('piedg', 'pied g')}${I('piedd', 'pied d')}${I('antenne', 'antenne')}${I('corps', 'corps')}
<g class="visage"><g class="yeux">${OEIL(47)}${OEIL(73)}</g><g class="sourcils"><path d="M38 42.500Q46 37.500 55 41"/><path d="M65 41Q74 37.500 82 42.500"/></g>
<path class="ravi" d="M39 55q8-11 16 0M65 55q8-11 16 0"/><path class="clos" d="M39 52q8 6 16 0M65 52q8 6 16 0"/>
<path class="clin" d="M65 53q8 5 16-1"/><path class="b sourire" d="M52 66.500Q61 72.500 69 64.500q1.500-1.500 2.500-1"/><path class="b moue" d="M53 70q7-6 14 0"/><path class="b ouverte" d="M52.500 65.500h15q-.5 8-7.500 8t-7.500-8Z"/></g>
<path class="larme" d="M80 58q5 8 0 10q-5-2 0-10"/>${I('brasg', 'bras g')}${I('brasd', 'bras d')}<g class="loupe"><circle cx="104" cy="66" r="10"/><path d="M102 76L99 87"/></g></g>
<g class="zzz"><path d="M88 26h8l-8 9h8"/><path d="M100 10h10l-10 11h10"/></g><g class="bulles"><circle cx="90" cy="24" r="3.500"/><circle cx="101" cy="16" r="4.500"/><circle cx="111" cy="6" r="5"/></g>
<g class="etoiles"><path d="M14 30l3 7 7 3-7 3-3 7-3-7-7-3 7-3z"/><path d="M106 24l2.500 6 6 2.500-6 2.500-2.500 6-2.500-6-6-2.500 6-2.500z"/><path d="M24 6l2 5 5 2-5 2-2 5-2-5-5-2 5-2z"/></g><path class="oh" d="M102 10v16M102 35v.5"/></svg>`;
  const DUREES = { cligne: 260, regarde: 1800, penche: 1500, coucou: 1700, saute: 750, danse: 2400, baille: 2000, parle: 2200, gagne: 3200, triste: 3000, surpris: 900, marche: 700, charme: 1300 };
  const HASARD = ['cligne', 'cligne', 'cligne', 'regarde', 'penche', 'cligne', 'baille', 'danse', 'coucou', 'saute', 'charme', 'charme'];
  const lire = k => { try { return localStorage.getItem('acti.' + k); } catch { return null; } }, ecrire = (k, v) => { try { localStorage.setItem('acti.' + k, v); } catch { /* sans mémoire */ } };
  const calme = matchMedia('(prefers-reduced-motion:reduce)');
  const el = document.createElement('button'); el.id = 'pepite'; el.className = 'pep'; el.type = 'button'; el.innerHTML = DESSIN; el.setAttribute('aria-label', 'Pépite : ouvrir le chat');
  const mot = document.createElement('div'); mot.id = 'pep-mot'; mot.setAttribute('role', 'status');
  const chat = document.createElement('dialog'); chat.id = 'pep-chat'; chat.setAttribute('aria-label', 'Chat avec Pépite');
  chat.innerHTML = `<div class="pep-tete"><span class="pep">${DESSIN}</span><div><h3>Pépite</h3><p class="petit doux">Ton guide dans ACTI</p></div><button class="rond" aria-label="Fermer">×</button></div><div class="ct"></div>`;
  document.body.append(el, mot, chat);
  const petit = chat.querySelector('.pep'); let fin = 0, etat = '', dernier = Date.now(), tm, tMot, ouvert = false, montre = null;

  const poser = a => { for (const x of [el, petit]) { if (x.dataset.a !== a) x.dataset.a = a; } };
  const repos = () => poser(etat || (Date.now() - dernier > 75e3 && ouvert && !chat.open ? 'dort' : 'respire'));
  function jouer(a, ms = DUREES[a]) { clearTimeout(tm); poser('respire'); void el.offsetWidth; poser(a); fin = Date.now() + ms; tm = setTimeout(repos, ms); }
  function dire(t, ms = 5000) { if (cache()) return; mot.textContent = t; placerMot(); mot.classList.add('la'); clearTimeout(tMot); tMot = setTimeout(() => mot.classList.remove('la'), ms); }
  const cache = () => lire('pepite') === 'non';

  /* Position : on le glisse où l'on veut, il se range contre le bord le plus proche. */
  let pos; try { pos = JSON.parse(lire('pepite.pos')); } catch { pos = null; } pos = pos && isFinite(pos.y) ? pos : { d: 1, y: 1 };
  const bornes = () => ({ x: innerWidth - 72, haut: 70, bas: innerHeight - (innerWidth <= 820 ? 150 : 96) });
  function placer(x, y) { const b = bornes(); el.style.left = (x ?? (pos.d ? b.x : 4)) + 'px'; el.style.top = (y ?? b.haut + pos.y * (b.bas - b.haut)) + 'px'; el.classList.toggle('gauche', !pos.d); placerMot(); }
  function placerMot() { const r = el.getBoundingClientRect(); mot.style.top = r.top + 8 + 'px'; mot.style.left = pos.d ? 'auto' : r.right + 4 + 'px'; mot.style.right = pos.d ? innerWidth - r.left + 4 + 'px' : 'auto'; }
  let prise;
  el.onpointerdown = e => { prise = { x: e.clientX, y: e.clientY, ox: el.offsetLeft, oy: el.offsetTop, bouge: false }; el.setPointerCapture(e.pointerId); };
  el.onpointermove = e => { if (!prise) return; const dx = e.clientX - prise.x, dy = e.clientY - prise.y; if (!prise.bouge && Math.hypot(dx, dy) < 8) return; if (!prise.bouge) { prise.bouge = true; el.classList.add('porte'); clearTimeout(tm); poser('surpris'); } const b = bornes(); placer(Math.min(b.x, Math.max(4, prise.ox + dx)), Math.min(b.bas, Math.max(b.haut, prise.oy + dy))); };
  el.onpointerup = el.onpointercancel = () => { if (!prise) return; const p = prise; prise = null; el.classList.remove('porte'); if (p.bouge) { const b = bornes(); pos = { d: el.offsetLeft > b.x / 2 ? 1 : 0, y: (el.offsetTop - b.haut) / (b.bas - b.haut || 1) }; ecrire('pepite.pos', JSON.stringify(pos)); placer(); jouer('marche'); el.dataset.glisse = Date.now(); } };
  el.onclick = () => { if (Date.now() - (+el.dataset.glisse || 0) < 400) return; dernier = Date.now(); mot.classList.remove('la'); if (!ouvert) { jouer('coucou'); dire('Salut ! Entre ton mot de passe et je t’accompagne.'); return; } ouvrirChat(); };
  function ouvrirChat() {
    if (!window.PAGES || !montre) return; chat.showModal(); PAGES.Assistant(chat.querySelector('.ct'), montre); jouer('coucou'); chat.querySelector('.msgs').lastElementChild?.scrollIntoView({ block: 'end' });
  }
  chat.querySelector('.rond').onclick = () => chat.close();
  chat.addEventListener('click', e => { if (e.target === chat) chat.close(); });
  chat.addEventListener('close', () => { chat.querySelector('.ct').innerHTML = ''; dernier = Date.now(); jouer('saute'); dispatchEvent(new Event('pepite-ferme')); });

  addEventListener('resize', () => placer());
  addEventListener('pointerdown', () => { if (el.dataset.a === 'dort') jouer('surpris'); dernier = Date.now(); }, { passive: true });
  setInterval(() => { if (document.hidden || calme.matches || Date.now() < fin + 400) return; if (etat || el.dataset.a === 'dort') return; if (Date.now() - dernier > 75e3 && ouvert && !chat.open) { repos(); return; } if (Math.random() < .5) jouer(HASARD[Math.random() * HASARD.length | 0]); }, 2600);

  window.PEPITE = {
    jouer, dire,
    /* état qui dure (pense, cherche) ; vide : retour au calme */
    etat(a) { if (etat === (a || '')) return; etat = a || ''; if (Date.now() >= fin || etat) { clearTimeout(tm); fin = 0; repos(); } },
    entrer(ctx) { montre = ctx; ouvert = true; dernier = Date.now(); jouer('coucou'); if (!lire('pepite.vu')) { ecrire('pepite.vu', '1'); setTimeout(() => dire('Moi, c’est Pépite. Touche-moi pour discuter !', 7000), 900); } },
    affiche: () => !cache(), afficher(oui) { ecrire('pepite', oui ? 'oui' : 'non'); el.hidden = !oui; mot.classList.remove('la'); if (oui) jouer('coucou'); },
  };
  el.hidden = cache(); placer(); poser('respire'); if (!cache()) setTimeout(() => jouer('coucou'), 700);
})();
