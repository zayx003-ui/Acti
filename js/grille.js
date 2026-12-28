/* La grille à l'écran : la jauge, le détail des étages, le vote, les ordres. Lecture seule, rien ici n'envoie d'ordre. */
window.GRILLE = (() => {
  const nom = k => (typeof S === 'object' && S?.grille?.noms?.[k]) || k, lit = k => { try { return localStorage.getItem('acti.' + k); } catch { return null; } };
  let choix = lit('grille') || 'BTC', avant = {};
  const choisir = k => { choix = k; try { localStorage.setItem('acti.grille', k); } catch { /* sans mémoire */ } };
  const bot = k => { const m = S.marche.find(x => x.paire === k + '-EUR'); return m?.bid ? (m.bid + (m.ask || m.bid)) / 2 : S.grille.cases[k]?.bid || (S.essai?.crypto === k && S.essai.prix) || null; }, prixDe = (S, k) => window.DIRECT?.prix(k) || bot(k);
  /* Somme minimum pour ces cryptos : l'argent est partagé à parts égales, donc la plus exigeante décide. */
  const mini = (S, l, r = S.grille.rythme) => l.length * Math.max(0, ...l.map(k => S.grille.rythmes[r]?.mini[k] || 0));
  const court = x => x.toLocaleString('fr-FR', x < .001 ? { minimumSignificantDigits: 3, maximumSignificantDigits: 3 } : { maximumSignificantDigits: x >= 1000 ? 5 : 4 });

  /* La jauge : une ligne, le départ, et où on est. Tout en pourcentage du prix de départ. */
  const pc = (x, d = 1) => (Math.abs(x) < .5 / 10 ** (d + 2) ? '' : x < 0 ? '−' : '+') + N(Math.abs(x) * 100, d) + ' %', sans = x => N(Math.abs(x) * 100, 1) + ' %';
  /* Les bougies du moment. La dernière bouge toute seule. */
  function fil(k) {
    const b = window.DIRECT?.bougies(k); if (!b) return `<div class="bou vide petit doux">${window.DIRECT ? 'Les bougies arrivent…' : ''}</div>`;
    const L = 340, H = 118, D = 58, bas = 100, lo = Math.min(...b.map(x => x[3])), hi = Math.max(...b.map(x => x[2])), y = v => 8 + (bas - 12) * (hi - v) / (hi - lo || 1), l = (L - D) / b.length, p = b.at(-1)[4], d = p / b[0][1] - 1, h = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }), f = x => x.toFixed(1);
    const corps = b.map(([, o, u, v, c], i) => { const x = i * l, m = c >= o, e = Math.max(1.2, l * .68), a = y(Math.max(o, c)), z = Math.max(1, y(Math.min(o, c)) - a); return `<g class="${m ? 'up' : 'dn'}"><rect x="${f(x + l / 2 - .4)}" y="${f(y(u))}" width=".8" height="${f(Math.max(.8, y(v) - y(u)))}"/><rect x="${f(x + (l - e) / 2)}" y="${f(a)}" width="${f(e)}" height="${f(z)}"/></g>`; }).join('');
    return `<div class="bou"><svg viewBox="0 0 ${L} ${H}" role="img" aria-label="Bougies ${nom(k)}, ${window.DIRECT.duree()} : ${pc(d, 2)}">${corps}<path class="fin" d="M0 ${f(y(p))}H${L - D + 2}"/><rect class="et-p" x="${L - D + 2}" y="${f(Math.max(0, y(p) - 9))}" width="${D - 2}" height="18" rx="2"/><text class="et-t" x="${L - D / 2 + 1}" y="${f(Math.max(0, y(p) - 9) + 13)}" text-anchor="middle">${court(p)}</text><text x="0" y="${H - 2}">${h(b[0][0])}</text><text x="${L - D}" y="${H - 2}" text-anchor="end">maintenant</text></svg><p class="petit"><b class="${d < -.00005 ? 'moins' : d > .00005 ? 'plus' : ''}">${pc(d, 2)}</b> en ${window.DIRECT.duree()}</p></div>`;
  }
  const enDirect = () => { const t = window.DIRECT?.t(); return t ? `<i class="vif"></i>Prix en direct (Kraken), ${new Date(t).toLocaleTimeString('fr-FR')}` : `Prix du dernier passage du bot, ${new Date(S.now).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}`; };
  /* Ce que les cryptos tenues ont gagné ou perdu depuis le dernier passage du bot, au prix en direct. null : on ne sait pas, on garde les chiffres du bot. */
  function bouge(g) {
    let d = 0, ok = false;
    for (const [k, c] of Object.entries(g?.cases || {})) { if (!c.q) continue; const p = window.DIRECT?.prix(k); if (!p || !c.bid) return null; d += c.q * (p - c.bid) * (1 - S.taker / 100); ok = true; }
    return ok ? d : null;
  }
  /* Les montants, une seule fois écrits : pour la page et pour chaque battement. */
  function montants() {
    const c = S.reel, d = bouge(S.grille) ?? 0, x = S.essai, xv = x ? x.cash + pnlV(prixV()) : 0, e = x ? xv - x.valeur : 0, g = c.valeur + d - c.somme, r = { valeur: [c.valeur + d, A(c.valeur + d)], jour: [d, G(c.jour + d)], gain: [d, `${G(g)} <span class="petit">(${G(100 * g / c.somme, ' %', 1)})</span>`] };
    if (S.solde?.total != null) r.solde = [S.solde.total + d, B(S.solde.total + d)];
    if (x?.pos) { const h = pnlV(prixV()) - x.pos.frais; r.xpos = [h, G(h)]; }
    if (x) { const h = x.valeur + e - x.somme; Object.assign(r, { xvaleur: [x.valeur + e, A(x.valeur + e)], xjour: [e, G(x.jour + e)], xgain: [e, `<span class="${h < 0 ? 'moins' : 'plus'}">${pc(h / x.somme)}</span>`] }); }
    return r;
  }
  const mot = k => montants()[k][1], vif = k => `<span data-vif="${k}">${mot(k)}</span>`;
  /* Toutes les 5 secondes, on ne redessine que les jauges, les bougies et les montants. */
  let battement = 0;
  /* Le compte réel, avec la valeur de cette seconde au bout de la courbe. */
  const enVie = () => { const c = S.reel, d = bouge(S.grille); return d == null ? c : { ...c, valeur: c.valeur + d, courbe: [...c.courbe, [Date.now(), c.valeur + d]] }; };
  function vivre() {
    for (const e of document.querySelectorAll('#vue .jg[data-j]')) { if (S.grille.cases[e.dataset.j]) e.outerHTML = jauge(S, e.dataset.j); }
    for (const e of document.querySelectorAll('#vue .bou.sig')) e.outerHTML = signal();
    for (const e of document.querySelectorAll('#vue .jg-t')) e.innerHTML = enDirect();
    for (const e of document.querySelectorAll('#vue [data-gp]')) e.setAttribute('aria-pressed', e.dataset.gp === window.DIRECT?.duree());
    const m = montants(), g = document.getElementById('evo'); if (g && ++battement % 6 === 0 && !g.matches(':active')) { g.classList.add('pose'); g.innerHTML = graphe2(enVie()); }
    for (const e of document.querySelectorAll('#vue [data-vif]')) {
      const [v, t] = m[e.dataset.vif] || []; if (t == null || e.innerHTML === t) continue; const av = +e.dataset.v; e.innerHTML = t; e.dataset.v = v;
      if (Number.isFinite(av) && av !== v && /valeur|solde/.test(e.dataset.vif)) { e.classList.remove('monte', 'descend'); void e.offsetWidth; e.classList.add(v > av ? 'monte' : 'descend'); }
    }
  }
  /* Combien de temps avant le prochain achat ou la prochaine vente ? Une durée, jamais une direction. Vérifié sur 2018-2026 : « 1 chance sur 2 » tombe juste 52 fois
     sur 100, « 8 sur 10 » 84 fois. `s` : de combien le prix bouge en une heure ; haut et bas : les deux prix qui déclenchent quelque chose. */
  const reste = (tau, x) => { let r = 0; for (let n = 1; n < 40; n += 2) r += 4 / Math.PI / n * Math.sin(n * Math.PI * x) * Math.exp(-n * n * Math.PI ** 2 * tau / 2); return r; };
  function quantile(p, x) { let a = 0, b = 5; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (reste(m, x) > 1 - p) a = m; else b = m; } return (a + b) / 2; }
  function heures(p, prix, bas, haut, s) { if (!(s > 0) || !(haut > bas)) return null; const L = Math.log(haut / bas), x = Math.max(.01, Math.min(.99, Math.log(prix / bas) / L)); return (p === .5 ? 1.45 : 1.57) * quantile(p, x) * L * L / s / s; }
  const duree = h => h < 1 ? 'moins d’une heure' : h < 36 ? `${N(h, 0)} h` : `${N(h / 24, 0)} jours`;
  const bientot = (prix, bas, haut, s) => { const a = heures(.5, prix, bas, haut, s); return a == null ? '' : `<p class="tps"><span aria-hidden="true">⏱️</span><span>Prochain trade : 1 chance sur 2 d’ici <b>${duree(a)}</b><br><small>8 chances sur 10 d’ici ${duree(heures(.8, prix, bas, haut, s))}. Achat ou vente, on ne sait pas.</small></span></p>`; };
  function jauge(S, k, g = S.grille) {
    const c = g.cases[k], cle = 'j' + (g === S.grille ? '' : 'v') + k, prix = prixDe(S, k), t = droite => `<div class="ligne entre"><b class="jg-n">${LOGO(k)}${nom(k)}</b><span class="petit doux">${droite}</span></div>${fil(k)}`, ou = `data-j="${k}"${g === S.grille ? '' : ' data-v'}`;
    if (!prix) return `<div class="jg" ${ou}>${t('Prix au prochain passage')}</div>`;
    const barre = (p, de, a, dep, dit, l, m, r) => { const av = avant[cle] ?? de; avant[cle] = p; return `<div class="jg-r" role="img" aria-label="${dit}" style="--p:${p.toFixed(1)}%;--a:${av.toFixed(1)}%;--g:${Math.min(a, p).toFixed(1)}%;--l:${Math.abs(p - a).toFixed(1)}%;--g0:${Math.min(a, av).toFixed(1)}%;--l0:${Math.abs(av - a).toFixed(1)}%"><i class="jg-f"></i>${dep}<i class="jg-i"></i><b class="jg-b">${dit}</b></div><div class="jg-l petit doux"><span>${l}</span>${m}<span>${r}</span></div>`; };
    if (c.niveaux.length) {
      const o = c.niveaux[g.n], bas = c.niveaux[0] * (1 - g.pas / 100), haut = c.niveaux.at(-1), L = x => Math.max(0, Math.min(100, 100 * Math.log(x / bas) / Math.log(haut / bas))), v = c.niveaux.find((x, i) => i && c.etages[i - 1].plein && x >= prix), a = c.niveaux.filter((x, i) => c.etages[i] && !c.etages[i].plein && x <= prix).at(-1);
      /* Ce que vaut la part de cette crypto, au prix du moment : la crypto tenue, et les euros gardés pour racheter. */
      const fr = 1 - S.taker / 100, dv = c.q && c.bid ? c.q * (prix - c.bid) * fr : 0, val = c.valeur + dv, gain = c.gain == null ? null : c.gain + dv, tenu = (c.q || 0) * prix * fr;
      return `<div class="jg" ${ou}><div class="ligne entre jg-v"><b class="jg-n">${LOGO(k)}${nom(k)}</b><b>${A(val)}</b></div><div class="ligne entre petit"><span class="doux">${N(100 * c.etages.filter(e => e.plein).length / c.etages.length, 0)} % investi</span>${gain == null ? '' : `<span>${G(gain)} (${G(100 * gain / (val - gain), ' %', 1)})</span>`}</div>${fil(k)}
        <div class="jg-s jg-q"><div><small>${nom(k)} en main</small><b>${A(tenu)}</b><small>${cache ? '•••' : (c.q || 0).toLocaleString('fr-FR', { maximumSignificantDigits: 5, maximumFractionDigits: 8 })} ${k}</small></div><div><small>Gardé pour racheter</small><b>${A(Math.max(0, val - tenu))}</b></div></div>${barre(L(prix), L(o), L(o), `<i class="jg-d" style="left:${L(o).toFixed(1)}%"></i>`, 'Ici : ' + pc(prix / o - 1), pc(bas / o - 1, 0), `<span class="jg-m" style="left:${L(o).toFixed(1)}%">Départ</span>`, pc(haut / o - 1, 0))}
        <div class="jg-s"><div><small>${a ? 'Achète si ça baisse de' : 'Achat'}</small><b>${a ? sans(1 - a / prix) : 'Tout est acheté'}</b></div><div><small>${v ? 'Vend si ça monte de' : 'Vente'}</small><b>${v ? sans(v / prix - 1) : 'Tout est vendu'}</b></div></div>${bientot(prix, a || bas, v || haut, S.agitation?.[k])}</div>`;
    }
    const x = S.grille.votes[k]; if (g !== S.grille || !x?.moyennes) return `<div class="jg" ${ou}>${t(E(c.attend || 'S’ouvre au prochain passage'))}</div>`;
    if (!S.reel.actif && elan(S) && prets(S).includes(k)) return `<div class="jg" ${ou}>${t(`Vote ${x.n} sur 3`)}<p class="petit doux">${nom(k)} a baissé de ${N(x.chute, 0)} % en 60 jours. Elle commencera dès l’allumage, sans attendre le vote.</p></div>`;
    if (S.reel.actif && c.elan) return `<div class="jg" ${ou}>${t(`Vote ${x.n} sur 3`)}<p class="petit doux">${E(c.attend || (x.chute >= g.chute ? 'Elle commence au prochain passage, sans attendre le vote' : `${nom(k)} a baissé de ${N(x.chute, 0)} % en 60 jours : il faut ${g.chute} % pour commencer sans le vote`))}.</p></div>`;
    /* Fermée : combien il manque pour que deux moyennes sur trois disent oui. Une moyenne dit oui 2 % au-dessus d'elle. */
    const seuils = x.moyennes.filter(m => !m[2]).map(m => m[1] * 1.02).sort((p, q) => p - q), but = x.n >= g.oui ? 0 : seuils[g.oui - x.n - 1], il = but ? but / prix - 1 : 0, p = 100 * (1 - Math.min(1, Math.max(0, 1 - prix / (but || prix)) / .4));
    return `<div class="jg" ${ou}>${t(`Vote ${x.n} sur 3`)}${barre(p, 0, 0, '', but && il > 0 ? `Il manque ${sans(il)}` : 'C’est bon', '', '', 'Elle commence')}
      <p class="petit doux">${!but ? `Le vote dit oui : ${S.reel.actif ? 'elle s’ouvre au prochain passage' : 'allumée, elle commencerait tout de suite'}.` : il > 0 ? `${nom(k)} doit monter d’environ <b>${sans(il)}</b> pour que la grille commence.` : 'Le prix est assez haut. Le vote est recompté ce soir.'}</p></div>`;
  }
  let ouvert = false; document.addEventListener('toggle', e => { if (e.target.classList?.contains('jg-plus')) ouvert = e.target.open; }, true);

  /* Dix-huit étages. Plein : la crypto est achetée. Vide : un ordre d'achat attend. La barre du prix glisse d'une lecture à l'autre. */
  function echelle(S, k, g = S.grille) {
    const c = g.cases[k], cle = (g === S.grille ? '' : 'v') + k, prix = prixDe(S, k), vrai = c.niveaux.length > 0; if (!prix) return '<p class="doux">Le prix arrive au prochain passage.</p>';
    const pas = 1 + g.pas / 100, niv = vrai ? c.niveaux : Array.from({ length: 2 * g.n + 1 }, (_, i) => prix * pas ** (i - g.n)), et = vrai ? c.etages : Array.from({ length: 2 * g.n }, (_, i) => ({ plein: i >= g.n, ordre: null })), nb = et.length;
    const H = 16, haut = 12, L = 360, x0 = 74, W = Math.max(86, court(prix).length * 7.4 + 28), x1 = L - W - 12, pos = p => haut + H * (nb - Math.max(-.6, Math.min(nb + .6, Math.log(p / niv[0]) / Math.log(pas)))), y = pos(prix), total = haut * 2 + H * nb;
    const vente = et.findIndex((e, i) => e.plein && niv[i + 1] >= prix), achat = et.reduce((r, e, i) => !e.plein && niv[i] <= prix ? i : r, -1);
    const vu = avant[cle] || {}, memes = vu.niv === niv[0] && vrai; const de = memes ? vu.y : y; avant[cle] = { niv: niv[0], y, plein: et.map(e => e.plein) };
    const txt = (p, yy, cl = '') => `<text x="${x0 - 10}" y="${yy + 4}" text-anchor="end" class="${cl}">${court(p)}</text>`, loin = yy => Math.abs(yy - y) > 13;
    const lignes = et.map((e, i) => { const yy = haut + H * (nb - i - 1) + 2, change = memes && vu.plein?.[i] !== e.plein, rang = Math.abs(i + .5 - (nb - (y - haut) / H));
      return `<rect class="et ${e.plein ? 'plein' : 'vide'} ${change ? 'change' : ''}" x="${x0}" y="${yy}" width="${x1 - x0}" height="${H - 4}" style="--r:${Math.round(rang)}"/>`; }).join('');
    const yv = vente >= 0 ? pos(niv[vente + 1]) : null, ya = achat >= 0 ? pos(niv[achat]) : null;
    return `<svg class="echelle ${vrai ? '' : 'apercu'}" viewBox="0 0 ${L} ${total}" role="img" aria-label="Grille ${nom(k)} : ${et.filter(e => e.plein).length} étages achetés sur ${nb}, prix ${court(prix)} euros">${lignes}
      ${txt(niv[nb], haut + 2)}${txt(niv[0], haut + H * nb - 2)}${yv != null && loin(yv) && yv > haut + 16 ? txt(niv[vente + 1], yv, 'fort') : ''}${ya != null && loin(ya) && ya < haut + H * nb - 16 ? txt(niv[achat], ya, 'fort') : ''}
      <g class="prix" style="--de:${(de - y).toFixed(1)}px;transform:translateY(${y.toFixed(1)}px)"><path class="halo" d="M${x0 - 6} 0H${L}"/><path d="M${x0 - 6} 0H${L - W + 2}"/><rect x="${L - W}" y="-12" width="${W}" height="24" rx="2"/><text x="${L - W / 2}" y="4.500" text-anchor="middle">${court(prix)} €</text></g></svg>`;
  }
  function vote(S, k) {
    const v = S.grille.votes[k]; if (!v?.moyennes) return '<p class="petit doux">Le vote du jour arrive au prochain passage.</p>'; const oui = v.n >= S.grille.oui;
    return `<details class="vote"><summary><span class="jg-n">${LOGO(k)}Vote ${nom(k)}</span><span class="urne" role="img" aria-label="${v.n} sur 3">${v.moyennes.map(m => `<i class="${m[2] ? 'oui' : ''}"></i>`).join('')}</span><b>${v.n} sur 3, ${oui ? 'oui' : 'non'}</b></summary>
      <div class="liste petit">${v.moyennes.map(([j, p, ok]) => `<div class="ligne entre"><span>Moyenne de ${j} jours : ${P(p)}</span><b>${ok ? 'au-dessus' : 'en dessous'}</b></div>`).join('')}</div><p class="petit doux">Hier soir, ${nom(k)} valait ${P(v.prix)}. Il faut deux moyennes sur trois pour acheter. Recompté chaque jour.</p></details>`;
  }
  function carte(S) {
    const g = S.grille, ks = Object.keys(g.cases); if (!g.cases[choix]) choix = ks[0]; const k = choix, c = g.cases[k], vrai = c.niveaux.length > 0, prix = prixDe(S, k), pl = c.etages.filter(e => e.plein).length, v = vrai && c.etages.findIndex((e, i) => e.plein && c.niveaux[i + 1] >= prix), a = vrai ? c.etages.reduce((r, e, i) => !e.plein && c.niveaux[i] <= prix ? i : r, -1) : -1;
    window.DIRECT?.eveil(); return `<p class="petit doux jg-t">${enDirect()}</p><div class="seg durees" role="group" aria-label="Durée des bougies">${(window.DIRECT?.durees || []).map(x => `<button data-gp="${x}" aria-pressed="${x === window.DIRECT.duree()}">${x}</button>`).join('')}</div><div class="jgs">${ks.map(x => jauge(S, x)).join('')}</div>${ks.some(x => g.cases[x].niveaux.length) ? '<p class="petit doux jg-x">Tout à gauche, elle vend tout pour couper la perte. Tout à droite, elle a tout revendu plus cher.</p>' : ''}
      <details class="jg-plus" ${ouvert ? 'open' : ''}><summary>Voir le détail</summary><div class="gr-t"><div class="seg">${ks.map(x => `<button data-gk="${x}" aria-pressed="${x === k}">${LOGO(x)}${ks.length > 2 ? x : nom(x)}</button>`).join('')}</div>${vrai ? '' : '<span class="petit doux">Aperçu</span>'}</div>${echelle(S, k)}
      ${vrai ? `<div class="duo"><div><small>Prochaine vente</small><b>${v >= 0 ? P(c.niveaux[v + 1]) : '—'}</b></div><div><small>Prochain achat</small><b>${a >= 0 ? P(c.niveaux[a]) : '—'}</b></div><div><small>Étages achetés</small><b>${pl} sur ${c.etages.length}</b></div><div><small>Cette grille</small><b>${G(c.gain)}</b></div></div>` : `<p class="petit doux">Si elle s’ouvrait maintenant : les étages pleins seraient achetés tout de suite, les vides en cas de baisse. Chacun se revend ${N(g.pas, 0)} % plus haut.</p>`}${vote(S, k)}</details>`;
  }
  function ordres(S, n, tous = S.grille.mvts) {
    const l = tous.slice(0, n); if (!l.length) return '<p class="doux">Aucun ordre pour l’instant.</p>';
    return `<div class="liste">${l.map(([t, k, s, prix, eur, gain]) => `<div class="ligne entre ordre"><span class="sens ${s}">${s === 'achat' ? 'Achat' : 'Vente'}</span><span><b class="jg-n">${LOGO(k)}${nom(k)}</b><br><span class="petit doux">à ${P(prix)}, ${D(t)}</span></span><span class="n"><b>${A(eur)}</b>${gain == null ? '' : `<br><span class="petit">${G(gain)}</span>`}</span></div>`).join('')}</div>`;
  }
  /* Commencer sans attendre le vote : seulement au rythme calme, et seulement pour une crypto qui a beaucoup baissé. */
  let depart = lit('depart') === 'elan'; const prets = S => Object.keys(S.grille.cases).filter(k => !S.grille.cases[k].niveaux.length && S.grille.votes[k]?.n < S.grille.oui && S.grille.votes[k].chute >= S.grille.chute && S.grille.cases[k].motif !== 'Prix sorti par le bas');
  function quand(S) {
    const g = S.grille, on = S.reel.actif, calme = g.rythme === 'calme', p = prets(S);
    if (on) return calme && p.length && !Object.values(g.cases).some(c => c.elan === 1) ? `<div class="qd"><button data-a="elan" class="large" ${attente ? 'disabled' : ''}>Commencer sans attendre</button></div>` : '';
    if (S.reel.occupee.length || !Object.keys(g.cases).some(k => g.votes[k]?.n < g.oui)) return '';
    return `<div class="qd"><b>Départ</b><div class="puces">${[['', 'Attendre le vote'], ['elan', 'Sans attendre']].map(([v, n]) => `<button data-gd="${v}" aria-pressed="${(elan(S) ? 'elan' : '') === v}" ${v && (!calme || !p.length) ? 'disabled' : ''}>${n}</button>`).join('')}</div><p class="petit doux">${!calme ? 'Sans attendre : seulement avec environ 2 trades par jour, dans Réglages.' : !p.length ? `Sans attendre : seulement après une baisse de ${g.chute} % en 60 jours.` : elan(S) ? `${p.map(nom).join(' et ')} : ${p.length > 1 ? 'achetés' : 'acheté'} dès l’allumage, avec la moitié de l’argent.` : 'Elle n’achète rien tant que le prix est trop bas.'}</p></div>`;
  }
  const elan = S => depart && S.grille.rythme === 'calme' && prets(S).length > 0, partir = v => { depart = v === 'elan'; try { localStorage.setItem('acti.depart', v); } catch { /* sans mémoire */ } };
  const RISQUE = 'Dans le test, commencer juste après une grosse chute a rapporté 3 % en moyenne au bout de 100 jours, mais 1 fois sur 3 le prix a continué de tomber et elle a coupé à perte, jusqu’à 37 %.';
  /* BUY / SELL (FVG + OTE) sur Pepe, en argent virtuel : rien ici ne touche au vrai compte. */
  const pnlV = p => { const x = S.essai, q = x.pos; return q ? Math.max(-q.mise, q.sens * q.q * (p - q.entree) - x.frais * q.q * p - q.q * q.entree * x.garde * Math.max(0, Date.now() - q.t)) : 0; };
  const prixV = () => window.DIRECT?.prix(S.essai.crypto) || S.essai.prix;
  function signal() {
    const x = S.essai, p = x.pos, prix = prixV(), pas = 9e5; if (!x.bou?.length) return '<div class="bou vide petit doux">Les bougies arrivent au prochain passage</div>';
    const b = x.bou.map(z => [...z]), t0 = Math.floor(Date.now() / pas) * pas; if (window.DIRECT?.prix(x.crypto) && t0 > b.at(-1)[0]) { const o = b.at(-1)[4]; b.push([t0, o, Math.max(o, prix), Math.min(o, prix), prix]); }
    const L = 340, H = 190, D = 58, e = (x.etiquettes || []).filter(z => z[0] >= b[0][0]), lo0 = Math.min(...b.map(z => z[3])), hi0 = Math.max(...b.map(z => z[2])), m = hi0 - lo0 || 1, bornes = p ? [p.stop, p.but].filter(v => v > lo0 - m && v < hi0 + m) : [], lo = Math.min(lo0, ...bornes), hi = Math.max(hi0, ...bornes), y = v => 24 + (H - 64) * (hi - v) / (hi - lo || 1), l = (L - D) / b.length, f = v => v.toFixed(1), h = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
    const corps = b.map(([t, o, u, v, c], i) => { const g = i * l + l / 2, w = Math.max(1.6, l * .68), a = y(Math.max(o, c)), q = e.find(z => z[0] === t), s = q?.[1]; return `<g class="${c >= o ? 'up' : 'dn'}"><rect x="${f(g - .4)}" y="${f(y(u))}" width=".8" height="${f(Math.max(.8, y(v) - y(u)))}"/><rect x="${f(g - w / 2)}" y="${f(a)}" width="${f(w)}" height="${f(Math.max(1, y(Math.min(o, c)) - a))}"/></g>${s ? `<g class="sg ${s > 0 ? 'up' : 'dn'}"><rect x="${f(Math.max(0, Math.min(L - D - 32, g - 16)))}" y="${f(s > 0 ? y(v) + 4 : y(u) - 19)}" width="32" height="15" rx="3"/><text x="${f(Math.max(16, Math.min(L - D - 16, g)))}" y="${f(s > 0 ? y(v) + 15 : y(u) - 8)}" text-anchor="middle">${s > 0 ? 'BUY' : 'SELL'}</text></g>` : ''}`; }).join('');
    const trait = (v, c, n) => v > lo - 1e-15 && v < hi + 1e-15 ? `<path class="${c}" d="M0 ${f(y(v))}H${L - D}"/><text x="${L - D + 4}" y="${f(y(v) + 4)}">${n}</text>` : '';
    return `<div class="bou sig"><svg viewBox="0 0 ${L} ${H}" role="img" aria-label="Bougies de 15 minutes, avec les signaux BUY et SELL">${corps}${p ? trait(p.stop, 'l-stop', 'Stop') + trait(p.but, 'l-but', 'But') : ''}<path class="fin" d="M0 ${f(y(prix))}H${L - D + 2}"/><rect class="et-p" x="${L - D + 2}" y="${f(y(prix) - 9)}" width="${D - 2}" height="18" rx="2"/><text class="et-t" x="${L - D / 2 + 1}" y="${f(y(prix) + 4)}" text-anchor="middle" textLength="${D - 8}" lengthAdjust="spacingAndGlyphs">${court(prix)}</text><text x="0" y="${H - 2}">${h(b[0][0])}</text><text x="${L - D}" y="${H - 2}" text-anchor="end">maintenant</text></svg></div>`;
  }
  function essai(S) {
    const x = S.essai; if (!x) return ''; const p = x.pos, sens = s => s > 0 ? 'BUY' : 'SELL', cl = s => s > 0 ? 'plus' : 'moins', y = x.lu, li = (a, b) => `<div class="ligne entre"><span class="doux">${a}</span><b>${b}</b></div>`;
    return `<p class="petit doux">${N(x.somme, 0)} € inventés, vrais prix. BUY parie sur une hausse, SELL sur une baisse. Rien ici ne touche ton vrai argent.</p>
      <p class="virt">${vif('xvaleur')}</p><div class="duo gj2"><div><small>Aujourd’hui</small><b>${vif('xjour')}</b></div><div><small>Depuis le départ</small><b>${vif('xgain')}</b></div></div>
      <div class="jg"><div class="ligne entre"><b class="jg-n">${LOGO(x.crypto)}${nom(x.crypto)}</b><span class="petit doux">Bougies de 15 min</span></div>${signal()}
      <p class="sg-e ${p ? cl(p.sens) : ''}"><b>${p ? `${sens(p.sens)} en cours` : 'ATTENDS'}</b>${p ? ` ${vif('xpos')}` : ''}</p>
      ${p ? `<div class="liste petit">${li('Entrée', court(p.entree))}${li('Stop', court(p.stop))}${li('But', court(p.but))}${li('Mise', `${A(p.mise)} × ${p.levier}`)}${li('Le levier coupe à', court(p.coupe))}</div>` : `<p class="petit doux">${x.etat ? E(x.etat[0].toUpperCase() + x.etat.slice(1)) + '.' : 'Signal trouvé, entrée à la prochaine bougie.'}${y?.sens ? ` Mouvement : ${y.sens > 0 ? 'hausse' : 'baisse'}. Tendance 1 h : ${y.tendance > 0 ? 'hausse' : y.tendance < 0 ? 'baisse' : 'inconnue'}.` : ''}</p>`}</div>
      <div class="ligne entre lev"><span>Levier</span><div class="seg" role="group" aria-label="Levier">${x.leviers.map(n => `<button data-a="essai_levier${n}" aria-pressed="${n === x.levier}" ${attente ? 'disabled' : ''}>×${n}</button>`).join('')}</div></div>
      <p class="petit doux">Chaque trade mise ${N(100 * x.part, 0)} % du total. À ×${x.levier}, si le prix part de ${N(95 / x.levier, 0)} % dans le mauvais sens, la mise est perdue. Un changement compte pour le prochain trade.</p>
      ${x.nb ? `<div class="liste">${x.trades.map(t => `<div class="ligne entre"><span><b class="${cl(t.sens)}">${sens(t.sens)}</b> ×${t.levier}<br><small class="doux">${E(t.raison)}, ${new Date(t.sortie).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</small></span><b class="${t.pnl < 0 ? 'moins' : 'plus'}">${G(t.pnl)}</b></div>`).join('')}</div><p class="petit doux">${x.gagnants} gagnant${x.gagnants > 1 ? 's' : ''} sur ${x.nb}</p>` : '<p class="petit doux">Aucun trade pour l’instant. Les signaux sont rares.</p>'}
      <button data-a="essai_neuf" style="margin-top:12px" ${attente ? 'disabled' : ''}>Recommencer</button>`;
  }
  /* Pour l'assistant : des faits, jamais un conseil. */
  function faits(S) {
    const g = S.grille, c = S.reel;
    return `LA GRILLE (vrais euros) : ${c.actif ? 'allumée' : 'éteinte'}${c.raison && !c.actif ? ` (${c.raison})` : ''}. Départ ${A(c.somme)}, maintenant ${A(c.valeur)}, écart ${A(c.valeur - c.somme)}. ${c.nb} ventes, ${c.gagnants} gagnantes. ${Object.keys(g.cases).map(k => { const x = g.cases[k], v = g.votes[k]; return `${nom(k)} : ${x.niveaux.length ? `grille ouverte, ${x.etages.filter(e => e.plein).length} étages achetés sur ${x.etages.length}, de ${court(x.niveaux[0])} à ${court(x.niveaux.at(-1))} euros${x.elan ? ', commencée sans attendre le vote' : ''}` : 'grille fermée'}${v?.n != null ? `, vote ${v.n} sur 3 (${v.n >= g.oui ? 'oui' : 'non'})` : ''}.`; }).join(' ')} Derniers ordres : ${g.mvts.slice(0, 4).map(m => `${m[2]} ${nom(m[1])} à ${court(m[3])} euros`).join(' ; ') || 'aucun'}. Somme minimum : ${N(Math.ceil(g.minimum), 0)} euros.${S.essai ? ` À PART, ${nom(S.essai.crypto)} en argent virtuel : ${A(S.essai.somme)} inventés au départ, ${A(S.essai.valeur)} maintenant, sans le vote.` : ''}`;
  }
  return { heures, enVie, vif, mot, quand, prets, elan, partir, RISQUE, nom, bot, vivre, carte, ordres, choisir, faits, vote, essai, mini };
})();
