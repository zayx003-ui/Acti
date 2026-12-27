/* La grille à l'écran : l'échelle des étages, le vote, les ordres. Lecture seule, rien ici n'envoie d'ordre. */
window.GRILLE = (() => {
  const NOM = { BTC: 'Bitcoin', ETH: 'Ether' }, nom = k => NOM[k] || k, lit = k => { try { return localStorage.getItem('acti.' + k); } catch { return null; } };
  let choix = lit('grille') in NOM ? lit('grille') : 'BTC', avant = {};
  const choisir = k => { choix = k; try { localStorage.setItem('acti.grille', k); } catch { /* sans mémoire */ } };
  const prixDe = (S, k) => { const m = S.marche.find(x => x.paire === k + '-EUR'); return m?.bid ? (m.bid + (m.ask || m.bid)) / 2 : S.grille.cases[k].bid || null; };
  const court = x => x.toLocaleString('fr-FR', { maximumSignificantDigits: x >= 1000 ? 5 : 4 });

  /* Dix-huit étages. Plein : la crypto est achetée. Vide : un ordre d'achat attend. La barre du prix glisse d'une lecture à l'autre. */
  function echelle(S, k) {
    const g = S.grille, c = g.cases[k], prix = prixDe(S, k), vrai = c.niveaux.length > 0; if (!prix) return '<p class="doux">Le prix arrive au prochain passage.</p>';
    const pas = 1 + g.pas / 100, niv = vrai ? c.niveaux : Array.from({ length: 2 * g.n + 1 }, (_, i) => prix * pas ** (i - g.n)), et = vrai ? c.etages : Array.from({ length: 2 * g.n }, (_, i) => ({ plein: i >= g.n, ordre: null })), nb = et.length;
    const H = 16, haut = 12, L = 360, x0 = 74, x1 = 262, pos = p => haut + H * (nb - Math.max(-.6, Math.min(nb + .6, Math.log(p / niv[0]) / Math.log(pas)))), y = pos(prix), total = haut * 2 + H * nb;
    const vente = et.findIndex((e, i) => e.plein && niv[i + 1] >= prix), achat = et.reduce((r, e, i) => !e.plein && niv[i] <= prix ? i : r, -1);
    const vu = avant[k] || {}, memes = vu.niv === niv[0] && vrai; const de = memes ? vu.y : y; avant[k] = { niv: niv[0], y, plein: et.map(e => e.plein) };
    const txt = (p, yy, cl = '') => `<text x="${x0 - 10}" y="${yy + 4}" text-anchor="end" class="${cl}">${court(p)}</text>`, loin = yy => Math.abs(yy - y) > 13;
    const lignes = et.map((e, i) => { const yy = haut + H * (nb - i - 1) + 2, change = memes && vu.plein?.[i] !== e.plein, rang = Math.abs(i + .5 - (nb - (y - haut) / H));
      return `<rect class="et ${e.plein ? 'plein' : 'vide'} ${change ? 'change' : ''}" x="${x0}" y="${yy}" width="${x1 - x0}" height="${H - 4}" style="--r:${Math.round(rang)}"/>`; }).join('');
    const yv = vente >= 0 ? pos(niv[vente + 1]) : null, ya = achat >= 0 ? pos(niv[achat]) : null;
    return `<svg class="echelle ${vrai ? '' : 'apercu'}" viewBox="0 0 ${L} ${total}" role="img" aria-label="Grille ${nom(k)} : ${et.filter(e => e.plein).length} étages achetés sur ${nb}, prix ${court(prix)} euros">${lignes}
      ${txt(niv[nb], haut + 2)}${txt(niv[0], haut + H * nb - 2)}${yv != null && loin(yv) && yv > haut + 16 ? txt(niv[vente + 1], yv, 'fort') : ''}${ya != null && loin(ya) && ya < haut + H * nb - 16 ? txt(niv[achat], ya, 'fort') : ''}
      <g class="prix" style="--de:${(de - y).toFixed(1)}px;transform:translateY(${y.toFixed(1)}px)"><path class="halo" d="M${x0 - 6} 0H${L}"/><path d="M${x0 - 6} 0H${L - 84}"/><rect x="${L - 86}" y="-12" width="86" height="24" rx="2"/><text x="${L - 43}" y="4.500" text-anchor="middle">${court(prix)} €</text></g></svg>`;
  }
  function vote(S, k) {
    const v = S.grille.votes[k]; if (!v?.moyennes) return '<p class="petit doux">Le vote du jour arrive au prochain passage.</p>'; const oui = v.n >= S.grille.oui;
    return `<details class="vote"><summary><span>Vote ${nom(k)}</span><span class="urne" role="img" aria-label="${v.n} sur 3">${v.moyennes.map(m => `<i class="${m[2] ? 'oui' : ''}"></i>`).join('')}</span><b>${v.n} sur 3, ${oui ? 'oui' : 'non'}</b></summary>
      <div class="liste petit">${v.moyennes.map(([j, p, ok]) => `<div class="ligne entre"><span>Moyenne de ${j} jours : ${P(p)}</span><b>${ok ? 'au-dessus' : 'en dessous'}</b></div>`).join('')}</div><p class="petit doux">Hier soir, ${nom(k)} valait ${P(v.prix)}. Il faut deux moyennes sur trois pour acheter. Recompté chaque jour.</p></details>`;
  }
  function carte(S) {
    const g = S.grille, k = choix, c = g.cases[k], vrai = c.niveaux.length > 0, prix = prixDe(S, k), pl = c.etages.filter(e => e.plein).length, v = vrai && c.etages.findIndex((e, i) => e.plein && c.niveaux[i + 1] >= prix), a = vrai ? c.etages.reduce((r, e, i) => !e.plein && c.niveaux[i] <= prix ? i : r, -1) : -1;
    return `<div class="gr-t"><div class="seg">${Object.keys(g.cases).map(x => `<button data-gk="${x}" aria-pressed="${x === k}">${nom(x)}</button>`).join('')}</div>${vrai ? '' : '<span class="petit doux">Aperçu</span>'}</div>${echelle(S, k)}
      ${vrai ? `<div class="duo"><div><small>Prochaine vente</small><b>${v >= 0 ? P(c.niveaux[v + 1]) : '—'}</b></div><div><small>Prochain achat</small><b>${a >= 0 ? P(c.niveaux[a]) : '—'}</b></div><div><small>Étages achetés</small><b>${pl} sur ${c.etages.length}</b></div><div><small>Cette grille</small><b>${G(c.gain)}</b></div></div>` : `<p class="petit doux">Si elle s’ouvrait maintenant : les étages pleins seraient achetés tout de suite, les vides en cas de baisse. Chacun se revend ${N(g.pas, 0)} % plus haut.</p>`}${vote(S, k)}`;
  }
  function ordres(S, n) {
    const l = S.grille.mvts.slice(0, n); if (!l.length) return '<p class="doux">Aucun ordre pour l’instant.</p>';
    return `<div class="liste">${l.map(([t, k, s, prix, eur, gain]) => `<div class="ligne entre ordre"><span class="sens ${s}">${s === 'achat' ? 'Achat' : 'Vente'}</span><span><b>${nom(k)}</b><br><span class="petit doux">à ${P(prix)}, ${D(t)}</span></span><span class="n"><b>${A(eur)}</b>${gain == null ? '' : `<br><span class="petit">${G(gain)}</span>`}</span></div>`).join('')}</div>`;
  }
  /* Pour l'assistant : des faits, jamais un conseil. */
  function faits(S) {
    const g = S.grille, c = S.reel;
    return `LA GRILLE (vrais euros) : ${c.actif ? 'allumée' : 'éteinte'}${c.raison && !c.actif ? ` (${c.raison})` : ''}. Départ ${A(c.somme)}, maintenant ${A(c.valeur)}, écart ${A(c.valeur - c.somme)}. ${c.nb} ventes, ${c.gagnants} gagnantes. ${Object.keys(g.cases).map(k => { const x = g.cases[k], v = g.votes[k]; return `${nom(k)} : ${x.niveaux.length ? `grille ouverte, ${x.etages.filter(e => e.plein).length} étages achetés sur ${x.etages.length}, de ${court(x.niveaux[0])} à ${court(x.niveaux.at(-1))} euros` : 'grille fermée'}${v?.n != null ? `, vote ${v.n} sur 3 (${v.n >= g.oui ? 'oui' : 'non'})` : ''}.`; }).join(' ')} Derniers ordres : ${g.mvts.slice(0, 4).map(m => `${m[2]} ${nom(m[1])} à ${court(m[3])} euros`).join(' ; ') || 'aucun'}. Somme minimum : ${N(Math.ceil(g.minimum), 0)} euros.`;
  }
  return { nom, carte, ordres, choisir, faits, vote };
})();
