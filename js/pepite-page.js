/* La page de Pépite : ses étapes, ses souvenirs, ses animations, la météo et les caresses. */
window.PEPPAGE = (() => {
  const { lit, met, quand } = PLUS, ETAPES = [['Bébé Pépite', 0], ['Petit Pépite', 10], ['Grand Pépite', 50], ['Maître Pépite', 100]];
  const ANIMS = { coucou: 'Coucou', danse: 'Danse', saute: 'Saut', charme: 'Clin d’œil', rit: 'Fou rire', gagne: 'Victoire', triste: 'Chagrin', surpris: 'Surprise', baille: 'Bâillement', pieces: 'Pile de pièces', journal: 'Journal', muscu: 'Muscu', cafe: 'Café', peche: 'Pêche', zen: 'Zen', jongle: 'Jonglage', surf: 'Surf', fusee: 'Fusée', pluie: 'Parapluie', neige: 'Neige', applaudit: 'Bravo', moonwalk: 'Moonwalk', roulade: 'Roulade', cachette: 'Cache-cache', manette: 'Jeu vidéo', boxe: 'Boxe', yoyo: 'Yoyo', parachute: 'Parachute', reverence: 'Révérence', selfie: 'Selfie', robot: 'Robot', arrose: 'Jardinage', telescope: 'Télescope', bulle: 'Chewing-gum', tournis: 'Tournis', caresse: 'Câlin', ...Object.fromEntries(Object.entries(AMIS.ANIMS).map(([k, v]) => [k, v[0]])) };
  let meteo = null, tm, timer; try { meteo = JSON.parse(lit('meteo', 'null')); } catch { meteo = null; }
  function souvenirs() {
    const t = [...S.sim.trades.map(x => ({ ...x, m: 'simulation' })), ...S.reel.trades.map(x => ({ ...x, m: 'réel' }))].sort((a, b) => a.sortie - b.sortie), l = [], d = +VIE.lire('debut'), g = t.find(x => x.pnl > 0), best = [...t].sort((a, b) => b.pnl - a.pnl)[0], r = t.find(x => x.m === 'réel');
    if (d) l.push([d, 'Notre rencontre']); if (t[0]) l.push([t[0].entree, `Le premier trade : ${nomC(t[0].paire.split('-')[0])}, en ${t[0].m}`]); if (g) l.push([g.sortie, `Le premier gain : ${masque(A(g.pnl))}, en ${g.m}`]); if (best?.pnl > 0 && best !== g) l.push([best.sortie, `Le plus beau gain : ${masque(A(best.pnl))}, en ${best.m}`]); if (r) l.push([r.entree, 'Le premier vrai achat']);
    for (const n of [10, 50, 100]) if (t[n - 1]) l.push([t[n - 1].sortie, `${n}ᵉ trade`]); if (d && Date.now() - d > 100 * 864e5) l.push([d + 100 * 864e5, '100 jours ensemble']); return l.sort((a, b) => b[0] - a[0]);
  }
  V.Pépite = () => {
    const n = VIE.trades(S), k = VIE.niveau(S), suiv = ETAPES[k + 1], deb = ETAPES[k][1], p = suiv ? 100 * (n - deb) / (suiv[1] - deb) : 100, src = document.querySelector('#pepite'), c = +VIE.lire('calins') || 0; clearTimeout(tm); setTimeout(() => jouer(CHAMBRE.dort() ? 'baille' : 'coucou'), 350);
    return `<div class="carte pp-carte"><div class="chambre">${CHAMBRE.scene()}<div id="ppg" class="pep ${src.classList.contains('argent') ? 'argent' : ''} ${src.classList.contains('lunettes') ? 'lunettes' : ''}" data-a="${repos()}" data-t="${src.dataset.t || ''}" data-niv="${k}" data-c="${src.dataset.c || ''}" data-ami="${src.dataset.ami || ''}" data-f="${src.dataset.f || ''}" style="width:${[150, 164, 178, 192][k]}px">${src.querySelector('svg').outerHTML}</div></div><h2>${ETAPES[k][0]}</h2><p class="petit doux">${c ? `${c} câlin${c > 1 ? 's' : ''}. ` : ''}Caresse-le, et touche ses objets.</p><div class="barre"><i style="width:${p}%"></i></div><p class="petit doux">${n} trade${n > 1 ? 's' : ''} terminé${n > 1 ? 's' : ''}${suiv ? `, il grandit à ${suiv[1]}` : ', taille maximum'}.</p><div class="actions"><button data-e="Jeux">Tenues et compagnons</button><button data-causer>Lui parler</button></div><div id="ch-am">${CHAMBRE.amenager()}</div></div>
 <h2>Ses animations</h2><div class="puces">${Object.entries(ANIMS).map(([a, t]) => `<button data-anim="${a}">${t}</button>`).join('')}</div>
 <h2>Souvenirs</h2><div class="liste">${souvenirs().map(([t, x]) => `<div class="ligne entre"><span>${x}</span><span class="petit doux">${new Date(t).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })}</span></div>`).join('') || '<p class="doux">Les premiers arrivent bientôt.</p>'}</div>`;
  };
  const repos = () => CHAMBRE.dort() ? 'dort' : 'respire';
  function jouer(a) { const z = $('ppg'); if (!z) return; clearTimeout(tm); z.dataset.a = 'x'; void z.offsetWidth; z.dataset.a = a; tm = setTimeout(() => { if (z.isConnected) z.dataset.a = repos(); }, a === 'parachute' ? 3400 : 3800); }
  let frot = 0, der = null, tR = 0; addEventListener('pointermove', e => { const z = e.target.closest?.('#ppg'); if (!z || (e.pointerType === 'mouse' && !e.buttons)) { der = null; return; } if (der) frot += Math.hypot(e.clientX - der[0], e.clientY - der[1]); der = [e.clientX, e.clientY]; if (frot > 420 && Date.now() - tR > 2600) { frot = 0; tR = Date.now(); jouer('caresse'); PEPITE.son('ronron'); PEPITE.vibre([18, 30, 18, 30, 18]); VIE.ecrire('calins', (+VIE.lire('calins') || 0) + 1); } }, { passive: true });

  /* --- météo : Open-Meteo, sans compte. On envoie seulement la position de la ville écrite par la personne. --- */
  const GENRE = c => [71, 73, 75, 77, 85, 86].includes(c) ? 'neige' : c >= 51 && c <= 99 ? 'pluie' : c <= 1 ? 'soleil' : 'nuages';
  async function chercherVille(v) {
    if (!v.trim()) { meteo = null; met('meteo', null); vue(1); return; }
    try { const r = (await (await fetch('https://geocoding-api.open-meteo.com/v1/search?count=1&language=fr&name=' + encodeURIComponent(v.trim().slice(0, 60)), { referrerPolicy: 'no-referrer' })).json()).results?.[0]; if (!r) { avis('Ville introuvable.'); return; } meteo = { n: r.name, la: +r.latitude.toFixed(2), lo: +r.longitude.toFixed(2) }; met('meteo', JSON.stringify(meteo)); await temps(); vue(1); avis(meteo.g ? `${meteo.n} : ${N(meteo.d, 0)} °C.` : 'Ville gardée.'); } catch { avis('La météo ne répond pas.'); }
  }
  async function temps() {
    if (!meteo) return; try { const c = (await (await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${meteo.la}&longitude=${meteo.lo}&current=temperature_2m,weather_code`, { referrerPolicy: 'no-referrer' })).json()).current; if (!c) return; Object.assign(meteo, { g: GENRE(c.weather_code), d: c.temperature_2m, t: Date.now() }); met('meteo', JSON.stringify(meteo)); } catch { /* au prochain essai */ }
  }
  function reagir() {
    if (!meteo?.g || Date.now() - meteo.t > 2 * 36e5 || PEPITE.occupe() || PEPITE.ouvert() || document.hidden) return; const a = { pluie: 'pluie', neige: 'neige' }[meteo.g];
    if (VIE.unJour('meteo')) VIE.dire(`${meteo.n} : ${N(meteo.d, 0)} °C, ${{ pluie: 'il pleut', neige: 'il neige !', soleil: 'grand ciel bleu', nuages: 'des nuages' }[meteo.g]}`, 5500); if (a) PEPITE.jouer(a); else if (meteo.g === 'soleil' && meteo.d > 26) PEPITE.jouer('charme');
  }
  setInterval(() => { if (!S || !meteo) return; if (!meteo.t || Date.now() - meteo.t > 18e5) temps().then(reagir); else if (Math.random() < .35) reagir(); }, 9e4); setTimeout(() => temps().then(reagir), 9e3);
  document.addEventListener('click', e => { if (!S) return; const b = e.target.closest('button'), d = b?.dataset; if (!d) return; if (d.anim) { jouer(d.anim); const s = { gagne: 'gagne', triste: 'triste', rit: 'rit', caresse: 'ronron' }[d.anim]; PEPITE.son(s || 'pop'); $('ppg').scrollIntoView({ block: 'center', behavior: calme() ? 'auto' : 'smooth' }); } else if ('causer' in d) PEPITE.ouvrirChat(); else if ('ville' in d) chercherVille($('mville').value); });
  const reglages = () => `<h2>Météo de Pépite</h2><p class="petit doux">Il sort le parapluie quand il pleut chez toi. Ta ville est envoyée à Open-Meteo, rien d’autre.</p><div class="sais" style="margin-top:10px"><input id="mville" placeholder="Ta ville" aria-label="Ta ville" value="${E(meteo?.n || '')}"><button data-ville>Garder</button></div>`;
  return { reglages, jouer, souvenirs, temps: () => meteo?.g && Date.now() - meteo.t < 3 * 36e5 ? meteo.g : '' };
})();
