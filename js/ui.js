// Aides d'interface : échappement, formats français, dialogues, icônes, brouillons.
export const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nf = (o) => { const f = new Intl.NumberFormat('fr-FR', o); return v => f.format(v); };
export const num = (v, d = 2) => (v == null || !isFinite(v) ? (v === Infinity ? '∞' : '—') : nf({ maximumFractionDigits: d, minimumFractionDigits: Math.min(d, 2) })(v));
export const price = v => { if (v == null || !isFinite(v)) return '—'; const a = Math.abs(v); return nf(a >= .1 || !a ? { maximumFractionDigits: 2, minimumFractionDigits: 2 } : { maximumSignificantDigits: a >= .01 ? 2 : 3 })(v); };
export const eur = v => (v == null || !isFinite(v) ? '—' : nf({ style: 'currency', currency: 'EUR' })(v));
export const sEur = v => (v == null ? '—' : (v > 0 ? '+' : '') + eur(v));
export const pct = (v, d = 2) => (v == null || !isFinite(v) ? '—' : num(v, d) + ' %');
export const sPct = v => (v == null || !isFinite(v) ? '—' : (v > 0 ? '+' : '') + pct(v));
export const qty = v => (v == null || !isFinite(v) ? '—' : nf(Math.abs(v) >= 1 ? { maximumFractionDigits: 2 } : { maximumSignificantDigits: 2 })(v));
export const sign = v => (v > 0 ? 'up' : v < 0 ? 'down' : 'mut');
export const big = v => (v == null ? '—' : nf({ notation: 'compact', maximumFractionDigits: 1 })(v));
export const dt = t => (t ? new Date(t).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' }) : '—');
export const day = t => new Date(t).toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' });
export const hm = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
export const toLocalInput = t => { const d = new Date(t); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
export const parseNum = s => { const v = String(s ?? '').trim().replace(/[\s\u202f\u00a0]/g, '').replace(',', '.'); return v === '' ? null : Number.isFinite(+v) ? +v : NaN; };
export const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
export const safeUrl = u => { try { const x = new URL(u); return x.protocol === 'https:' ? x.href : null; } catch { return null; } };
export const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return ''; } };
export const srcLink = u => { const s = safeUrl(u); return s ? `<a href="${esc(s)}" target="_blank" rel="noopener">${esc(host(s))}</a>` : '<span class="mut">source non fournie</span>'; };

const P = { dashboard: 'M4 4h7v9H4zM13 4h7v5h-7zM13 11h7v9h-7zM4 15h7v5H4z', marches: 'M4 17l5-6 4 3 7-9M15 5h5v5', premarket: 'M3 18h18M6 18a6 6 0 0112 0M12 4v4M4.5 9.5l2 1.5M19.5 9.5l-2 1.5', graphiques: 'M7 4v3M7 15v4M5 7h4v8H5zM16 3v5M16 14v6M14 8h4v6h-4z', journal: 'M6 3h12v18H6zM9 8h6M9 12h6M9 16h3', statistiques: 'M5 20V11M12 20V4M19 20v-6', assistant: 'M4 5h16v11H11l-5 4v-4H4zM8 9h8M8 12h5', bot: 'M5 9h14v10H5zM12 9V5M9 5h6M9 13v2M15 13v2M2 13v3M22 13v3', risque: 'M12 3l8 3v6c0 5-3.5 7.5-8 9-4.500-1.500-8-4-8-9V6z', parametres: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4', plus: 'M12 5v14M5 12h14', more: 'M5 12h.01M12 12h.01M19 12h.01', refresh: 'M20 11a8 8 0 10-2 6M20 5v6h-6', trash: 'M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13', edit: 'M4 20h4L19 9l-4-4L4 16z', close: 'M6 6l12 12M18 6L6 18', up: 'M12 19V5M6 11l6-6 6 6', down: 'M12 5v14M6 13l6 6 6-6', flat: 'M5 12h14', send: 'M4 12l16-8-6 16-3-7z' };
export const ic = (n) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${P[n]}"/></svg>`;
export const trendTag = t => (t ? `<span class="tag ${t.dir}">${ic(t.dir)}${{ up: 'Haussière', down: 'Baissière', flat: 'Neutre' }[t.dir]}${t.short ? ' (court terme)' : ''}</span>` : '<span class="tag mut">Tendance indisponible</span>');
export const empty = (title, text, btn = '') => `<div class="empty"><b>${title}</b><p>${text}</p>${btn}</div>`;
export const field = (id, label, val = '', o = {}) => `<label class="f" for="${id}"><span>${label}</span><span class="inp"><input id="${id}" name="${o.name || id}" type="${o.type || 'text'}" ${o.type ? '' : `inputmode="${o.mode || 'decimal'}"`} value="${esc(val)}" placeholder="${esc(o.ph || '')}" autocomplete="off" ${o.attr || ''}>${o.unit ? `<i>${o.unit}</i>` : ''}</span><small class="err" id="${id}-err"></small>${o.help ? `<small>${o.help}</small>` : ''}</label>`;
export const select = (id, label, opts, val) => `<label class="f" for="${id}"><span>${label}</span><select id="${id}" name="${id}">${opts.map(o => { const [v, t] = Array.isArray(o) ? o : [o, o]; return `<option value="${esc(v)}" ${String(v) === String(val) ? 'selected' : ''}>${esc(t)}</option>`; }).join('')}</select></label>`;
export const seg = (name, opts, val) => `<div class="seg" role="group">${opts.map(([v, t]) => `<button type="button" data-${name}="${esc(v)}" aria-pressed="${String(v) === String(val)}">${t}</button>`).join('')}</div>`;

let tT; export function toast(msg, bad) { const t = $('#toast'); t.textContent = msg; try { t.hidePopover(); t.showPopover(); } catch { /* popover absent */ } t.className = 'show' + (bad ? ' bad' : ''); clearTimeout(tT); tT = setTimeout(() => { t.className = ''; }, bad ? 6000 : 3000); }
export function modal(title, body, onOpen) {
  const d = $('#modal'); d.innerHTML = `<header><h2>${title}</h2><button class="icon" data-x aria-label="Fermer">${ic('close')}</button></header><div class="mb">${body}</div>`;
  $('[data-x]', d).onclick = () => d.close(); if (!d.open) d.showModal(); d.scrollTop = 0; onOpen?.(d, () => d.close()); return d;
}
export const confirmBox = (title, text, yes = 'Confirmer') => new Promise(res => {
  let ok = false; const d = $('#confirm'); d.innerHTML = `<h2>${title}</h2><p>${text}</p><div class="row end"><button class="ghost" data-n>Annuler</button><button class="danger" data-y>${yes}</button></div>`;
  $('[data-n]', d).onclick = () => d.close(); $('[data-y]', d).onclick = () => { ok = true; d.close(); }; d.onclose = () => res(ok); d.showModal();
});
// Mini-Markdown sûr : tout est échappé avant mise en forme.
export function md(s) {
  const inl = x => esc(x).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/(^|\W)\*(?!\s)([^*]+?)\*/g, '$1<em>$2</em>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const out = []; let li = null, tb = null; const flush = () => { if (li) out.push(`<${li.k}>${li.v.map(v => `<li>${v}</li>`).join('')}</${li.k}>`); li = null; if (tb) out.push(`<div class="scroll"><table>${tb.map((r, i) => `<tr>${r.map(c => (i ? `<td>${c}</td>` : `<th>${c}</th>`)).join('')}</tr>`).join('')}</table></div>`); tb = null; };
  for (const l of String(s).split('\n')) {
    let m; if (/^\s*\|.*\|\s*$/.test(l)) { if (li) flush(); if (!/^[\s|:-]+$/.test(l)) (tb ||= []).push(l.trim().slice(1, -1).split('|').map(c => inl(c.trim()))); continue; }
    if ((m = l.match(/^\s*[-*•]\s+(.*)/))) { if (tb || li?.k === 'ol') flush(); (li ||= { k: 'ul', v: [] }).v.push(inl(m[1])); continue; }
    if ((m = l.match(/^\s*\d+[.)]\s+(.*)/))) { if (tb || li?.k === 'ul') flush(); (li ||= { k: 'ol', v: [] }).v.push(inl(m[1])); continue; }
    if (!l.trim()) { if (tb) flush(); continue; } flush();
    if ((m = l.match(/^#{1,4}\s+(.*)/))) out.push(`<h4>${inl(m[1])}</h4>`); else if (/^\s*-{3,}\s*$/.test(l)) out.push('<hr>'); else out.push(`<p>${inl(l)}</p>`);
  }
  flush(); return out.join('');
}
// Brouillons locaux : ce qui est tapé survit à un rechargement de la page.
const LS = 'tc-draft'; let D = {}; try { D = JSON.parse(localStorage.getItem(LS)) || {}; } catch { /* indisponible */ }
const saveD = () => { try { localStorage.setItem(LS, JSON.stringify(D)); } catch { /* indisponible */ } };
export function drafts(form, key) {
  const d = D[key] || {}; for (const e of form.querySelectorAll('input[id]:not([type=file]),select[id],textarea[id]')) if (e.id in d) e.value = d[e.id];
  form.addEventListener('input', e => { if (!e.target.id || e.target.type === 'file') return; (D[key] ||= {})[e.target.id] = e.target.value; saveD(); });
  return { clear() { delete D[key]; saveD(); }, has: Object.keys(d).length > 0, set(id, v) { (D[key] ||= {})[id] = v; saveD(); } };
}
