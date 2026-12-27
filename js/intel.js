/* Page Intelligence : marché, décisions, labo, protections. Lecture seule : rien ici ne peut acheter ni changer une règle. */
window.INTEL = (() => {
  const sy = p => p.split('-')[0], ong = [['m', 'Marché'], ['l', 'Labo'], ['p', 'Protections']];
  let o = 'm', labo = null;
  const lire = () => fetch('labo.json?' + Date.now()).then(r => r.ok ? r.json() : null).then(j => { labo = j || 0; if (window.PAGE?.ecran() === 'Intelligence') vue(1); }).catch(() => { labo = 0; });
  setTimeout(lire, 1500);
  const pct = (x, d = 1) => G(x, ' %', d), ligne = (a, b, c = '') => `<div class="ligne entre"><span>${a}${c ? `<br><span class="petit doux">${c}</span>` : ''}</span><b class="n">${b}</b></div>`;
  const vide = t => `<p class="doux">${t}</p>`;

  /* --- marché --- */
  const tend = x => x.d?.indicateurs?.t1j;
  function contexte(S) {
    const b = S.marche.find(x => sy(x.paire) === 'BTC')?.d?.indicateurs, l = S.marche.map(tend).filter(x => x != null), n = k => l.filter(x => x === k).length;
    if (!b || b.t1j == null) return null;
    return { nom: b.t1j === 1 ? 'Hausse' : b.t1j === -1 ? 'Baisse' : 'Incertain', accord: b.t1j === b.t4h, haut: n(1), bas: n(-1), flou: n(0), tout: l.length, agite: b.agite };
  }
  function inhabituel(S) {
    const r = [];
    for (const x of S.marche) {
      const i = x.d?.indicateurs, c = x.h?.c, h = c?.length > 2 && x.bid && c.at(-2) ? 100 * (x.bid / c.at(-2) - 1) : null; if (!i) continue; const f = [];
      if (i.rvol >= 3) f.push([i.rvol / 3, `${N(i.rvol, 1)} fois plus d’échanges que d’habitude`]); if (i.agite >= 2) f.push([i.agite / 2, `${N(i.agite, 1)} fois plus agité que d’habitude`]); if (Math.abs(h) >= 4) f.push([Math.abs(h) / 4, `${h > 0 ? '+' : ''}${N(h, 1)} % en deux heures environ`]);
      if (f.length) r.push({ x, f, k: Math.max(...f.map(z => z[0])) });
    }
    return r.sort((a, b) => b.k - a.k).slice(0, 6);
  }
  function marche(S) {
    const c = contexte(S), l = inhabituel(S); if (!c) return vide('Le contexte arrive à la prochaine analyse.');
    const phrase = c.nom === 'Hausse' ? 'Le Bitcoin monte sur plusieurs jours.' : c.nom === 'Baisse' ? 'Le Bitcoin baisse sur plusieurs jours.' : 'Pas de direction claire.';
    return `<div class="carte plein"><p class="petit doux">Contexte du marché</p><p class="gros">${c.nom}</p><p>${phrase}${c.accord ? '' : ' Le court terme dit autre chose : prudence.'}</p>
      <div class="part3" role="img" aria-label="${c.haut} en hausse, ${c.flou} incertaines, ${c.bas} en baisse">${[['plus', c.haut], ['doux', c.flou], ['moins', c.bas]].map(([k, n]) => n ? `<i class="f-${k}" style="flex:${n}"></i>` : '').join('')}</div>
      <p class="petit">${c.haut} crypto${c.haut > 1 ? 's' : ''} en hausse, ${c.flou} incertaine${c.flou > 1 ? 's' : ''}, ${c.bas} en baisse</p></div>
      <h2>Ce qui sort de l’ordinaire</h2>${l.length ? `<div class="liste">${l.map(({ x, f }) => `<div><button data-fx="${E(x.paire)}"><b class="jg-n">${LOGO(sy(x.paire))}${E(nomC(sy(x.paire)))}</b><br><span class="petit doux">${f.map(z => z[1]).join(', ')}</span></button></div>`).join('')}</div>` : vide('Rien d’inhabituel.')}<p class="petit doux">Inhabituel ne veut pas dire bonne affaire.</p>`;
  }

  /* --- labo --- */
  const mois = t => new Date(t).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' });
  const bien = l => l.criteres && Object.values(l.criteres).filter(Boolean).length, regle = (nom, g, k, u, at) => `<div><button ${at}><span class="ligne entre"><b>${E(nom)}</b><b class="n">${g}</b></span><span class="ligne entre petit doux"><span>${k === 4 ? '<span class="plus">4 contrôles sur 4</span>' : `${k} contrôle${k > 1 ? 's' : ''} sur 4`}</span><span>${u}</span></span></button></div>`;
  /* La règle qui tourne : la grille, allumée par le vote. */
  function laGrille(g) {
    const l = g.lignes.find(x => x.id === 'hausse'), p = l.periodes, an = t => new Date(t).getFullYear(), r = l.rythme;
    return `<div class="carte plein"><p class="petit doux">La grille du bot, testée de ${an(g.debut)} à ${an(g.fin)}</p><p class="gros">${bien(l)} contrôles sur 4</p><p>Sur la fin, jamais vue pendant le choix : ${pct(p.verification.rendement, 0)}, avec une pire baisse de ${N(p.verification.baisse, 0)} %. Sur le début, la pire baisse était de ${N(p.reglage.baisse, 0)} %.</p></div>
      <h2>Année par année</h2><div class="annees">${Object.entries(l.annees).map(([a, v]) => { const m = Math.max(...Object.values(l.annees).map(Math.abs)); return `<div><span>${a}</span><span class="tige"><i class="${v >= 0 ? 'f-plus' : 'f-moins'}" style="width:${Math.max(1, 50 * Math.abs(v) / m)}%;${v >= 0 ? 'left:50%' : 'right:50%'}"></i></span><b>${pct(v, 0)}</b></div>`; }).join('')}</div>
      <h2>À quel rythme ?</h2><div class="nts"><div><small>Ordres par mois</small><b>${N(l.par_mois, 0)}</b><small>en moyenne</small></div>${r ? `<div><small>Grille ouverte</small><b>${N(r.ouvert, 0)} %</b><small>du temps</small></div><div><small>Jours avec un ordre</small><b>${N(r.actifs, 0)} %</b></div><div><small>Plus longue pause</small><b>${r.pause} jours</b><small>jusqu’en ${mois(r.pause_fin)}</small></div>` : ''}</div>
      <h2>Et sans le vote ?</h2><div class="liste">${g.lignes.filter(x => x.id !== 'hausse').map(x => ligne(x.titre.replace('Grille ', '').replace(/^./, c => c.toUpperCase()), pct(x.periodes.verification.rendement, 0), `Pire baisse ${N(Math.max(x.periodes.reglage.baisse, x.periodes.verification.baisse), 0)} %. ${bien(x)} contrôle${bien(x) > 1 ? 's' : ''} sur 4`)).join('')}${ligne('Garder Bitcoin et Ether', pct(g.garder.verification.rendement, 0), `Pire baisse ${N(g.garder.verification.baisse, 0)} %`)}</div><p class="petit doux">Prix en dollars, frais compris, sur la fin de la période. Le passé ne garantit rien.</p>${autres(g.candidates)}`;
  }
  /* La même grille sur d'autres cryptos, et l'essai PEPE. */
  function autres(c) {
    if (!c) return ''; const l = c.cryptos.filter(x => x.c !== 'PEPE').sort((a, b) => b.ok - a.ok || a.baisse - b.baisse), pe = c.cryptos.find(x => x.c === 'PEPE'), [duo, tout] = c.paniers, n = tout.cryptos.length;
    return `<h2>Et sur d’autres cryptos ?</h2><p class="petit doux">Proposée dans Réglages si la grille a gagné au début et à la fin, avec une pire baisse sous ${c.baisse_max} %, et si acheter sur Revolut X ne coûte pas trop cher.</p><div class="liste">${l.map(x => ligne(`<span class="jg-n">${LOGO(x.c)}${E(nomC(x.c))}</span>`, !x.ok ? '<span class="doux">Non</span>' : S.grille.possibles[x.c] ? 'Proposée' : '<span class="doux">Écart trop cher</span>', `Début ${pct(x.debut, 0)}, fin ${pct(x.fin, 0)}, pire baisse ${N(x.baisse, 0)} %`)).join('')}</div>
      ${n > 2 ? `<h2>Deux cryptos ou ${n} ?</h2><div class="liste">${ligne('Bitcoin et Ether', pct(duo.fin, 0), `Pire baisse ${N(Math.max(duo.debut_baisse, duo.fin_baisse), 0)} %`)}${ligne(`Les ${n} ensemble`, pct(tout.fin, 0), `Pire baisse ${N(Math.max(tout.debut_baisse, tout.fin_baisse), 0)} %`)}</div><p class="petit doux">Sur la fin de la période. Les cryptos en plus sont choisies après coup : leur passé est flatteur.</p>` : ''}
      ${pe ? `<h2>Et Pepe ?</h2><p>Sur ${N(pe.jours / 365, 1)} ans : ${pct(pe.toujours, 0)} sans le vote, avec une pire baisse de ${N(pe.toujours_baisse, 0)} %. C’est pour ça qu’elle joue en argent virtuel.</p>` : ''}`;
  }
  /* Ce que les pertes apprennent : cinq ans rejoués, leçons prises au début, jugées à la fin. */
  function pertes(P) {
    const f = P.filtre, so = P.sortie, an = t => new Date(t).getFullYear(), n = P.lecons.length, gagne = f.avant.moyenne != null && f.apres.moyenne != null ? f.apres.moyenne - f.avant.moyenne : null;
    /* 0,43 % : deux fois 0,09 de frais, 0,15 d’écart et deux fois 0,05 de glissement, les valeurs de l’étude */
    return `<h2>Ce que les pertes apprennent</h2><p class="petit doux">${N(P.n, 0)} achats de l’ancienne règle rejoués, ${P.cryptos} cryptos, de ${an(P.debut)} à ${an(P.fin)}.</p>
      <div class="nts">${P.annees.map(x => `<div><small>${x.an}</small><b>${pct(x.moyenne, 2)}</b><small>hasard ${pct(x.hasard, 2)}</small></div>`).join('')}</div>
      <p>${P.annees.every(x => x.moyenne < 0) ? 'Il perd chaque année' : 'Il ne gagne pas chaque année'}${P.annees.every(x => Math.abs(x.moyenne - x.hasard) < .25) ? ', et fait pareil que des achats au hasard' : ''}. Les frais et l’écart coûtent environ 0,43 % par aller-retour : c’est la plus grosse part de la perte.</p>
      ${n ? `<h3>Ce que les perdants ont en commun</h3><div class="liste">${P.lecons.map(x => ligne(`${E(x.nom)} : ${E(x.cas)}`, pct(x.moyenne, 2), `Au début. À la fin : ${x.moyenne2 == null ? 'pas assez de cas' : pct(x.moyenne2, 2)}`)).join('')}</div>` : '<p>Rien de net : les trades perdants ne se ressemblent pas assez pour en tirer une règle sûre.</p>'}
      <div class="liste">${n ? ligne('En évitant ces cas', pct(f.apres.moyenne, 2), `Sur la fin de la période. Sans rien éviter : ${pct(f.avant.moyenne, 2)}`) : ''}${ligne('Meilleure façon de vendre', pct(so.fin.moyenne, 2), `${E(so.nom[0].toUpperCase() + so.nom.slice(1))}. Au hasard, avec la même sortie : ${pct(so.hasard, 2)}`)}</div>
      <p class="petit doux">${f.tient ? 'Ces leçons tiennent sur une période jamais vue.' : n && gagne > 0 ? 'Ces leçons aident un peu, mais pas assez pour être sûr que ce n’est pas de la chance.' : n ? 'Ces leçons ne tiennent pas sur une période jamais vue. Le bot ne les applique pas.' : ''} ${N(P.perdants_verts, 0)} % des perdants avaient d’abord gagné au moins autant que ce qu’ils risquaient.</p>`;
  }
  function leLabo() {
    if (labo === null) return '<i class="os" style="height:180px"></i>'; if (!labo?.lignes) return vide('Les premiers résultats arrivent bientôt.');
    const L = labo.lentes, D2 = labo.idees, g = labo.garder.verification, mc = labo.monte_carlo, an = t => new Date(t).getFullYear();
    return `${labo.grille ? laGrille(labo.grille) : ''}
      ${L ? `<h2>Règles lentes, de ${an(L.debut)} à ${an(L.fin)}</h2><div class="liste">${L.lignes.map((l, i) => regle(l.nom, '−' + N(l.periodes.verification.baisse, 0) + ' %', bien(l), 'pire baisse', `data-ll="${i}"`)).join('')}<div class="ligne entre"><span>Garder Bitcoin et Ether</span><b class="n">−${N(L.lignes.find(l => l.id === 'duo200').periodes.verification.garder.baisse, 0)} %</b></div></div>` : ''}
      ${D2 ? `<h2>Nouvelles idées</h2><p class="petit doux">${D2.lignes.length} idées écrites avant le test, puis jugées sur plusieurs années.</p><div class="liste">${[...D2.lignes.keys()].sort((x, y) => bien(D2.lignes[y]) - bien(D2.lignes[x])).map(i => { const l = D2.lignes[i]; return regle(l.nom, '−' + N(l.periodes.verification.baisse, 0) + ' %', bien(l), 'pire baisse', `data-li="${i}"`); }).join('')}</div>
        <h2>100 jours, un coup de chance ?</h2><p class="petit doux">${D2.solide.every(x => x.ok) ? 'Non : toutes les durées essayées font mieux que garder, pour le risque pris.' : `${D2.solide.filter(x => x.ok).length} durées sur ${D2.solide.length} font mieux que garder, pour le risque pris.`}</p><div class="nts">${D2.solide.map(x => `<div><small>${x.jours} jours</small><b>−${N(x.baisse, 0)} %</b><small>pire baisse</small></div>`).join('')}</div>${D2.ailleurs?.length ? `<h2>Le vote sur ${D2.ailleurs.length} autres cryptos</h2><p>Il a baissé moins qu’en gardant sur <b>${D2.ailleurs.filter(x => x.moins).length}</b>, mais il n’a gagné de l’argent que sur <b>${D2.ailleurs.filter(x => x.rendement > 0).length}</b>.</p><p class="petit doux">Il protège des grosses chutes. Il ne choisit pas les bonnes cryptos à ta place.</p>` : ''}` : ''}
      ${labo.pertes ? pertes(labo.pertes) : ''}
      <h2>L’ancienne règle rapide</h2><p class="petit doux">Vrais prix Revolut X, ${labo.cryptos} cryptos, entre ${mois(labo.coupe)} et ${mois(labo.fin)}.</p><div class="liste">${labo.lignes.map((l, i) => regle(l.nom, pct(l.periodes.verification.moyenne, 2), bien(l), 'par trade', `data-lb="${i}"`)).join('')}</div>
      <h2>La note sert-elle ?</h2><div class="nts">${labo.notes.map(x => `<div><small>${x.de ? x.a > 100 ? '80 et plus' : `${x.de} à ${x.a - 1}` : 'Moins de 60'}</small><b>${pct(x.moyenne, 2)}</b><small>${x.n} signaux</small></div>`).join('')}</div>
      ${mc.milieu == null ? '' : `<h2>Après 100 trades, style Équilibré</h2>${ligne('Cas malchanceux', pct(mc.bas, 0))}${ligne('Cas du milieu', pct(mc.milieu, 0))}${ligne('Cas chanceux', pct(mc.haut, 0))}<p class="petit doux">5 000 tirages à partir des trades du test. Ce n’est pas une prédiction.</p>`}
      <p class="petit doux">Garder les 11 cryptos principales sur la même période : ${pct(g, 0)}. Tout est retesté chaque dimanche.</p>`;
  }
  function lente(i, L = labo.lentes) {
    const l = L.lignes[i], a = l.periodes.reglage, v = l.periodes.verification;
    fiche(`<div class="ligne entre"><h3>${E(l.nom)}</h3><button class="rond" data-fermer aria-label="Fermer">×</button></div><div class="liste">${L.criteres.map(([k, n]) => ligne(E(n), l.criteres[k] ? '<span class="plus">Oui</span>' : '<span class="moins">Non</span>')).join('')}</div>
      <table><tr><th><th>${mois(l.debut ?? L.debut).slice(-4)}–${mois(l.coupe ?? L.coupe).slice(-4)}<th>${mois(l.coupe ?? L.coupe).slice(-4)}–${mois(l.fin ?? L.fin).slice(-4)}</tr>${[['Résultat', x => pct(x.rendement, 0)], ['En gardant', x => pct(x.garder.rendement, 0)], ['Pire baisse', x => N(x.baisse, 0) + ' %'], ['Pire baisse en gardant', x => N(x.garder.baisse, 0) + ' %'], ['Temps investi', x => N(x.investi, 0) + ' %'], ['Ordres', x => x.ordres]].map(([n, f]) => `<tr><td>${n}<td>${f(a)}<td>${f(v)}</tr>`).join('')}</table>${l.par_mois ? `<p class="petit" style="margin-top:8px">Environ ${N(l.par_mois, l.par_mois < 10 ? 1 : 0)} ordres par mois${l.cryptos?.length > 2 ? `, sur ${l.cryptos.length} cryptos` : ''}.</p>` : ''}<p class="petit doux" style="margin-top:8px">Prix en dollars de Binance, pour le test seulement. Coût compté : ${L.cout ? N(L.cout, 2) + ' %' : 'de 0,2 à 0,3 %'} par ordre. Le passé ne garantit rien : la règle peut perdre longtemps.</p>`);
  }
  function essai(i) {
    const l = labo.lignes[i], v = l.periodes.verification, r = l.periodes.reglage;
    fiche(`<div class="ligne entre"><h3>${E(l.nom)}</h3><button class="rond" data-fermer aria-label="Fermer">×</button></div><div class="liste">${labo.criteres.map(([k, n]) => ligne(E(n), l.criteres[k] ? '<span class="plus">Oui</span>' : '<span class="moins">Non</span>')).join('')}</div>
      <table><tr><th><th>Début<th>Vérification</tr>${[['Signaux', x => x.signaux], ['Par trade', x => pct(x.moyenne, 2)], ['Estimation basse', x => pct(x.bas, 2)], ['Gagnants', x => x.gagnants == null ? '—' : N(x.gagnants, 0) + ' %'], ['Au hasard', x => pct(x.moyenne_hasard, 2)], ['Portefeuille', x => pct(x.rendement, 0)], ['Pire baisse', x => N(x.baisse, 0) + ' %']].map(([n, f]) => `<tr><td>${n}<td>${f(r)}<td>${f(v)}</tr>`).join('')}</table><p class="petit doux" style="margin-top:8px">Portefeuille : 11 cryptos, une position à la fois, frais compris. Le passé ne garantit rien.</p>`);
  }

  /* --- protections --- */
  const oui = (k, a, b, c = '') => `<div class="ligne prot"><i class="pt ${k}"></i><span>${a}${c ? `<br><span class="petit doux">${c}</span>` : ''}</span><b class="n">${b}</b></div>`;
  function protections(S) {
    const c = S.reel, g = S.grille, d = Object.entries(S.douteuses || {}), [bons, tout] = S.donnees, perte = 100 * (1 - c.valeur / c.somme), max = S.reglages.perte_totale, n = Object.values(g.cases).reduce((a, x) => a + x.etages.filter(e => e.ordre).length, 0);
    return `<div class="liste">${oui(c.actif ? 'ok' : 'att', 'Grille', c.actif ? 'Allumée' : 'Éteinte', c.actif ? `Jusqu’au ${J(c.expire)}` : 'Elle ne fait rien sans ton accord')}
      ${oui(n || !c.occupee.length ? 'ok' : 'att', 'Ordres en attente', String(n), 'Ils vivent chez Revolut X')}
      ${oui(perte < max ? 'ok' : 'non', 'Perte totale', `${N(Math.max(0, perte), 1)} % sur ${N(max, 0)} %`, 'Au-delà, tout est annulé et vendu. Vérifié toutes les 30 minutes environ')}
      ${oui('ok', 'Maximum confié', `${S.plafond} €`, 'Écrit dans le code')}
      ${oui(tout && bons < tout / 2 ? 'non' : 'ok', 'Prix contrôlés', tout ? `${bons} sur ${tout}` : 'à venir', d.length ? 'Douteux : ' + d.slice(0, 8).map(x => sy(x[0])).join(', ') + (d.length > 8 ? '…' : '') : 'Aucune donnée douteuse')}
      ${oui('ok', 'Version du bot', E(S.version), 'Seule une version qui réussit tous les tests tourne')}</div>
      <p class="petit doux">Avant d’ouvrir une grille, le bot vérifie que le prix est récent, proche du marché mondial, et que l’écart entre achat et vente est petit. Rien ne bloque jamais une vente.</p>`;
  }

  addEventListener('click', e => {
    const z = e.target.closest?.('[data-it],[data-lb],[data-ll],[data-li]'); if (!z) return; const d = z.dataset;
    if (d.it) { o = d.it; if (o === 'l' && !labo) lire(); vue(1); } else if (d.lb) essai(+d.lb); else if (d.ll) lente(+d.ll); else if (d.li) lente(+d.li, labo.idees);
  });
  return {
    page: S => `${seg('it', ong, o)}<div class="intel">${o === 'm' ? marche(S) : o === 'l' ? leLabo() : protections(S)}</div>`,
    /* Pour Pépite : des faits, jamais une conclusion. */
    faits(S) {
      const c = contexte(S), i = inhabituel(S), g = labo?.grille?.lignes.find(x => x.id === 'hausse');
      return `${c ? `CONTEXTE (écran Intelligence) : ${c.nom.toLowerCase()} ; en hausse : ${c.haut} cryptos, en baisse : ${c.bas}. ` : ''}${i.length ? `Inhabituel : ${i.slice(0, 3).map(x => `${sy(x.x.paire)}, ${x.f[0][1]}`).join(' ; ')}. ` : ''}${g ? `LABO, la grille avec le vote sur le passé : fin de période ${N(g.periodes.verification.rendement, 0)} %, pire baisse ${N(g.periodes.reglage.baisse, 0)} % ; par an : ${Object.entries(g.annees).map(([a, v]) => `${a} ${N(v, 0)} %`).join(', ')} ; ${N(g.par_mois, 0)} ordres par mois en moyenne${g.rythme ? `, plus longue pause ${g.rythme.pause} jours` : ''}. ` : ''}${labo?.lignes ? `L’ANCIENNE RÈGLE rapide, retirée, perdait en moyenne ${N(labo.lignes[1].periodes.verification.moyenne, 2)} % par trade.` : ''}\n`;
    },
    onglet: k => { o = k; vue(1); }, labo: () => labo
  };
})();
