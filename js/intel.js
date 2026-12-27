/* Page Intelligence : marché, décisions, labo, protections. Lecture seule : rien ici ne peut acheter ni changer une règle. */
window.INTEL = (() => {
  const sy = p => p.split('-')[0], ong = [['m', 'Marché'], ['d', 'Décisions'], ['l', 'Labo'], ['p', 'Protections']];
  let o = 'm', labo = null, combien = 12;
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
    const phrase = c.nom === 'Hausse' ? 'Le Bitcoin monte sur plusieurs jours.' : c.nom === 'Baisse' ? 'Le Bitcoin baisse sur plusieurs jours. Le bot n’achète rien.' : 'Pas de direction claire.';
    return `<div class="carte plein"><p class="petit doux">Contexte du marché</p><p class="gros">${c.nom}</p><p>${phrase}${c.accord ? '' : ' Le court terme dit autre chose : prudence.'}</p>
      <div class="part3" role="img" aria-label="${c.haut} en hausse, ${c.flou} incertaines, ${c.bas} en baisse">${[['plus', c.haut], ['doux', c.flou], ['moins', c.bas]].map(([k, n]) => n ? `<i class="f-${k}" style="flex:${n}"></i>` : '').join('')}</div>
      <p class="petit">${c.haut} crypto${c.haut > 1 ? 's' : ''} en hausse, ${c.flou} incertaine${c.flou > 1 ? 's' : ''}, ${c.bas} en baisse</p></div>
      <h2>Ce qui sort de l’ordinaire</h2>${l.length ? `<div class="liste">${l.map(({ x, f }) => `<div><button data-fx="${E(x.paire)}"><b>${E(nomC(sy(x.paire)))}</b><br><span class="petit doux">${f.map(z => z[1]).join(', ')}</span></button></div>`).join('')}</div>` : vide('Rien d’inhabituel.')}<p class="petit doux">Inhabituel ne veut pas dire bonne affaire.</p>`;
  }

  /* --- décisions --- */
  const statut = (m, mode) => { const r = m.refus?.[mode === 'reel' ? 'Réel' : 'Simulation']; return m.dec !== 'BUY' ? [0, m.raisons[0] || 'Refusé'] : r ? [0, r] : [1, 'Acheté']; };
  const issue = m => m.suite ? pct(m.suite[0]) : '<span class="doux">en cours</span>';
  function decisions(S, mode) {
    const l = S.memoire || [], b = S.bilan_memoire, x = S[mode].autopsie, au = `<h2>Autopsie des pertes</h2>${x?.n ? `<div class="nts">${[['Stop utile', x.utile], ['Sorti trop tôt', x.tot], ['Sans effet', x.neutre]].map(([n, k]) => `<div><small>${n}</small><b>${k}</b></div>`).join('')}</div><p class="petit doux">24 heures après chaque perte, le prix avait bougé de ${pct(x.h24, 1)} en moyenne.${x.n < 20 ? ` Avec ${x.n} perte${x.n > 1 ? 's' : ''}, trop tôt pour conclure.` : x.h24 < 0 ? ' Les stops évitent pire.' : ' Les stops partent peut-être trop tôt.'}</p>` : vide('Chaque perte est examinée 24 heures plus tard : le stop a-t-il évité pire ?')}`;
    if (!l.length) return vide('Aucun signal depuis la mise à jour. Le bot en garde maintenant la trace, achetés ou refusés.') + au;
    return `<div class="kpi">${[['Signaux acceptés', b.gardes], ['Signaux refusés', b.refuses]].map(([n, [k, v]]) => `<div><small>${n}</small><b>${k ? pct(v, 2) : '—'}</b><small>${k ? `en moyenne, sur ${k}` : 'pas encore de résultat'}</small></div>`).join('')}</div>${b.gardes[0] + b.refuses[0] < 30 ? '<p class="petit doux">Trop peu de cas pour conclure.</p>' : ''}
      <h2>Chaque signal</h2><div class="liste">${l.slice(0, combien).map(m => { const [ok, t] = statut(m, mode); return `<div><button data-md="${E(m.id)}"><span class="ligne entre"><b>${E(nomC(sy(m.p)))}</b><b class="n">${issue(m)}</b></span><span class="ligne entre petit doux"><span>${ok ? '<span class="mode">Acheté</span>' : 'Refusé : ' + E(virg(t))}</span><span class="n">${D(m.t)}</span></span></button></div>`; }).join('')}</div>${l.length > combien ? '<button class="large" data-mplus style="margin-top:12px">Voir plus</button>' : ''}<p class="petit doux">Le pourcentage : ce que l’achat a donné, ou aurait donné, frais compris.</p>${au}`;
  }
  function detail(id) {
    const m = S.memoire.find(x => x.id === id); if (!m) return; const li = l => l.length ? `<ul>${l.map(x => `<li>${E(virg(x))}</li>`).join('')}</ul>` : vide('Rien.'), r = Object.entries(m.refus || {});
    fiche(`<div class="ligne entre"><h3>${E(nomC(sy(m.p)))}</h3><button class="rond" data-fermer aria-label="Fermer">×</button></div><p class="doux petit">${D(m.t)}, ${E(S.noms[m.strat])}</p>
      <div class="kpi fch"><div><small>Note</small><b>${m.note}</b><small>minimum ${m.min}</small></div><div><small>Résultat</small><b>${issue(m)}</b><small>${m.suite ? E(m.suite[1]) : 'pas fini'}</small></div><div><small>Stop</small><b>−${N(m.stop, 1)} %</b></div><div><small>Objectif</small><b>+${N(m.but, 1)} %</b></div></div>
      ${m.raisons.length ? `<h3>Pourquoi refusé</h3>${li(m.raisons)}` : ''}${r.length ? `<h3>Réponse de la Garde</h3>${li(r.map(([k, v]) => `${k} : ${v}`))}` : ''}<h3>Pour</h3>${li(m.pour)}<h3>Contre</h3>${li(m.contre)}<p class="petit doux">Règles version ${E(m.v)}. Écrit au moment de la décision, jamais modifié.</p>`);
  }

  /* --- labo --- */
  const mois = t => new Date(t).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' });
  const bien = l => l.criteres && Object.values(l.criteres).filter(Boolean).length, regle = (nom, g, k, u, at) => `<div><button ${at}><span class="ligne entre"><b>${E(nom)}</b><b class="n">${g}</b></span><span class="ligne entre petit doux"><span>${k === 4 ? '<span class="plus">4 contrôles sur 4</span>' : `${k} contrôle${k > 1 ? 's' : ''} sur 4`}</span><span>${u}</span></span></button></div>`;
  function enDirect() {
    const d = S.lent; if (!d) return ''; const j = Math.floor((S.now - d.debut) / 864e5);
    return `<h2>Essai en direct</h2><p class="petit doux">100 € inventés par règle, vrais prix. ${j < 1 ? 'Commencé aujourd’hui.' : `Depuis ${j} jour${j > 1 ? 's' : ''}.`}${j < 90 ? ' Il faut au moins trois mois pour juger.' : ''}</p><div class="liste">${d.comptes.map(c => `<div class="ligne entre"><span>${E(c.nom)}<br><span class="petit doux">${c.tient.length ? 'Tient : ' + c.tient.map(k => E(nomC(k))).join(' et ') : d.decide ? 'Reste en euros' : 'Première décision bientôt'}${c.id === 'creux' ? '. Pas prouvée, mais elle achète souvent' : ''}</span></span><b class="n">${pct(c.gain, 1)}</b></div>`).join('')}<div class="ligne entre"><span>Garder Bitcoin et Ether</span><b class="n">${pct(d.garder, 1)}</b></div></div>`;
  }
  /* Ce que les pertes apprennent : cinq ans rejoués, leçons prises au début, jugées à la fin. */
  function pertes(P) {
    const f = P.filtre, so = P.sortie, an = t => new Date(t).getFullYear(), n = P.lecons.length, gagne = f.avant.moyenne != null && f.apres.moyenne != null ? f.apres.moyenne - f.avant.moyenne : null;
    /* 0,43 % : deux fois 0,09 de frais, 0,15 d’écart et deux fois 0,05 de glissement, les valeurs de l’étude */
    return `<h2>Ce que les pertes apprennent</h2><p class="petit doux">${N(P.n, 0)} achats du bot rejoués, ${P.cryptos} cryptos, de ${an(P.debut)} à ${an(P.fin)}.</p>
      <div class="nts">${P.annees.map(x => `<div><small>${x.an}</small><b>${pct(x.moyenne, 2)}</b><small>hasard ${pct(x.hasard, 2)}</small></div>`).join('')}</div>
      <p>${P.annees.every(x => x.moyenne < 0) ? 'Il perd chaque année' : 'Il ne gagne pas chaque année'}${P.annees.every(x => Math.abs(x.moyenne - x.hasard) < .25) ? ', et fait pareil que des achats au hasard' : ''}. Les frais et l’écart coûtent environ 0,43 % par aller-retour : c’est la plus grosse part de la perte.</p>
      ${n ? `<h3>Ce que les perdants ont en commun</h3><div class="liste">${P.lecons.map(x => ligne(`${E(x.nom)} : ${E(x.cas)}`, pct(x.moyenne, 2), `Au début. À la fin : ${x.moyenne2 == null ? 'pas assez de cas' : pct(x.moyenne2, 2)}`)).join('')}</div>` : '<p>Rien de net : les trades perdants ne se ressemblent pas assez pour en tirer une règle sûre.</p>'}
      <div class="liste">${n ? ligne('En évitant ces cas', pct(f.apres.moyenne, 2), `Sur la fin de la période. Sans rien éviter : ${pct(f.avant.moyenne, 2)}`) : ''}${ligne('Meilleure façon de vendre', pct(so.fin.moyenne, 2), `${E(so.nom[0].toUpperCase() + so.nom.slice(1))}. Au hasard, avec la même sortie : ${pct(so.hasard, 2)}`)}</div>
      <p class="petit doux">${f.tient ? 'Ces leçons tiennent sur une période jamais vue. À confirmer en simulation.' : n && gagne > 0 ? 'Ces leçons aident un peu, mais pas assez pour être sûr que ce n’est pas de la chance.' : n ? 'Ces leçons ne tiennent pas sur une période jamais vue. Le bot ne les applique pas.' : ''} ${N(P.perdants_verts, 0)} % des perdants avaient d’abord gagné au moins autant que ce qu’ils risquaient.</p>`;
  }
  function leLabo() {
    if (labo === null) return '<i class="os" style="height:180px"></i>'; if (!labo?.lignes) return vide('Les premiers résultats arrivent bientôt.') + enDirect();
    const L = labo.lentes, D2 = labo.idees, lq = (L ? L.lignes.filter(l => l.reussi).length : 0) + (D2 ? D2.lignes.filter(l => l.reussi).length : 0), n = labo.lignes.filter(l => l.reussi).length, g = labo.garder.verification, mc = labo.monte_carlo, an = t => new Date(t).getFullYear();
    return `<div class="carte plein"><p class="gros">${lq || n ? `${lq + n} règle${lq + n > 1 ? 's' : ''} prometteuse${lq + n > 1 ? 's' : ''}` : 'Aucune règle'}</p><p>${lq ? `Des règles lentes, qui achètent peu. Elles passent les quatre contrôles sur le passé, et doivent encore faire leurs preuves en direct.` : n ? 'À confirmer en simulation.' : 'ne réussit les quatre contrôles.'}</p></div>
      ${enDirect()}
      ${L ? `<h2>Règles lentes, de ${an(L.debut)} à ${an(L.fin)}</h2><div class="liste">${L.lignes.map((l, i) => regle(l.nom, '−' + N(l.periodes.verification.baisse, 0) + ' %', bien(l), 'pire baisse', `data-ll="${i}"`)).join('')}<div class="ligne entre"><span>Garder Bitcoin et Ether</span><b class="n">−${N(L.lignes.find(l => l.id === 'duo200').periodes.verification.garder.baisse, 0)} %</b></div></div>` : ''}
      ${D2 ? `<h2>Nouvelles idées</h2><p class="petit doux">${D2.lignes.length} idées écrites avant le test, puis jugées sur plusieurs années.</p><div class="liste">${[...D2.lignes.keys()].sort((x, y) => bien(D2.lignes[y]) - bien(D2.lignes[x])).map(i => { const l = D2.lignes[i]; return regle(l.nom, '−' + N(l.periodes.verification.baisse, 0) + ' %', bien(l), 'pire baisse', `data-li="${i}"`); }).join('')}</div>
        <h2>100 jours, un coup de chance ?</h2><p class="petit doux">${D2.solide.every(x => x.ok) ? 'Non : toutes les durées essayées font mieux que garder, pour le risque pris.' : `${D2.solide.filter(x => x.ok).length} durées sur ${D2.solide.length} font mieux que garder, pour le risque pris.`}</p><div class="nts">${D2.solide.map(x => `<div><small>${x.jours} jours</small><b>−${N(x.baisse, 0)} %</b><small>pire baisse</small></div>`).join('')}</div>${D2.ailleurs?.length ? `<h2>Le vote sur ${D2.ailleurs.length} autres cryptos</h2><p>Il a baissé moins qu’en gardant sur <b>${D2.ailleurs.filter(x => x.moins).length}</b>, mais il n’a gagné de l’argent que sur <b>${D2.ailleurs.filter(x => x.rendement > 0).length}</b>.</p><p class="petit doux">Il protège des grosses chutes. Il ne choisit pas les bonnes cryptos à ta place.</p>` : ''}` : ''}
      ${labo.pertes ? pertes(labo.pertes) : ''}
      <h2>Règles rapides du bot actuel</h2><p class="petit doux">Vrais prix Revolut X, ${labo.cryptos} cryptos, entre ${mois(labo.coupe)} et ${mois(labo.fin)}.</p><div class="liste">${labo.lignes.map((l, i) => regle(l.nom, pct(l.periodes.verification.moyenne, 2), bien(l), 'par trade', `data-lb="${i}"`)).join('')}</div>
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
  function protections(S, mode) {
    const c = S[mode], g = c.garde, rl = mode === 'reel', d = Object.entries(S.douteuses || {}), perte = 100 * (1 - c.valeur / c.somme), max = S.reglages.perte_totale;
    return `${rl && g.preuve ? `<div class="carte plein"><p class="gros">Achats en pause</p><p>Le réel attend une règle prouvée. C’est toi qui l’as demandé.</p><button data-pv style="margin-top:12px" ${attente ? 'disabled' : ''}>${attente ? 'Le bot travaille…' : 'Laisser le réel acheter'}</button></div>` : ''}<div class="liste">${oui(g.donnees[1] && g.donnees[0] < g.donnees[1] / 2 ? 'non' : 'ok', 'Prix contrôlés', g.donnees[1] ? `${g.donnees[0]} sur ${g.donnees[1]}` : 'à venir', d.length ? 'Pas d’achat sur ' + d.slice(0, 8).map(x => sy(x[0])).join(', ') + (d.length > 8 ? '…' : '') : 'Aucune donnée douteuse')}
      ${g.position ? oui(g.stop ? 'ok' : 'non', 'Position protégée', g.stop ? 'Oui' : 'Non', mode === 'reel' ? 'Stop et objectif posés chez Revolut X' : 'Stop virtuel') : oui('ok', 'Position ouverte', 'Aucune')}
      ${oui(g.trades[0] < g.trades[1] ? 'ok' : 'att', 'Trades aujourd’hui', `${g.trades[0]} sur ${g.trades[1]}`)}
      ${g.perte_jour[1] ? oui(g.perte_jour[0] < g.perte_jour[1] ? 'ok' : 'att', 'Perte du jour', `${N(g.perte_jour[0], 1)} % sur ${N(g.perte_jour[1], 0)} %`) : oui('att', 'Perte du jour', 'Pas de limite', 'À choisir dans Réglages')}
      ${oui(perte < max ? 'ok' : 'non', 'Perte totale', `${N(Math.max(0, perte), 1)} % sur ${N(max, 0)} %`, 'Au-delà, tout s’arrête')}
      ${oui(g.incident ? 'att' : 'ok', 'Derniers ordres', g.incident ? 'Pause' : 'Normal', g.incident ? 'Un ordre s’est mal passé : aucun achat pendant 6 heures' : '')}
      ${oui('ok', 'Maximum en réel', `${g.plafond} €`, 'Écrit dans le code')}
      ${oui('ok', 'Version du bot', E(S.version), 'Seule une version qui réussit tous les tests tourne')}</div>
      ${c.attente.length ? `<h2>Ce qui bloque un achat</h2><ul>${c.attente.map(x => `<li>${E(virg(x))}</li>`).join('')}</ul>` : ''}<p class="petit doux">La Garde peut seulement refuser un achat. Elle ne bloque jamais une vente.</p>${rl && !g.preuve ? `<p class="petit doux">Dans les tests, les règles du bot perdent un peu en moyenne.</p><button data-pv ${attente ? 'disabled' : ''}>Attendre une règle prouvée</button>` : ''}`;
  }

  async function preuve() {
    const on = S.reel.garde.preuve; if (on && !await demander('Laisser le réel acheter ?', 'Dans les tests, les règles actuelles perdent en moyenne et ne font pas mieux que le hasard. Tape ton mot de passe si tu veux quand même.', 'Retirer', 1)) return; envoyer('preuve', { actif: !on });
  }
  addEventListener('click', e => {
    const z = e.target.closest?.('[data-it],[data-md],[data-mplus],[data-lb],[data-ll],[data-li],[data-pv]'); if (!z) return; const d = z.dataset;
    if (d.it) { o = d.it; if (o === 'l' && !labo) lire(); vue(1); } else if (d.md) detail(d.md); else if (d.lb) essai(+d.lb); else if (d.ll) lente(+d.ll); else if (d.li) lente(+d.li, labo.idees); else if ('pv' in d) preuve(); else { combien += 30; vue(1); }
  });
  return {
    page: (S, mode) => `${seg('it', ong, o)}<div class="intel">${o === 'm' ? marche(S) : o === 'd' ? decisions(S, mode) : o === 'l' ? leLabo() : protections(S, mode)}</div>`,
    /* Pour Pépite : des faits, jamais une conclusion. */
    faits(S) {
      const c = contexte(S), b = S.bilan_memoire, l = (S.memoire || []).slice(0, 3), i = inhabituel(S);
      return `${c ? `CONTEXTE (écran Intelligence) : ${c.nom.toLowerCase()} ; en hausse : ${c.haut} cryptos, en baisse : ${c.bas}. ` : ''}${i.length ? `Inhabituel : ${i.slice(0, 3).map(x => `${sy(x.x.paire)}, ${x.f[0][1]}`).join(' ; ')}. ` : ''}${b?.signaux ? `Signaux gardés en mémoire : ${b.signaux}. Acceptés et terminés : ${b.gardes[0]}, moyenne ${b.gardes[1] ?? '?'} %. Refusés et terminés : ${b.refuses[0]}, moyenne ${b.refuses[1] ?? '?'} %. ` : ''}${S.sim.autopsie?.n ? `Autopsie des pertes en simulation : ${S.sim.autopsie.n} pertes, stop utile ${S.sim.autopsie.utile} fois, sorti trop tôt ${S.sim.autopsie.tot} fois. ` : ''}${l.map(m => `Signal ${sy(m.p)} du ${D(m.t)} : note ${m.note}, ${m.dec === 'BUY' ? 'accepté' : 'refusé (' + m.raisons[0] + ')'}. `).join('')}${labo?.lignes ? `RÈGLES RAPIDES du bot, testées au Labo sur le passé (vrais prix Revolut X, frais compris) : ${labo.lignes.slice(0, 3).map(x => `${x.nom} ${N(x.periodes.verification.moyenne, 2)} % par trade, ${Object.values(x.criteres).filter(Boolean).length} contrôle(s) réussi(s) sur 4`).join(' ; ')}. Garder les 11 cryptos principales : ${N(labo.garder.verification, 0)} %. ${labo.lentes ? `RÈGLES LENTES (passé long, prix Binance) : ${labo.lentes.lignes.filter(x => x.reussi).map(x => `${x.nom}, pire baisse ${N(x.periodes.verification.baisse, 0)} % contre ${N(x.periodes.verification.garder.baisse, 0)} % en gardant`).join(' ; ')}. Elles tournent seulement avec de l’argent inventé, trois mois au moins. ` : ''}${labo.idees ? `NOUVELLES IDÉES testées de la même façon : ${labo.idees.lignes.map(x => `${x.nom}, ${bien(x)} contrôle(s) sur 4`).join(' ; ')}. ` : ''}${S.reel.garde.preuve ? 'Le réel n’achète rien tant qu’aucune règle n’est prouvée.' : ''}` : ''}\n`;
    },
    onglet: k => { o = k; vue(1); }, labo: () => labo
  };
})();
