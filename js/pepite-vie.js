/* La vie de Pépite : ce qu'il dit, quand il réagit, sa tenue du moment. Il commente, il ne donne jamais d'ordre au bot. */
(() => {
  const lire = k => { try { return localStorage.getItem('acti.pep.' + k); } catch { return null; } }, ecrire = (k, v) => { try { localStorage.setItem('acti.pep.' + k, v); } catch { /* sans mémoire */ } };
  const jour = (d = new Date()) => `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`, auPlus = (k, ms) => { if (Date.now() - (+lire('t.' + k) || 0) < ms) return false; ecrire('t.' + k, Date.now()); return true; }, unJour = k => { if (lire('j.' + k) === jour()) return false; ecrire('j.' + k, jour()); return true; };
  const tire = l => l[Math.random() * l.length | 0];
  let file = [], parle = false;
  const dire = (t, ms = 5200) => { if (file.length > 3) return; file.push([t, ms]); if (!parle) suite(); };
  function suite() { const x = file.shift(); if (!x) { parle = false; return; } parle = true; if (!PEPITE.ouvert()) PEPITE.dire(...x); setTimeout(suite, x[1] + 500); }

  const PAGES = { Argent: 'Le tour du propriétaire', Solde: 'Tes sous sont ici', Marché: 'Qui monte, qui baisse ?', Historique: 'Tous tes trades', Graphiques: 'Flèche = achat ou vente', Statistiques: 'Les chiffres parlent', Risque: 'Le plus important, chef', Jour: 'Le point du jour', Badges: 'Beau tableau de chasse', Jeux: 'On joue, chef ?', Intelligence: 'Ici, on réfléchit avant d’acheter', Actus: 'Les nouvelles du jour', État: 'Petit contrôle technique', Réglages: 'On touche avec soin' };
  const BLAGUES = ['Le Bitcoin fait du yoyo', 'Moi, je vaux de l’or', 'Je suis une valeur sûre', 'Stop-loss ? Stop, là !', 'Acheter haut ? Quel fada !', 'La patience, ça rapporte', 'Mon régime ? Des bougies', 'Peuchère, il hésite encore', 'Un creux ? Je goûte', 'Tranquille, on surveille', 'Je brille même en baisse', 'J’ai ma chambre, chef. Tu as vu ?', 'Je garde l’œil ouvert'];
  const HISTOIRE = ['Je suis né dans une mine de données.', 'Mon antenne ? Une vieille courbe du Bitcoin.', 'Avant, je triais des pièces. Très lentement.', 'Un jour, j’ai tout misé sur un caillou. Perdu.', 'Depuis, je ne sors jamais sans mon stop.', 'Et je t’ai trouvé, chef. Belle pioche !'];

  /* Tenue gagnée aux jeux : elle passe avant celle du moment. */
  const armoire = () => { try { return JSON.parse(localStorage.getItem('acti.jeux') || '{}'); } catch { return {}; } }, portee = () => armoire().porte || '';
  /* Il grandit avec les ventes. Les trades vécus avant la grille comptent toujours. */
  const trades = S => S ? (S.vecu || 0) + S.reel.trades.length : 0, niveau = S => { const n = trades(S); return n >= 100 ? 3 : n >= 50 ? 2 : n >= 10 ? 1 : 0; };
  function tenue(S, now = new Date()) {
    const m = now.getMonth() + 1, j = now.getDate(), h = now.getHours();
    if (lire('fete') && lire('fete') === `${j}/${m}`) return 'fete';
    if (m === 1 && j >= 2 && j <= 12) return h >= 23 || h < 7 ? 'nuit' : 'galette'; if ((m === 12 && j === 31) || (m === 1 && j === 1)) return 'fete'; if (m === 12 && j >= 1 && j <= 28) return h >= 23 || h < 7 ? 'nuit' : 'noel'; if (m === 10 && j >= 24) return 'halloween';
    if (h >= 22 || h < 7) return 'nuit'; if (S && Object.values(S.buts).some(b => b?.t && Date.now() - b.t < 864e5)) return 'couronne'; return '';
  }
  /* Tendance moyenne des cryptos sur 24 h, montrée par l'antenne. */
  const marche = () => { const v = bouge('j').map(x => x.v).filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };

  function habiller(S, mode) {
    const m = S ? marche() : null, q = portee();
    PEPITE.contexte({ teinte: armoire().teinte, ami: armoire().ami, niveau: niveau(S), argent: false, tenue: q || tenue(S), lunettes: q === 'lunettes' || (!q && m != null && m > 2 && tenue(S) !== 'nuit'), antenne: m == null ? 0 : Math.max(-32, Math.min(38, -m * 7)) });
    PEPITE.jauge(null);
    return m;
  }

  let pret = false;
  function bonjour(S, mode) {
    pret = true;
    const h = new Date().getHours(), m = habiller(S, mode), n = (+lire('visites') || 0) + 1, neuf = unJour('bonjour');
    if (!lire('debut')) ecrire('debut', Date.now());
    if (n > 1 && !lire('paquet')) { const t = setInterval(() => { if (AMIS.offrir()) clearInterval(t); }, 1200); }
    if (n > 1 && !lire('chambre')) { ecrire('chambre', 1); setTimeout(() => { PEPITE.jouer('cadeau'); dire('Chef, j’ai ma chambre ! Viens voir dans Plus, Pépite.', 8000); }, 5000); } else if (h >= 1 && h < 5 && unJour('tard')) dire('Encore debout, chef ? Je surveille, dors tranquille.', 6000);
    { const d = new Date(), k = d.getMonth() + 1 + '-' + d.getDate(); if ((k === '1-1' || (k === '12-31' && h >= 20)) && unJour('feux')) setTimeout(() => { PEPITE.jouer('feux'); dire(k === '1-1' ? 'Bonne année, chef !' : 'Bientôt la nouvelle année !', 6000); }, 6000); }
    if (n === 1) { ecrire('visites', 1); dire('Moi, c’est Pépite !'); dire('Touche-moi pour parler'); return; }
    if (neuf) { ecrire('visites', n); dire(`${h < 5 || h >= 18 ? 'Bonsoir' : 'Bonjour'} chef !`, 3200); if (m != null) dire(m > 2 ? 'Le marché est en forme' : m < -2 ? 'Marché en baisse, prudence' : 'Marché calme aujourd’hui', 4200); const k = +lire('histoire') || 0; if (n % 3 === 0 && k < HISTOIRE.length) { ecrire('histoire', k + 1); dire(HISTOIRE[k], 6000); } }
  }

  /* À chaque nouvelle lecture des données : un événement n'est commenté qu'une fois. */
  function nouvelles(S, mode) {
    habiller(S, mode);
    const nv = niveau(S), vn = lire('niveau'); if (vn !== null && nv > +vn) { PEPITE.jouer('gagne'); PEPITE.son('gagne'); dire('J’ai grandi, chef ! Regarde ma médaille.', 8000); } if (vn !== String(nv)) ecrire('niveau', nv);
    { const c = S.reel, x = S.grille.mvts[0], id = x ? String(x[0]) + x[1] + x[2] : '', vu = lire('mvt');
      if (vu !== null && id && vu !== id) { const n = GRILLE.nom(x[1]); if (x[2] === 'achat') { PEPITE.crypto(x[1]); PEPITE.son('achat'); dire(`Étage acheté : ${n}.`); } else { const g = x[5] > 0; PEPITE.jouer(g ? tire(['gagne', 'fusee', 'applaudit']) : 'triste'); PEPITE.son(g ? 'gagne' : 'triste'); PEPITE.vibre(g ? [20, 40, 20] : 30); dire(`${n} vendu : ${G(x[5]).replace(/<[^>]+>/g, '')}`); if (!g) dire(`Il reste ${A(c.valeur)}. Ça arrive, chef.`, 6000); } }
      if (vu !== id) ecrire('mvt', id);
      const seuil = c.somme * S.reglages.perte_totale / 100, perdu = c.somme - c.valeur; if (c.actif && seuil > 0 && perdu >= seuil * .75 && unJour('limite.reel')) { PEPITE.jouer('surpris'); dire(`Limite de perte proche ! ${A(perdu)} perdus sur ${A(seuil)}.`, 9000); } }
    const f = bouge('j').filter(x => x.v != null).sort((a, b) => Math.abs(b.v) - Math.abs(a.v))[0]; if (f && Math.abs(f.v) >= 8 && unJour('fort.' + f.paire)) { const s = f.paire.split('-')[0]; PEPITE.crypto(s, 'montre'); dire(`${s} : ${f.v > 0 ? '+' : ''}${N(f.v, 1)} % en 24 h`); }
    const d = new Date(), b = S.reel.btc0, prix = S.marche.find(x => x.paire === 'BTC-EUR')?.bid; if (d.getDay() === 0 && S.reel.actif && b && prix && unJour('btc')) { const bot = 100 * (S.reel.valeur / S.reel.somme - 1), btc = 100 * (prix / b.prix - 1); dire(`La grille ${N(bot, 1)} %, Bitcoin ${N(btc, 1)} %. ${bot > btc ? 'Elle mène !' : 'Le Bitcoin mène.'}`, 8000); }
  }

  /* De temps en temps, il sort sa pancarte quand une crypto chute fort. La même pas plus d'une fois toutes les 3 heures. */
  const CHUTE = -5;
  function chute() {
    if (!pret || document.hidden || PEPITE.ouvert() || PEPITE.occupe() || typeof S !== 'object' || !S || document.querySelector('dialog[open]')) return;
    const l = bouge('j').filter(x => x.v != null && x.v <= CHUTE).sort((a, b) => a.v - b.v).map(x => [x.paire.split('-')[0], x.v]).filter(([k]) => Date.now() - (+lire('t.panc.' + k) || 0) > 108e5);
    if (!l.length || !auPlus('panc', 9e5)) return; const [k, v] = l[0]; ecrire('t.panc.' + k, Date.now()); PEPITE.pancarte(k, v); dire(`${GRILLE.nom(k)} chute, chef.`, 5000);
  }
  setInterval(chute, 2e4);

  window.VIE = {
    chute,
    trades, niveau, lire, ecrire, auPlus, unJour,
    bonjour, nouvelles, habiller, dire,
    page(e) { if (pret && !PEPITE.occupe()) { const m = marche(), a = { Solde: 'pieces', Marché: m < -1 ? 'pluie' : m > 1 ? 'surf' : 'yoyo', Historique: 'journal', Graphiques: 'telescope', Statistiques: 'jongle', Risque: 'boxe', Badges: 'applaudit', Jeux: 'manette', Jour: 'cafe', Actus: 'journal', État: 'telescope', Assistant: 'reverence', Intelligence: 'bouclier' }[e]; if (a && auPlus('geste.' + e, 6e4)) setTimeout(() => PEPITE.jouer(a), 900); } if (pret && PAGES[e] && unJour('page.' + e)) dire(PAGES[e], 3000); },
    anniversaire: v => v === undefined ? lire('fete') || '' : ecrire('fete', v),
  };
  setInterval(() => { if (document.hidden || PEPITE.ouvert() || PEPITE.inactif() < 9e4 || !auPlus('blague', 18e5)) return; dire(tire(BLAGUES), 4500); }, 3e4);
  habiller(null, 'sim');
})();
