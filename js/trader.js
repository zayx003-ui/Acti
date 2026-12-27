/* Écran « Trader » : la personne achète et vend elle-même, argent inventé, vrais prix Revolut X. Aucun ordre réel ne part d'ici. */
window.TRADER = (() => {
  const sy = p => p.split('-')[0], VIDE = { somme: 1000, cash: 1000, valeur: 1000, pos: [], trades: [], courbe: [] };
  let f = { c: 'BTC', m: '100', s: null, o: null }, plus = 8;
  const pct = (x, d = 1) => G(x, ' %', d), puces = (k, l, v) => `<div class="puces">${l.map(([x, n]) => `<button data-t${k}="${x ?? ''}" aria-pressed="${String(v ?? '') === String(x ?? '')}">${n}</button>`).join('')}</div>`;
  function page(S) {
    const m = S.main || VIDE, t = S.marche.find(x => sy(x.paire) === f.c) || S.marche[0]; if (!t) return '<p class="doux">Les prix arrivent.</p>'; f.c = sy(t.paire);
    const h = (t.h?.c || []).filter(x => x), v24 = h.length > 24 && t.bid ? 100 * (t.bid / h.at(-25) - 1) : null, mt = parseFloat(String(f.m).replace(/\s/g, '').replace(',', '.')), g = 100 * (m.valeur / m.somme - 1), bot = 100 * (S.sim.valeur / S.sim.somme - 1), ok = mt >= 1 && mt <= m.cash + .005, ec = t.ask && t.bid ? 100 * (t.ask / t.bid - 1) : null, x = attente ? 'disabled' : '';
    const pts = m.courbe.map(q => q[1]), nb = m.trades.length, gg = m.trades.filter(q => q.pnl > 0).length;
    return `<div class="carte plein"><p class="petit doux">Ton argent virtuel</p><p class="gros">${A(m.valeur)}</p><p>${pct(g, 2)} depuis le départ. ${A(m.cash)} disponibles.</p>${pts.length > 2 ? mini(pts, g, 320, 70) : ''}<div class="ligne entre petit doux" style="margin-top:8px"><span>Le bot, en simulation</span><b>${pct(bot, 2)}</b></div></div>
      ${m.pos.length ? `<h2>Tes positions</h2><div class="liste">${m.pos.map(p => `<div class="tpos"><span class="cr">${past(sy(p.paire))}<span><b>${E(nomC(sy(p.paire)))}</b><br><span class="petit doux">${A(p.paye)}</span></span></span><span class="n"><b>${G(p.gain)}</b><small>${pct(100 * p.gain / p.paye)}</small></span><button class="vend" data-tv="${E(p.id)}" ${x}>Vendre</button><span class="petit doux tdet">Acheté à ${P(p.entree_prix)}${p.stop ? `. Stop ${P(p.stop)}` : ''}${p.objectif ? `. Objectif ${P(p.objectif)}` : ''}</span></div>`).join('')}</div>` : ''}
      <h2>Acheter</h2><select id="tcr" aria-label="Crypto">${S.marche.map(q => sy(q.paire)).map(c => `<option value="${c}" ${c === f.c ? 'selected' : ''}>${E(nomC(c))}</option>`).join('')}</select>
      <div class="tpx"><div><b>${P(t.ask)}</b><small class="${v24 == null ? '' : ton(v24)}">${varia(v24)} en 24 h</small></div>${h.length > 5 ? mini(h, 100 * (h.at(-1) / h[0] - 1), 170, 56) : ''}</div>${ec > .3 ? `<p class="petit doux">Attention : ${N(ec, 2)} % d’écart entre achat et vente. Tu pars avec ce retard.</p>` : ''}
      <h3>Combien ?</h3><div class="somme"><input id="tm" inputmode="decimal" aria-label="Montant en euros virtuels" value="${E(f.m)}"><b style="font-size:26px">€</b></div>${puces('m', [[25, '25 €'], [100, '100 €'], [250, '250 €'], [Math.floor(m.cash), 'Tout']], f.m)}
      <h3>Vendre tout seul si ça baisse de</h3>${puces('s', [[null, 'Jamais'], [2, '2 %'], [5, '5 %'], [10, '10 %']], f.s)}
      <h3>Vendre tout seul si ça monte de</h3>${puces('o', [[null, 'Jamais'], [3, '3 %'], [10, '10 %'], [25, '25 %']], f.o)}
      <button class="fort large" data-ta style="margin-top:18px" ${x || !ok ? 'disabled' : ''}>${attente ? 'Le bot travaille…' : `Acheter ${E(nomC(f.c))}`}</button><p class="petit doux">Achat au vrai prix du moment, une à trois minutes après ton appui. Frais compris.</p>
      <h2>Tes trades</h2>${nb ? `<p class="petit doux">${gg} gagné${gg > 1 ? 's' : ''} sur ${nb}</p><div class="liste">${m.trades.slice(0, plus).map(q => `<div class="ligne entre"><span><b>${E(nomC(sy(q.paire)))}</b><br><span class="petit doux">${E(q.motif)}, ${D(q.sortie)}</span></span><span class="n"><b>${G(q.pnl)}</b><br><small>${pct(100 * q.pnl / q.paye)}</small></span></div>`).join('')}</div>${nb > plus ? '<button class="large" data-tplus style="margin-top:12px">Voir plus</button>' : ''}` : '<p class="doux">Ton premier trade t’attend.</p>'}
      <button data-tr style="margin-top:18px" ${x}>Repartir de zéro</button><p class="petit doux">Argent inventé. Rien ici ne touche tes vrais euros.</p>`;
  }
  const redessine = () => { const y = scrollY; vue(1); scrollTo(0, y); };
  addEventListener('input', e => { if (e.target.id === 'tm') { f.m = e.target.value; const v = parseFloat(f.m.replace(/\s/g, '').replace(',', '.')), b = document.querySelector('[data-ta]'); if (b && !attente) b.disabled = !(v >= 1 && v <= (S.main || VIDE).cash + .005); } });
  addEventListener('change', e => { if (e.target.id === 'tcr') { f.c = e.target.value; e.target.blur(); redessine(); } });
  addEventListener('click', async e => {
    const z = e.target.closest?.('[data-tm],[data-ts],[data-to],[data-ta],[data-tv],[data-tr],[data-tplus]'); if (!z || !S) return; const d = z.dataset, n = x => x === '' ? null : +x;
    if ('tm' in d) { f.m = d.tm; redessine(); } else if ('ts' in d) { f.s = n(d.ts); redessine(); } else if ('to' in d) { f.o = n(d.to); redessine(); } else if ('tplus' in d) { plus += 30; redessine(); }
    else if ('tv' in d) envoyer('main_vente', { position: d.tv });
    else if ('ta' in d) envoyer('main_achat', { paire: f.c + '-EUR', montant: Math.min(parseFloat(String(f.m).replace(/\s/g, '').replace(',', '.')), (S.main || VIDE).cash), stop: f.s, objectif: f.o });
    else if ('tr' in d && await demander('Repartir de zéro ?', 'Tes positions et tes trades virtuels seront effacés. Tu repars avec 1 000 € inventés.', 'Repartir')) envoyer('main_neuf', { montant: 1000 });
  });
  return { page, faits: S => S.main ? `ÉCRAN TRADER (la personne trade elle-même, argent inventé) : ${N(S.main.valeur, 2)} € pour ${N(S.main.somme, 0)} € au départ, ${S.main.pos.length} position(s) ouverte(s), ${S.main.trades.length} trade(s) terminé(s).\n` : '' };
})();
