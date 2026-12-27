/* Écran « Modes » : Mode actif et Mode lent, en argent inventé ou avec de vrais euros. Le réel demande toujours le mot de passe. */
window.MODES = (() => {
  const sy = p => p.split('-')[0], pct = (x, d = 1) => G(x, ' %', d), M = {
    actif: { nom: 'Mode actif', dit: 'Achète de petits creux sur le Bitcoin, l’Ether, Solana et XRP, et revend un peu plus haut.', rythme: 'Environ un trade tous les 2 ou 3 jours', test: 'Dans le test sur 10 mois : −17 %. Pour voir de l’action, pas pour gagner.', perte: 25 },
    lent: { nom: 'Mode lent', dit: 'Garde du Bitcoin et de l’Ether quand ils montent depuis des mois. Repasse en euros quand ça baisse.', rythme: 'Une décision par jour, peu d’ordres', test: 'La règle a réussi le test sur le passé. Pas encore prouvée en direct.', perte: 40 } };
  let detail = {};
  const de = (S, m, g) => S.poches?.liste?.[`${m}.${g}`], somme = {};
  function carte(S, m, g) {
    const x = M[m], p = de(S, m, g), on = p?.actif, tient = p?.pos.length, d = attente ? 'disabled' : '', v = p && 100 * (p.valeur / p.somme - 1), pts = p?.courbe.map(q => q[1]) || [], k = m + g; somme[k] ??= g === 'reel' ? '2' : '100';
    return `<div class="carte plein md"><div class="ligne entre"><h3>${x.nom}</h3><span class="etat ${on ? 'on' : ''}">${on ? 'Allumé' : tient ? 'Se termine' : 'Éteint'}</span></div>
      ${p && (on || tient || p.nb) ? `<p class="gros">${A(p.valeur)}</p><p>${pct(v, 2)} depuis le départ, ${A(p.somme)} au début</p>${pts.length > 3 ? mini(pts, v, 320, 60) : ''}` : `<p>${x.dit}</p>`}
      ${!on && p?.raison ? `<p class="petit doux">${E(p.raison)}</p>` : ''}
      ${tient ? `<div class="liste">${p.pos.map(q => `<div class="ligne entre"><span><b>${E(nomC(sy(q.paire)))}</b><br><span class="petit doux">${A(q.paye)} à ${P(q.entree_prix)}. Stop ${P(q.stop)}${q.objectif ? `. Objectif ${P(q.objectif)}` : ''}${g === 'reel' && !q.protege ? '. <span class="moins">Stop à reposer</span>' : ''}</span></span><b class="n">${pct(100 * q.gain / q.paye)}</b></div>`).join('')}</div>` : on ? `<p class="doux">Rien d’acheté. Il attend ${m === 'actif' ? 'un creux' : 'une vraie hausse'}.</p>` : ''}
      ${p?.trades.length ? `<button class="lien2" data-mtr="${k}">${p.nb} trade${p.nb > 1 ? 's' : ''}, ${p.gagnants} gagné${p.gagnants > 1 ? 's' : ''}</button>${detail[k] ? `<div class="liste petit">${p.trades.slice(0, 20).map(t => `<div class="ligne entre"><span>${E(nomC(sy(t.paire)))}<br><span class="doux">${E(t.motif)}, ${D(t.sortie)}</span></span><b class="n">${G(t.pnl)}</b></div>`).join('')}</div>` : ''}` : ''}
      <p class="petit doux">${x.rythme}. ${x.test} S’arrête à −${x.perte} %.</p>
      ${on ? `<div class="actions"><button data-mo="${m}" ${d}>Ne plus acheter</button><button data-mv="${m}" ${d}>Tout vendre</button></div>` : `<div class="mds"><div class="somme"><input inputmode="decimal" data-ms="${k}" aria-label="Somme pour le ${x.nom}" value="${E(somme[k])}" ${tient ? 'disabled' : ''}><b>€</b></div><button class="fort" data-ma="${m}" ${d}>${tient ? 'Rallumer' : 'Allumer'}</button></div>${tient ? `<button data-mv="${m}" ${d}>Tout vendre</button>` : ''}`}</div>`;
  }
  const page = (S, mode) => `${mode === 'reel' ? `<p>Tes vrais euros, ${S.poches?.max_reel ?? 5} € au maximum. Un seul mode à la fois.</p>` : '<p>Argent inventé, vrais prix.</p>'}${carte(S, 'actif', mode)}${carte(S, 'lent', mode)}<p class="petit doux">Chaque achat a un stop${mode === 'reel' ? ' posé chez Revolut X' : ''}. Lors d’une chute brutale, la vente peut se faire plus bas.</p>`;
  const bandeau = (S, mode) => ['actif', 'lent'].map(m => [m, de(S, m, mode)]).filter(([, p]) => p && (p.actif || p.pos.length)).map(([m, p]) => `<button class="carte plein bdm" data-e="Modes"><span><b>${M[m].nom}</b><br><span class="petit doux">${p.pos.length ? 'Tient ' + p.pos.map(q => sy(q.paire)).join(', ') : 'Attend le bon moment'}</span></span><span class="n"><b>${A(p.valeur)}</b><br>${pct(100 * (p.valeur / p.somme - 1), 2)}</span></button>`).join('');
  addEventListener('input', e => { const k = e.target.dataset?.ms; if (k) somme[k] = e.target.value; });
  addEventListener('click', async e => {
    const z = e.target.closest?.('[data-ma],[data-mo],[data-mv],[data-mtr]'); if (!z || !S) return; const d = z.dataset, g = mode;
    if (d.mtr) { detail[d.mtr] = !detail[d.mtr]; const y = scrollY; vue(1); scrollTo(0, y); return; }
    if (d.ma) {
      const m = d.ma, p = de(S, m, g), x = parseFloat(String(somme[m + g]).replace(/\s/g, '').replace(',', '.')), [a, b] = g === 'reel' ? [1, S.poches?.max_reel ?? 5] : [10, 100000];
      if (!p?.pos.length && !(x >= a && x <= b)) { avis(`Choisis entre ${a} et ${N(b, 0)} €.`); return; }
      if (g === 'reel' && !await demander(`Allumer le ${M[m].nom} avec ${A(p?.pos.length ? p.somme : x)} réels ?`, `${m === 'actif' ? 'Dans le test sur 10 mois, ce mode perd 17 %.' : 'Cette règle n’est pas encore prouvée en direct.'} Il s’arrête à −${M[m].perte} %, mais une chute brutale peut coûter plus : tu peux tout perdre. ${S.reel.actif ? 'L’ancien bot réel sera éteint. ' : ''}Extinction automatique après 100 jours. Tape ton mot de passe pour confirmer.`, 'Allumer', 1)) return;
      envoyer('mode_on', { mode: m, genre: g, montant: p?.pos.length ? p.somme : x });
    } else if (d.mo) { if (await demander('Ne plus acheter ?', 'Ce qui est déjà acheté garde son stop.', 'Ne plus acheter')) envoyer('mode_off', { mode: d.mo, genre: g, vendre: false }); }
    else if (await demander('Tout vendre ?', `Je vends tout et j’éteins le ${M[d.mv].nom}, en une à trois minutes.`, 'Tout vendre')) envoyer('mode_off', { mode: d.mv, genre: g, vendre: true });
  });
  return { page, bandeau, faits: S => ['reel', 'sim'].flatMap(g => ['actif', 'lent'].map(m => [m, g, de(S, m, g)])).filter(x => x[2]?.actif || x[2]?.pos.length).map(([m, g, p]) => `${M[m].nom} ${g === 'reel' ? 'RÉEL' : 'simulation'} : ${N(p.valeur, 2)} € pour ${N(p.somme, 2)} € au départ, tient ${p.pos.map(q => sy(q.paire)).join(', ') || 'rien'}, ${p.nb} trades finis. ${M[m].test}`).join('\n') + '\n' };
})();
