/* Pépite, le compagnon d'ACTI : corps en images découpées (js/pepite), visage dessiné, animations, tenues et gestes, et le chat qui s'ouvre quand on le touche. */
(() => {
  const X = window.AMIS;
  const I = (n, c) => `<g class="${c}"><image href="js/pepite/${n}.webp" x="10.6" y="0" width="98.700" height="124.600"/></g>`;
  /* Un œil : lumière dorée avec son halo, la paupière un peu baissée et inclinée. */
  const OEIL = (x, k) => `<g><path class="halo" d="M${x - 6.2} ${51 + k}Q${x - 6.2} ${48.2 + k} ${x - 3.6} ${48.4 + k * .7}L${x + 3.6} ${48.4 - k * .7}Q${x + 6.2} ${48.2 - k} ${x + 6.2} ${51 - k}V55.500a6.200 6.200 0 0 1-12.400 0Z"/><path class="led" d="M${x - 4.4} ${51.500 + k * .8}Q${x - 4.4} ${50 + k * .8} ${x - 2.8} ${50.100 + k * .5}L${x + 2.8} ${50.100 - k * .5}Q${x + 4.4} ${50 - k * .8} ${x + 4.4} ${51.500 - k * .8}V55.300a4.400 4.400 0 0 1-8.800 0Z"/></g>`;
  /* Tenues : une seule à la fois, choisie par la date, l'heure ou ce qui se passe. */
  const TENUES = `<g class="t t-noel"><path d="M57 29Q70 2 94 16Q88 18 88 31Z" fill="#c8323c"/><path d="M55 30Q72 21 90 32" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/><circle cx="95" cy="17" r="5" fill="#fff"/></g>
<g class="t t-halloween"><path d="M50 30Q72 20 96 34Q72 32 50 30Z" fill="#7a4fd0"/><path d="M61 28L82 2L86 30Q73 25 61 28Z" fill="#5a35a8"/><path d="M62 25Q74 21 86 27" fill="none" stroke="#f0892f" stroke-width="4"/></g>
<g class="t t-fete"><path d="M62 28L80 0L88 31Q74 24 62 28Z" fill="#3f8fd6"/><path d="M69 17L84 20M65 24L87 27" stroke="#ffd980" stroke-width="3"/><circle cx="80" cy="0" r="4" fill="#ff6f77"/></g>
<g class="t t-nuit"><path d="M56 29Q66 4 88 14Q104 22 101 40Q92 36 88 31Z" fill="#4c62a8"/><path d="M55 30Q72 21 90 32" fill="none" stroke="#dfe5f7" stroke-width="5" stroke-linecap="round"/><circle cx="101" cy="42" r="4.500" fill="#dfe5f7"/></g>
<g class="t t-couronne"><path d="M60 27L58 9L68 17L76 5L83 18L93 12L89 31Q74 22 60 27Z" fill="#ffd24a" stroke="#a8741d" stroke-width="1.500" stroke-linejoin="round"/><circle cx="76" cy="20" r="2.500" fill="#e2434f"/></g>
<g class="t t-noeud"><path d="M60 82L44 75V91ZM60 82L76 75V91Z" fill="#c8323c" stroke="#7c1a22" stroke-width="1.500" stroke-linejoin="round"/><circle cx="60" cy="83" r="4" fill="#e2434f"/></g>
<g class="t t-casquette"><path d="M34 32Q36 9 60 9T86 32Q60 24 34 32Z" fill="#2f6fc4"/><path d="M80 27Q104 25 108 35Q94 38 82 33Z" fill="#234f8f"/><circle cx="60" cy="9" r="3" fill="#234f8f"/></g>
<g class="t t-casque"><path d="M25 52Q23 13 60 13T95 52" fill="none" stroke="#e8eaec" stroke-width="6" stroke-linecap="round"/><rect x="17" y="44" width="13" height="24" rx="6" fill="#7a4fd0"/><rect x="90" y="44" width="13" height="24" rx="6" fill="#7a4fd0"/></g>
<g class="t t-chapeau"><path d="M43 26L40 -7Q60 -12 80 -7L77 26Z" fill="#26292d" stroke="#4a4f55" stroke-width="1.500"/><path d="M42 16Q60 21 78 16L77 25Q60 30 43 25Z" fill="#c8323c"/><path d="M31 27Q60 38 89 27" fill="none" stroke="#26292d" stroke-width="7" stroke-linecap="round"/></g>
<g class="t t-marseille"><path d="M33 80Q60 94 87 80L89 90Q60 104 31 90Z" fill="#f4f6f8"/><path d="M34 84.500Q60 98 86.500 84.500L87.500 87.500Q60 101 32.500 87.500Z" fill="#3aa3dc"/><path d="M72 90l12-3 6 27-12 3Z" fill="#3aa3dc"/><path d="M74.500 99l12-3 1.300 6-12 3Z" fill="#f4f6f8"/></g>
<g class="t t-plage"><ellipse cx="60" cy="101" rx="37" ry="12" fill="#ff6f77"/><path d="M27 96q8 12 15 14M45 90l-3 22M75 90l3 22M93 96q-8 12-15 14" stroke="#fff" stroke-width="6" fill="none"/><ellipse cx="60" cy="98" rx="24" ry="6" fill="#c99a3c"/><path d="M24 33Q60 18 96 33Q60 44 24 33Z" fill="#ecd08a"/><path d="M42 30Q44 8 60 8T78 30Q60 36 42 30Z" fill="#f4deA2"/><path d="M42 27Q60 33 78 27" stroke="#c8323c" stroke-width="4" fill="none"/></g>
<g class="t t-labo"><path d="M32 81Q46 78 58 80L54 116Q40 114 34 104Z" fill="#fff"/><path d="M88 81Q74 78 62 80L66 116Q80 114 86 104Z" fill="#fff"/><rect x="69" y="92" width="11" height="8" rx="1.500" fill="none" stroke="#9fb0bd" stroke-width="1.500"/><path d="M101 66h9M103 66v11l-7 15a3 3 0 003 4h13a3 3 0 003-4l-7-15V66" fill="#e6f6ff" stroke="#9fb0bd" stroke-width="1.800"/><path d="M99.500 86h12l3 7a2 2 0 01-2 3H98.500a2 2 0 01-2-3Z" fill="#35c791"/><circle class="saute2" cx="106" cy="82" r="2" fill="#35c791"/></g>
<g class="t t-pirate"><path d="M32 33Q34 10 60 10T88 33Q60 22 32 33Z" fill="#b3262f"/><path d="M88 32q9 1 12 10q-9 0-12-10" fill="#b3262f"/><g fill="#fff"><circle cx="46" cy="22" r="2"/><circle cx="60" cy="16" r="2"/><circle cx="74" cy="22" r="2"/></g><path d="M36 42L86 47" stroke="#14110c" stroke-width="2.500"/><path d="M62 46h19q0 14-9.500 14T62 46Z" fill="#14110c" stroke="#5a4a2a" stroke-width="1.200"/></g>
<g class="t t-espace"><ellipse cx="60" cy="50" rx="44" ry="43" fill="#bfe4ff" opacity=".22"/><ellipse cx="60" cy="50" rx="44" ry="43" fill="none" stroke="#e8f4fb" stroke-width="3.500"/><path d="M30 30q8-13 21-16" stroke="#fff" stroke-width="4" fill="none" stroke-linecap="round" opacity=".8"/><rect x="50" y="94" width="20" height="13" rx="3" fill="#e8eaec"/><circle cx="55" cy="100" r="2" fill="#ff6f77"/><circle cx="61" cy="100" r="2" fill="#35c791"/></g>
<g class="t t-aureole"><ellipse cx="60" cy="7" rx="25" ry="7" fill="none" stroke="#fff1b8" stroke-width="5"/></g>`;
  const LUNETTES = `<g class="t t-lunettes"><path d="M39 46h19q1 13-9 13t-10-13ZM62 46h19q1 13-9 13t-10-13Z" fill="#050505" stroke="#ffd980" stroke-width="1.600"/><path d="M57 48q3-2 6 0" fill="none" stroke="#ffd980" stroke-width="2"/><path d="M43 49l5 0M66 49l5 0" stroke="#fff" stroke-width="1.500" opacity=".7"/></g>`;
  /* Objets des petites occupations */
  const OBJETS = `<g class="o o-pieces"><ellipse cx="60" cy="104" rx="15" ry="4" fill="#b8802a"/><ellipse cx="60" cy="100" rx="15" ry="4" fill="#ffd24a"/><ellipse class="saute" cx="60" cy="88" rx="9" ry="9" fill="#ffd24a" stroke="#a8741d" stroke-width="2"/></g>
<g class="o o-journal"><path d="M30 74L60 78V106L30 101ZM90 74L60 78V106L90 101Z" fill="#efeee9" stroke="#8d8c86" stroke-width="1.500"/><path d="M35 82l19 2.500M35 88l19 2.500M35 94l12 1.500M66 84.500l19-2.500" stroke="#55585a" stroke-width="2"/><path d="M66 100l6-7 5 4 8-10" fill="none" stroke="#0b7d54" stroke-width="2.500"/></g>
<g class="o o-muscu"><path d="M14 30H106" stroke="#c8ccd0" stroke-width="4"/><path d="M12 18v24M108 18v24" stroke="#5b6166" stroke-width="9" stroke-linecap="round"/></g>
<g class="o o-cafe"><path d="M76 82h20v13q0 7-10 7t-10-7Z" fill="#fff"/><path d="M96 85q8 0 7 6t-8 5" fill="none" stroke="#fff" stroke-width="3"/><path class="vapeur" d="M82 78q-3-4 0-8M90 78q-3-4 0-8" fill="none" stroke="#c9cdd0" stroke-width="2.500" stroke-linecap="round"/></g>
<g class="o o-peche"><path d="M86 86L116 50" stroke="#9a6a34" stroke-width="3" stroke-linecap="round"/><g class="fil"><path d="M116 50V98" stroke="#c9cdd0" stroke-width="1.200"/><circle cx="116" cy="103" r="6" fill="#ffd24a" stroke="#a8741d" stroke-width="1.500"/></g></g>
<g class="o o-neige"><g class="flocons"><circle cx="4" cy="30" r="3"/><circle cx="24" cy="4" r="2.500"/><circle cx="60" cy="-6" r="3"/><circle cx="96" cy="6" r="2.500"/><circle cx="118" cy="34" r="3"/><circle cx="112" cy="70" r="2.500"/><circle cx="4" cy="76" r="2.500"/></g></g>
<g class="o o-caresse"><path d="M16 40c-6-8-16 1-7 9l7 6 7-6c9-8-1-17-7-9zM104 34c-5-7-13 1-6 7l6 5 6-5c7-6-1-14-6-7zM24 12c-4-5-10 1-5 5l5 4 5-4c5-4-1-10-5-5z" fill="#ff8fb1"/></g>
<g class="o o-zen"><ellipse cx="60" cy="120" rx="34" ry="4" fill="#dcb25a" opacity=".45"/><circle cx="60" cy="70" r="56" fill="none" stroke="#dcb25a" stroke-width="1.500" opacity=".5"/></g>
<g class="o o-crypto"><circle cx="98" cy="58" r="17" fill="#ffd24a" stroke="#a8741d" stroke-width="2"/><text class="sym" x="98" y="62.500" text-anchor="middle">BTC</text></g>
<g class="o o-jongle"><circle cx="32" cy="86" r="8"/><circle cx="32" cy="86" r="8"/><circle cx="32" cy="86" r="8"/></g>
<g class="o o-surf"><path class="vague" d="M-20 126q12-13 24 0t24 0 24 0 24 0 24 0 24 0 24 0" fill="none" stroke="#35c791" stroke-width="5" stroke-linecap="round"/><path d="M22 117Q60 128 100 113Q94 126 60 127Q32 127 22 117Z" fill="#f0efec" stroke="#a8741d" stroke-width="1.500"/></g>
<g class="o o-fusee"><path class="feu" d="M42 118Q46 134 40 142Q52 140 54 152Q60 142 66 152Q68 140 80 142Q74 134 78 118Z" fill="#f0892f"/><path class="feu" d="M50 118Q52 130 49 134Q57 133 60 142Q63 133 71 134Q68 130 70 118Z" fill="#ffe08a"/></g>
<g class="o o-pluie"><path d="M93 84L78 0" stroke="#c9cdd0" stroke-width="3" stroke-linecap="round"/><path d="M12 28Q28-24 78-22T134 6Q118 2 108 12Q92 4 78 17Q60 10 46 23Q28 16 12 28Z" fill="#4c7fc4"/><path d="M78-22Q58-8 46 23M78-22Q82-4 78 17M78-22Q104-10 108 12" fill="none" stroke="#2f558a" stroke-width="1.500"/><g class="gouttes"><path d="M4 34v9M-6 62v9M8 88v9M118 34v9M126 66v9M114 96v9"/></g></g>
<g class="o o-manette"><path d="M38 88Q40 80 50 82H70Q80 80 82 88L86 104Q86 112 78 110L72 103H48L42 110Q34 112 34 104Z" fill="#2b2f36" stroke="#dcb25a" stroke-width="1.500"/><path d="M47 88v8M43 92h8" stroke="#f0efec" stroke-width="2.500"/><circle class="bt1" cx="70" cy="95" r="2.600" fill="#35c791"/><circle class="bt2" cx="76" cy="90" r="2.600" fill="#ff6f77"/></g>
<g class="o o-boxe"><g class="gg"><circle cx="30" cy="84" r="12" fill="#c8323c"/><path d="M22 92h15" stroke="#fff" stroke-width="3"/></g><g class="gd"><circle cx="90" cy="84" r="12" fill="#c8323c"/><path d="M83 92h15" stroke="#fff" stroke-width="3"/></g></g>
<g class="o o-yoyo"><path class="corde" d="M106 86V120" stroke="#c9cdd0" stroke-width="1.500"/><g class="disque"><circle cx="106" cy="88" r="8" fill="#ff6f77"/><circle cx="106" cy="88" r="3" fill="#ffd24a"/></g></g>
<g class="o o-parachute"><path d="M14-8L46 40M106-8L74 40M60-8V28" stroke="#c9cdd0" stroke-width="1.500"/><path d="M4-6Q10-52 60-52T116-6Q102-14 88-6Q74-14 60-6Q46-14 32-6Q18-14 4-6Z" fill="#dcb25a"/><path d="M32-6Q36-44 60-52Q84-44 88-6Q74-14 60-6Q46-14 32-6Z" fill="#f0efec"/></g>
<g class="o o-selfie"><rect x="99" y="38" width="15" height="25" rx="3" fill="#2b2f36" stroke="#c9cdd0" stroke-width="1.500"/><circle cx="106.500" cy="44" r="2" fill="#7fd4ff"/><circle class="flash" cx="106" cy="50" r="26" fill="#fff"/></g>
<g class="o o-arrose"><path d="M-8 112h22l-3 13H-5Z" fill="#a9683a"/><g class="plante"><path d="M3 112Q2 96 4 84" fill="none" stroke="#35c791" stroke-width="3" stroke-linecap="round"/><path d="M3 102q-11-2-12-10q11 0 12 10M3 97q10-1 12-9q-10-1-12 9" fill="#35c791"/><circle cx="4" cy="77" r="9" fill="#ffd24a" stroke="#a8741d" stroke-width="1.500"/></g><path d="M22 82h17v15H22ZM22 88L10 78M39 84q8 6 0 11" fill="#7f95a8" stroke="#7f95a8" stroke-width="3" stroke-linejoin="round"/><g class="gouttes"><path d="M8 82v5M4 88v5M11 90v5"/></g></g>
<g class="o o-telescope"><path d="M106 84L96 122M106 84L117 122M106 84V122" stroke="#8d8c86" stroke-width="3" stroke-linecap="round"/><g class="tube"><path d="M80 80L118 58L124 69L86 90Z" fill="#7a4fd0"/><path d="M116 57l7-4 8 14-7 4Z" fill="#dcb25a"/></g></g>
<circle class="o o-bulle" cx="60" cy="69" r="13" fill="#ff9ec4" stroke="#fff" stroke-opacity=".6" stroke-width="1.500"/>`;
  /* La pancarte tenue à deux mains au-dessus de la tête. */
  const PANCARTE = `<g class="o o-pancarte"><path d="M24 44V-6M96 44V-6" stroke="#9a6a34" stroke-width="4.500" stroke-linecap="round"/><rect class="pl" x="4" y="-50" width="112" height="46" rx="5"/><text class="p-k" x="60" y="-31" text-anchor="middle"></text><text class="p-v" x="60" y="-11" text-anchor="middle"></text></g>`;
  const DESSIN = `<svg viewBox="0 0 120 130" aria-hidden="true"><ellipse class="ombre" cx="60" cy="123" rx="27" ry="3.500"/>
<g class="tout"><g class="t t-cape"><path d="M38 80Q60 74 82 80L104 116Q92 112 84 120Q72 113 60 121Q48 113 36 120Q28 112 16 116Z" fill="#b3262f"/></g>${I('piedg', 'pied g')}${I('piedd', 'pied d')}${I('antenne', 'antenne')}${I('corps', 'corps')}${X.matieres}
<g class="ecran"><g class="visage"><g class="suit"><g class="yeux">${OEIL(48.5, -.7)}${OEIL(71.5, .7)}</g>
<path class="ravi" d="M43 55q5.500-8 11 0M66 55q5.500-8 11 0"/><path class="clos" d="M43 52.500q5.500 4 11 0M66 52.500q5.500 4 11 0"/><path class="clin" d="M66 53.500q5.500 3 11 0"/>
<path class="b sourire" d="M55.500 66.500q5 3 9-.8"/><path class="b moue" d="M54 69q6-5 12 0"/><path class="b ouverte" d="M54 64.500h12q0 6.500-6 6.500t-6-6.500Z"/></g>${LUNETTES}</g></g>${TENUES}${X.tenues}
<g class="medaille"><path d="M54 84h12v10H54Z" fill="#c8323c"/><circle cx="60" cy="101" r="8.500" class="md"/><path d="M60 95.500l1.700 3.500 3.800.500-2.800 2.700.700 3.800-3.400-1.800-3.400 1.800.700-3.800-2.800-2.700 3.800-.500z" fill="#fff" opacity=".85"/></g><path class="larme" d="M80 58q5 8 0 10q-5-2 0-10"/>${I('brasg', 'bras g')}${I('brasd', 'bras d')}${OBJETS}${PANCARTE}${X.objets}<g class="loupe"><circle cx="104" cy="66" r="10"/><path d="M102 76L99 87"/></g></g>
${X.compagnons}<g class="zzz"><path d="M88 26h8l-8 9h8"/><path d="M100 10h10l-10 11h10"/></g><g class="bulles"><circle cx="90" cy="24" r="3.500"/><circle cx="101" cy="16" r="4.500"/><circle cx="111" cy="6" r="5"/></g>
<g class="etoiles"><path d="M14 30l3 7 7 3-7 3-3 7-3-7-7-3 7-3z"/><path d="M106 24l2.500 6 6 2.500-6 2.500-2.500 6-2.500-6-6-2.500 6-2.500z"/><path d="M24 6l2 5 5 2-5 2-2 5-2-5-5-2 5-2z"/></g><path class="oh" d="M102 10v16M102 35v.5"/></svg>`;
  const DUREES = { cligne: 260, regarde: 1800, penche: 1500, coucou: 1700, saute: 750, danse: 2400, baille: 2000, parle: 2200, gagne: 3200, triste: 3000, surpris: 900, marche: 700, charme: 1300, rit: 1500, tournis: 2200, tombe: 1100, montre: 3000, achat: 4200, pieces: 4200, journal: 5000, muscu: 4000, cafe: 4600, peche: 5200, zen: 5600, neige: 5200, caresse: 2600, jongle: 4500, surf: 5000, fusee: 3600, pluie: 5000, applaudit: 2200, moonwalk: 3200, roulade: 1300, cachette: 4200, manette: 5000, boxe: 3200, yoyo: 4500, parachute: 3400, reverence: 2200, selfie: 2800, robot: 4000, arrose: 5000, telescope: 5000, bulle: 3400, pancarte: 6500, ...Object.fromEntries(Object.entries(X.ANIMS).map(([k, v]) => [k, v[1]])) };
  const HASARD = ['cligne', 'cligne', 'cligne', 'regarde', 'penche', 'baille', 'danse', 'coucou', 'saute', 'charme', 'pieces', 'journal', 'muscu', 'cafe', 'peche', 'zen', 'jongle', 'surf', 'fusee', 'pluie', 'applaudit', 'moonwalk', 'roulade', 'cachette', 'manette', 'boxe', 'yoyo', 'reverence', 'selfie', 'robot', 'arrose', 'telescope', 'bulle', 'magie', 'cadeau', 'bouclier', 'guitare', 'popcorn', 'skate', 'peinture'];
  const lire = k => { try { return localStorage.getItem('acti.' + k); } catch { return null; } }, ecrire = (k, v) => { try { localStorage.setItem('acti.' + k, v); } catch { /* sans mémoire */ } };
  /* Au hasard, sans refaire une des six dernières (cligner est toujours permis). */
  let recents = []; const tirer = () => { const l = HASARD.filter(a => a === 'cligne' || !recents.includes(a)), a = l[Math.random() * l.length | 0]; if (a !== 'cligne') recents = [a, ...recents].slice(0, 6); return a; };
  const calme = matchMedia('(prefers-reduced-motion:reduce)');
  const el = document.createElement('button'); el.id = 'pepite'; el.className = 'pep'; el.type = 'button'; el.innerHTML = DESSIN; el.setAttribute('aria-label', 'Pépite : ouvrir le chat');
  const mot = document.createElement('div'); mot.id = 'pep-mot'; mot.setAttribute('role', 'status');
  const chat = document.createElement('dialog'); chat.id = 'pep-chat'; chat.setAttribute('aria-label', 'Chat avec Pépite');
  chat.innerHTML = `<div class="pep-tete"><span class="pep">${DESSIN}</span><div><h3>Pépite</h3><p class="petit doux">Ton guide dans ACTI</p></div><button class="rond" aria-label="Fermer">×</button></div><div class="ct"></div>`;
  const jauge = document.createElement('i'); jauge.id = 'pep-jauge'; jauge.hidden = true; jauge.innerHTML = '<b></b>'; el.append(jauge);
  document.body.append(el, mot, chat);
  const petit = chat.querySelector('.pep'); let fin = 0, etat = '', dernier = Date.now(), tm, tMot, ouvert = false, montre = null;

  const poser = a => { for (const x of [el, petit]) { if (x.dataset.a !== a) x.dataset.a = a; } };
  const repos = () => poser(etat || 'respire');
  function jouer(a, ms = DUREES[a]) { clearTimeout(tm); poser('respire'); void el.offsetWidth; poser(a); fin = Date.now() + ms; tm = setTimeout(repos, ms); }
  function dire(t, ms = 5000) { if (cache()) return; mot.textContent = t; placerMot(); mot.classList.add('la'); clearTimeout(tMot); tMot = setTimeout(() => mot.classList.remove('la'), ms); }
  let masque = false; const cache = () => masque || lire('pepite') === 'non';

  /* Position : on le glisse où l'on veut, il se range contre le bord le plus proche. */
  let pos; try { pos = JSON.parse(lire('pepite.pos')); } catch { pos = null; } pos = pos && isFinite(pos.y) ? pos : { d: 1, y: 1 };
  const bornes = () => ({ x: innerWidth - 72, haut: 70, bas: innerHeight - (innerWidth <= 820 ? 150 : 96) });
  function placer(x, y) { const b = bornes(); el.style.left = (x ?? (pos.d ? b.x : 4)) + 'px'; el.style.top = (y ?? b.haut + pos.y * (b.bas - b.haut)) + 'px'; el.classList.toggle('gauche', !pos.d); placerMot(); }
  function placerMot() { const r = el.getBoundingClientRect(); mot.style.top = r.top + 8 + 'px'; mot.style.left = pos.d ? 'auto' : r.right + 4 + 'px'; mot.style.right = pos.d ? innerWidth - r.left + 4 + 'px' : 'auto'; }
  let prise;
  el.onpointerdown = e => { prise = { x: e.clientX, y: e.clientY, ox: el.offsetLeft, oy: el.offsetTop, bouge: false }; el.setPointerCapture(e.pointerId); };
  el.onpointermove = e => { if (!prise) return; const dx = e.clientX - prise.x, dy = e.clientY - prise.y; if (!prise.bouge && Math.hypot(dx, dy) < 8) return; if (!prise.bouge) { prise.bouge = true; el.classList.add('porte'); clearTimeout(tm); poser('pend'); } const b = bornes(); placer(Math.min(b.x, Math.max(4, prise.ox + dx)), Math.min(b.bas, Math.max(b.haut, prise.oy + dy))); };
  el.onpointerup = el.onpointercancel = () => { if (!prise) return; const p = prise; prise = null; el.classList.remove('porte'); if (p.bouge) { const b = bornes(); pos = { d: el.offsetLeft > b.x / 2 ? 1 : 0, y: (el.offsetTop - b.haut) / (b.bas - b.haut || 1) }; ecrire('pepite.pos', JSON.stringify(pos)); placer(); jouer('saute'); el.dataset.glisse = Date.now(); } };
  let touches = [];
  el.onclick = () => {
    if (Date.now() - (+el.dataset.glisse || 0) < 400) return; dernier = Date.now(); mot.classList.remove('la'); son('pop'); vibre(12);
    if (!ouvert) { touches = [...touches.filter(t => Date.now() - t < 1500), Date.now()]; if (touches.length > 2) { jouer('rit'); son('rit'); return; } jouer('coucou'); dire('Ton mot de passe, chef ?'); return; }
    touches = [...touches.filter(t => Date.now() - t < 1200), Date.now()]; clearTimeout(tClic);
    if (touches.length > 2) { jouer('rit'); son('rit'); vibre([10, 40, 10]); return; }
    tClic = setTimeout(() => { if (touches.length < 3) ouvrirChat(); }, 330);  // laisse le temps de le chatouiller
  };
  let tClic;
  /* Sons très courts, fabriqués ici, et vibration ; les deux se coupent dans Réglages. */
  let audio; const bruit = () => lire('pepite.son') !== 'non';
  function son(n) { if (!bruit()) return; try { audio ??= new AudioContext(); audio.resume?.(); const N = { pop: [[520, .05], [760, .06]], rit: [[700, .06], [880, .06], [700, .06], [980, .08]], gagne: [[523, .09], [659, .09], [784, .09], [1047, .16]], triste: [[392, .14], [330, .22]], note: [[660, .07]], achat: [[587, .08], [880, .1]], radio: [[392, .13], [494, .13], [587, .13], [784, .2], [587, .13], [659, .13], [784, .26]], ronron: [[96, .16], [88, .16], [98, .16], [86, .2]] }[n]; let t = audio.currentTime + .01; for (const [f, d] of N) { const o = audio.createOscillator(), g = audio.createGain(); o.type = 'sine'; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.045, t + .012); g.gain.exponentialRampToValueAtTime(.0001, t + d); o.connect(g).connect(audio.destination); o.start(t); o.stop(t + d + .02); t += d * .8; } } catch { /* pas de son ici */ } }
  function vibre(v) { try { if (bruit()) navigator.vibrate?.(v); } catch { /* pas de vibreur */ } }
  /* Ses yeux suivent le doigt. */
  addEventListener('pointermove', e => { if (calme.matches) return; const r = el.getBoundingClientRect(), dx = e.clientX - r.left - 34, dy = e.clientY - r.top - 34, l = Math.hypot(dx, dy) || 1; el.style.setProperty('--ex', (pos.d ? 1 : -1) * 3.5 * dx / Math.max(l, 60) + 'px'); el.style.setProperty('--ey', 2.5 * dy / Math.max(l, 60) + 'px'); clearTimeout(el._y); el._y = setTimeout(() => { el.style.setProperty('--ex', '0px'); el.style.setProperty('--ey', '0px'); }, 1200); }, { passive: true });
  /* Téléphone secoué : le tournis. */
  let sec = 0, secT = 0; addEventListener('devicemotion', e => { const a = e.accelerationIncludingGravity; if (!a) return; const f = Math.hypot(a.x || 0, a.y || 0, a.z || 0); if (f > 24) { if (Date.now() - secT > 900) sec = 0; secT = Date.now(); if (++sec === 4 && !calme.matches) { jouer('tournis'); vibre(30); dire('Oh là, ça tourne !', 2500); } } });
  /* Petite promenade le long du bas, puis retour contre un bord. */
  let marche = 0; function promener() { if (prise || chat.open || document.hidden || cache() || calme.matches || etat || innerWidth > 820 || document.querySelector('dialog[open]') || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName)) return; const b = bornes(); if (pos.y < .85) return; pos.d = pos.d ? 0 : 1; marche = Date.now(); el.classList.add('balade'); poser('marche-long'); fin = Date.now() + 5200; mot.classList.remove('la'); placer(pos.d ? b.x : 4, b.bas); clearTimeout(tm); tm = setTimeout(() => { el.classList.remove('balade'); ecrire('pepite.pos', JSON.stringify(pos)); repos(); }, 5200); }
  setInterval(() => { if (Date.now() - dernier > 12e3 && Math.random() < .4) promener(); }, 45e3);
  function ouvrirChat() {
    if (!window.PAGES || !montre) return; chat.showModal(); PAGES.Assistant(chat.querySelector('.ct'), montre); jouer('coucou'); chat.querySelector('.msgs').lastElementChild?.scrollIntoView({ block: 'end' });
  }
  chat.querySelector('.rond').onclick = () => chat.close();
  chat.addEventListener('click', e => { if (e.target === chat) chat.close(); });
  chat.addEventListener('close', () => { chat.querySelector('.ct').innerHTML = ''; dernier = Date.now(); jouer('saute'); dispatchEvent(new Event('pepite-ferme')); });

  /* Discret quand on lit ou qu'on écrit. */
  let tDis; const effacer = ms => { el.classList.add('discret'); mot.classList.remove('la'); clearTimeout(tDis); tDis = setTimeout(() => el.classList.remove('discret'), ms); }; addEventListener('scroll', () => effacer(900), { passive: true }); addEventListener('focusin', e => { if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) effacer(6e5); }); addEventListener('focusout', () => effacer(300));
  addEventListener('resize', () => placer());
  addEventListener('pointerdown', () => { dernier = Date.now(); }, { passive: true });
  setInterval(() => { if (document.hidden || calme.matches || Date.now() < fin + 400) return; if (etat || prise) return; if (Math.random() < .6) jouer(tirer()); }, 2600);

  window.PEPITE = {
    ecriteau(x, k, v) { x.dataset.p = v < 0 ? 'b' : 'h'; x.querySelector('.p-k').textContent = k; x.querySelector('.p-v').textContent = `${v < 0 ? '▼ −' : '▲ +'}${Math.abs(v).toFixed(1).replace('.', ',')} %`; },
    pancarte(k, v) { for (const x of [el, petit]) this.ecriteau(x, k, v); jouer('pancarte'); },
    dessin: DESSIN, tenue: () => el.dataset.t || '',
    jouer, dire, son, vibre, ouvrirChat,
    sons: bruit, regler(oui) { ecrire('pepite.son', oui ? 'oui' : 'non'); if (oui) son('pop'); },
    /* tenue : '', noel, halloween, fete, nuit, couronne ; antenne : penchée selon le marché */
    contexte({ argent, tenue, lunettes, antenne, teinte, niveau, ami }) { for (const x of [el, petit]) { x.dataset.c = teinte || ''; x.dataset.niv = niveau || 0; x.dataset.ami = ami || ''; x.dataset.f = antenne > 7 ? 'b' : antenne < -7 ? 'h' : ''; x.classList.toggle('argent', !!argent); x.classList.toggle('lunettes', !!lunettes); x.dataset.t = tenue || ''; x.style.setProperty('--m', (antenne || 0) + 'deg'); } },
    crypto(c, a = 'achat') { for (const t of document.querySelectorAll('.pep .sym')) { t.textContent = c; t.setAttribute('font-size', c.length > 4 ? 8 : 11); } jouer(a); },
    jauge(p) { jauge.hidden = p == null || cache(); if (p != null) jauge.firstChild.style.left = Math.max(0, Math.min(100, p)) + '%'; },
    ouvert: () => chat.open, fermer: () => chat.close(), occupe: () => Date.now() < fin, inactif: () => Date.now() - dernier,
    /* état qui dure (pense, cherche) ; vide : retour au calme */
    etat(a) { if (etat === (a || '')) return; etat = a || ''; if (Date.now() >= fin || etat) { clearTimeout(tm); fin = 0; repos(); } },
    entrer(ctx) { montre = ctx; ouvert = true; dernier = Date.now(); jouer('coucou'); },
    masquer(oui) { masque = !!oui; el.hidden = cache(); mot.classList.remove('la'); },
    affiche: () => lire('pepite') !== 'non', afficher(oui) { ecrire('pepite', oui ? 'oui' : 'non'); el.hidden = !oui; mot.classList.remove('la'); if (oui) jouer('coucou'); },
  };
  el.hidden = cache(); placer(); poser('respire'); if (!cache()) jouer(Math.random() < .5 ? 'tombe' : 'parachute');
})();
