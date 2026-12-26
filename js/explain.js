// Lecture pédagogique des indicateurs, calculée à partir des vraies valeurs.
import { price, num, pct } from './ui.js';
const last = a => a?.at(-1) ?? null;
export const IND = {
  ema20: { name: 'EMA 20', color: '#5aa9e6', on: true }, ema50: { name: 'EMA 50', color: '#c792ea', on: true }, ema200: { name: 'EMA 200', color: '#e8ebec', on: false },
  vwap: { name: 'VWAP', color: '#f2a65a', on: false }, bb: { name: 'Bollinger', color: '#7c8a91', on: false }, vol: { name: 'Volume', color: '#7c8a91', on: true }, rsi: { name: 'RSI', color: '#5aa9e6', on: true }, macd: { name: 'MACD', color: '#5aa9e6', on: false }, sr: { name: 'Supports / résistances', color: '#7c8a91', on: true },
};
export function explain(c, A, intra) {
  const p = c.at(-1).c, L = c.length, need = n => `Indisponible : il faut ${n} bougies, il y en a ${L}.`;
  const r = last(A.rsi), h = last(A.macd.hist), hp = A.macd.hist.at(-2), m = last(A.macd.line), s = last(A.macd.signal), u = last(A.bb.up), l = last(A.bb.low), mid = last(A.bb.mid), vw = last(A.vwap), e = [last(A.ema20), last(A.ema50), last(A.ema200)], w = u != null ? (u - l) / mid * 100 : null, v = A.vol;
  return [
    { id: 'rsi', name: 'RSI (14)', value: r == null ? '—' : num(r, 1), tone: r == null ? 'mut' : r >= 70 ? 'down' : r <= 30 ? 'up' : 'flat',
      read: r == null ? need(15) : r >= 70 ? 'Zone de surachat : la hausse a été rapide, une pause est possible.' : r <= 30 ? 'Zone de survente : la baisse a été rapide, un rebond est possible.' : r >= 50 ? 'Zone neutre, avec un léger avantage aux acheteurs.' : 'Zone neutre, avec un léger avantage aux vendeurs.',
      what: 'Le RSI compare la force des hausses et des baisses sur 14 bougies. Il va de 0 à 100. Surachat (au-dessus de 70) veut dire « monté très vite », survente (sous 30) « descendu très vite ».',
      limits: 'Dans une forte tendance, il peut rester au-dessus de 70 ou sous 30 longtemps. Surachat ne veut donc pas dire « vendre ».',
      ex: r == null ? 'Avec un RSI à 75, on évite souvent d’acheter en retard et on attend un repli.' : `Ici le RSI vaut ${num(r, 1)}. ${r >= 70 ? 'Plutôt que d’acheter maintenant, on peut attendre qu’il repasse sous 70.' : r <= 30 ? 'On peut attendre qu’il repasse au-dessus de 30 avant de croire à un rebond.' : 'Il ne donne pas de signal seul : on regarde la tendance et les niveaux.'}` },
    { id: 'macd', name: 'MACD (12, 26, 9)', value: h == null ? '—' : price(h), tone: h == null ? 'mut' : h > 0 ? 'up' : 'down',
      read: h == null ? need(34) : `${h > 0 ? 'Élan haussier' : 'Élan baissier'}${hp != null ? (Math.abs(h) > Math.abs(hp) ? ' qui accélère.' : ' qui ralentit.') : '.'}${hp != null && h * hp < 0 ? ' La ligne vient de croiser son signal.' : ''}`,
      what: 'Le MACD mesure l’élan (momentum) : l’écart entre une moyenne rapide et une moyenne lente du prix. La valeur affichée est l’histogramme, soit la ligne MACD moins sa ligne de signal.',
      limits: 'Il réagit en retard et donne beaucoup de faux signaux quand le marché n’a pas de direction.',
      ex: h == null ? 'Quand l’histogramme passe de négatif à positif, l’élan devient haussier.' : `Ici : ligne ${price(m)}, signal ${price(s)}. ${h > 0 ? 'Tant que l’histogramme reste positif, l’élan est du côté des acheteurs.' : 'Un retour au-dessus de zéro montrerait que les vendeurs s’essoufflent.'}` },
    { id: 'ema', name: 'EMA 20, 50 et 200', value: e.map(x => (x == null ? '—' : price(x))).join(' · '), tone: A.trend?.dir || 'mut',
      read: (e[0] == null ? need(20) : `Prix ${p > e[0] ? 'au-dessus' : 'en dessous'} de l’EMA 20${e[1] != null ? `, ${p > e[1] ? 'au-dessus' : 'en dessous'} de l’EMA 50` : ''}${e[2] != null ? ` et ${p > e[2] ? 'au-dessus' : 'en dessous'} de l’EMA 200.` : '.'}`) + (e[2] == null && e[0] != null ? ` EMA 200 indisponible : ${L} bougies chargées sur 200.` : ''),
      what: 'Une moyenne mobile lisse le prix pour montrer sa direction. L’EMA donne plus de poids aux bougies récentes. 20 = court terme, 50 = moyen terme, 200 = long terme.',
      limits: 'Elle suit le prix, elle ne le prédit pas. Sans tendance, le prix la traverse sans arrêt.',
      ex: e[1] == null ? 'Prix > EMA 20 > EMA 50 > EMA 200 : les quatre sont alignés, la tendance haussière est claire.' : `Ici l’EMA 20 est ${e[0] > e[1] ? 'au-dessus' : 'en dessous'} de l’EMA 50 : le court terme est ${e[0] > e[1] ? 'plus fort' : 'plus faible'} que le moyen terme.` },
    { id: 'vwap', name: intra ? 'VWAP du jour' : 'VWAP glissant (20)', value: vw == null ? '—' : price(vw), tone: vw == null ? 'mut' : p > vw ? 'up' : 'down',
      read: vw == null ? 'Indisponible : pas de volume, ou pas assez de bougies.' : `Prix ${pct(Math.abs(p / vw - 1) * 100)} ${p > vw ? 'au-dessus' : 'en dessous'} du prix moyen payé.`,
      what: 'Le VWAP est le prix moyen payé, pondéré par les volumes : un échange de 1 000 titres compte plus qu’un échange de 10.' + (intra ? ' Il repart de zéro chaque jour (minuit UTC).' : ' Sur des bougies d’un jour ou plus, il est calculé ici sur les 20 dernières.'),
      limits: 'Surtout utile dans la journée. Si les données débutent après minuit UTC, le premier jour affiché est incomplet. Il ne dit rien de la suite.',
      ex: vw == null ? 'Si le VWAP est à 100 et le prix à 103, l’acheteur moyen du jour est gagnant de 3 %.' : `Acheter à ${price(p)} revient à payer ${p > vw ? 'plus cher' : 'moins cher'} que l’acheteur moyen (${price(vw)}).` },
    { id: 'vol', name: 'Volume', value: v ? '× ' + num(v.ratio, 2) : '—', tone: !v ? 'mut' : v.ratio >= 1.5 ? 'up' : 'flat',
      read: !v ? 'Indisponible : volume absent ou moins de 22 bougies.' : v.ratio >= 2 ? 'Activité inhabituelle : au moins deux fois la moyenne.' : v.ratio >= 1.5 ? 'Activité plus forte que d’habitude.' : v.ratio < .6 ? 'Marché calme, mouvements moins fiables.' : 'Activité normale.',
      what: 'Le volume compte ce qui a été échangé. La valeur compare la dernière bougie terminée à la moyenne des 20 précédentes.',
      limits: 'Il montre l’intensité, pas la direction : un gros volume accompagne autant une panique qu’un achat massif. Pour la crypto, il ne concerne que Revolut X.',
      ex: 'Un prix qui casse une résistance avec un volume × 2 est plus crédible qu’une cassure avec un volume × 0,5.' },
    { id: 'bb', name: 'Bandes de Bollinger (20, 2)', value: u == null ? '—' : `${price(l)} à ${price(u)}`, tone: 'flat',
      read: u == null ? need(20) : (p > u ? 'Prix au-dessus de la bande haute : mouvement inhabituellement fort.' : p < l ? 'Prix sous la bande basse : mouvement inhabituellement fort.' : 'Prix à l’intérieur des bandes.') + ` Largeur : ${pct(w, 1)} du prix.`,
      what: 'Deux bandes placées à 2 écarts-types autour de la moyenne 20. L’écart-type mesure la dispersion : plus le prix bouge (volatilité), plus les bandes s’écartent.',
      limits: 'Toucher une bande n’est pas un signal de retournement : en tendance forte, le prix peut la longer.',
      ex: 'Des bandes très serrées annoncent souvent un mouvement plus ample, sans dire dans quel sens.' },
  ];
}
