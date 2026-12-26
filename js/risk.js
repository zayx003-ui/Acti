// Gestion du risque. fx = valeur en euros d'une unité de la devise de cotation.
export function positionSize({ capital, riskPct, entry, sl, fx = 1 }) {
  const per = Math.abs(entry - sl) * fx; if (!(capital > 0 && riskPct > 0 && entry > 0 && sl > 0 && per > 0 && fx > 0)) return null;
  const riskEur = capital * riskPct / 100, qty = riskEur / per, value = qty * entry * fx;
  return { riskEur, qty, value, exposure: value / capital, stopPct: Math.abs(entry - sl) / entry * 100 };
}
export function riskPercent({ capital, qty, entry, sl, fx = 1 }) {
  if (!(capital > 0 && qty > 0 && entry > 0 && sl > 0 && fx > 0)) return null;
  const eur = Math.abs(entry - sl) * qty * fx; return { eur, pct: eur / capital * 100 };
}
const dir = s => (s === 'short' ? -1 : 1);
export const stopFromPct = ({ side, entry, pct }) => (entry > 0 && pct > 0 && (side === 'short' || pct < 100) ? entry * (1 - dir(side) * pct / 100) : null);
export function stopFromRisk({ side, entry, qty, riskEur, fx = 1 }) {
  if (!(entry > 0 && qty > 0 && riskEur > 0 && fx > 0)) return null; const s = entry - dir(side) * riskEur / (qty * fx); return s > 0 ? s : null;
}
export function takeProfit({ side, entry, sl, rr }) {
  if (!(entry > 0 && sl > 0 && rr > 0) || (entry - sl) * dir(side) <= 0) return null; const p = entry + dir(side) * Math.abs(entry - sl) * rr; return p > 0 ? p : null;
}
export function riskReward({ side, entry, sl, tp }) {
  const d = dir(side); if (!(entry > 0 && sl > 0 && tp > 0) || (entry - sl) * d <= 0 || (tp - entry) * d <= 0) return null;
  const rr = Math.abs(tp - entry) / Math.abs(entry - sl); return { rr, breakeven: 100 / (1 + rr) };
}
export function scenarios({ side, entry, sl, tp, qty, fx = 1, capital }) {
  const d = dir(side), row = (name, price, note) => { const pnl = (price - entry) * d * qty * fx; return { name, price, pnl, pct: capital > 0 ? pnl / capital * 100 : null, note }; };
  const slip = entry + (sl - entry) * 1.5, half = (sl + entry) / 2;
  const out = [row('Trou de cotation : sortie 50 % plus loin que le stop', slip, 'Un stop ne garantit pas le prix de sortie.'), row('Stop-loss touché', sl, 'La perte prévue.'), row('Sortie manuelle à mi-chemin du stop', half, 'Perte réduite.'), row('Sortie au prix d’entrée', entry, 'Ni gain ni perte, hors frais.')];
  if (tp) out.push(row('Sortie à la moitié de l’objectif', (entry + tp) / 2, 'Gain partiel.'), row('Take-profit touché', tp, 'Le gain prévu.'));
  return out;
}
// Capital après n pertes consécutives en risquant toujours riskPct % du capital restant.
export const losingStreak = (capital, riskPct, n) => Array.from({ length: n + 1 }, (_, i) => capital * (1 - riskPct / 100) ** i);
export const recoveryPct = lossPct => (lossPct >= 100 ? Infinity : lossPct / (100 - lossPct) * 100);
// Espérance par trade, en multiples du risque (R).
export const expectancyR = (winRate, rr) => winRate / 100 * rr - (1 - winRate / 100);
