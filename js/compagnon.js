/* Pépite, le compagnon d'ACTI : dessin original, 16 animations, et le chat qui s'ouvre quand on le touche. */
(() => {
  const DESSIN = `<svg viewBox="0 0 120 130" aria-hidden="true"><ellipse class="ombre" cx="60" cy="123" rx="27" ry="4"/>
<g class="tout"><g class="pied g"><ellipse cx="47" cy="114" rx="10" ry="6"/></g><g class="pied d"><ellipse cx="73" cy="114" rx="10" ry="6"/></g>
<path class="bras g" d="M27 78L15 90"/><path class="bras d" d="M93 78L105 90"/>
<g class="antenne"><path d="M62 38L56 25L69 20L76 9"/><circle cx="78" cy="7" r="6"/></g>
<path class="corps" d="M34 48L52 36L78 38L94 57L91 89L74 106L42 104L27 84Z"/><path class="clair" d="M34 48L52 36L78 38L56 54L27 84Z"/><path class="fonce" d="M94 57L91 89L74 106L42 104L82 88Z"/>
<g class="visage"><g class="yeux"><ellipse cx="49" cy="70" rx="6.500" ry="8.500"/><ellipse cx="73" cy="70" rx="6.500" ry="8.500"/><circle class="reflet" cx="51.500" cy="66.500" r="2.300"/><circle class="reflet" cx="75.500" cy="66.500" r="2.300"/></g>
<path class="ravi" d="M42 71q7-9 14 0M66 71q7-9 14 0"/><path class="clos" d="M43 71q6 5 12 0M67 71q6 5 12 0"/>
<path class="b sourire" d="M54 84q7 6 14 0"/><path class="b moue" d="M54 89q7-6 14 0"/><ellipse class="b ouverte" cx="61" cy="87" rx="6" ry="6"/></g>
<path class="larme" d="M80 78q5 8 0 10q-5-2 0-10"/><g class="loupe"><circle cx="101" cy="74" r="11"/><path d="M103 86L106 98"/></g></g>
<g class="zzz"><path d="M88 34h8l-8 9h8"/><path d="M100 18h10l-10 11h10"/></g><g class="bulles"><circle cx="92" cy="26" r="3.500"/><circle cx="103" cy="18" r="4.500"/><circle cx="112" cy="7" r="5"/></g>
<g class="etoiles"><path d="M14 30l3 7 7 3-7 3-3 7-3-7-7-3 7-3z"/><path d="M106 24l2.500 6 6 2.500-6 2.500-2.500 6-2.500-6-6-2.500 6-2.500z"/><path d="M24 6l2 5 5 2-5 2-2 5-2-5-5-2 5-2z"/></g><path class="oh" d="M100 12v16M100 37v.5"/></svg>`;
  const DUREES = { cligne: 260, regarde: 1800, penche: 1500, coucou: 1700, saute: 750, danse: 2400, baille: 2000, parle: 2200, gagne: 3200, triste: 3000, surpris: 900, marche: 700 };
  const HASARD = ['cligne', 'cligne', 'cligne', 'regarde', 'penche', 'cligne', 'baille', 'danse', 'coucou', 'saute'];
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
