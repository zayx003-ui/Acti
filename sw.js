/* ACTI gardée sur le téléphone : l'appli s'ouvre tout de suite, même si le réseau est lent ou si GitHub est en panne.
   Le bot remplit la version et la liste des fichiers à chaque publication. Une nouvelle version se télécharge en entier avant de remplacer l'ancienne. */
const VERSION = '__VERSION__', EMPREINTES = '__FICHIERS__', FICHIERS = Object.keys(EMPREINTES), COQUE = 'acti-' + VERSION, DONNEES = 'acti-donnees', base = new URL('./', self.location).pathname;
const garde = (nom, cle, r) => caches.open(nom).then(c => c.put(base + cle, r));

self.addEventListener('install', e => e.waitUntil((async () => {
  /* Seuls les fichiers qui ont changé sont téléchargés ; les autres viennent de la copie déjà sur le téléphone. La mise à jour prend une ou deux secondes. */
  const c = await caches.open(COQUE), vieux = [];
  for (const n of await caches.keys()) if (n.startsWith('acti-') && n !== COQUE && n !== DONNEES) { const v = await caches.open(n), l = await v.match(base + '.empreintes'); if (l) vieux.push([v, await l.json()]); }
  const prendre = async f => {
    for (const [v, l] of vieux) if (l[f] === EMPREINTES[f]) { const r = await v.match(base + f); if (r) return c.put(base + f, r); }
    for (let k = 0; ; k++) try { const r = await fetch(`${f}?v=${EMPREINTES[f]}`, { cache: 'no-store' }); if (!r.ok) throw Error(f); return await c.put(base + f, r); } catch (x) { if (k > 2) throw x; await new Promise(g => setTimeout(g, 800 * (k + 1))); }
  };
  await Promise.all(FICHIERS.map(prendre)); await c.put(base + '.empreintes', new Response(JSON.stringify(EMPREINTES)));
  await self.skipWaiting();
})()));
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const n of await caches.keys()) if (n.startsWith('acti-') && n !== COQUE && n !== DONNEES) await caches.delete(n);
  await self.clients.claim();
})()));

/* Les chiffres (toujours chiffrés) : le réseau d'abord. S'il traîne ou s'il est en panne, la dernière copie connue. */
async function donnees(e, cle, patience) {
  const copie = await (await caches.open(DONNEES)).match(base + cle);
  const reseau = fetch(e.request).then(async r => { if (!r.ok) throw Error(r.status); await garde(DONNEES, cle, r.clone()); return r; });
  e.waitUntil(reseau.catch(() => {}));
  if (!copie) return reseau;
  return Promise.race([reseau.catch(() => copie), new Promise(f => setTimeout(f, patience, copie))]);
}
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url); if (e.request.method !== 'GET' || u.origin !== self.location.origin || !u.pathname.startsWith(base)) return;
  const cle = u.pathname.slice(base.length) || 'index.html';
  if (cle === 'donnees.json') e.respondWith(donnees(e, cle, u.search === '?vite' ? 0 : 6000));
  else if (cle === 'labo.json' || cle.startsWith('bougies/')) e.respondWith(donnees(e, cle, 8000));
  else if (FICHIERS.includes(cle)) e.respondWith(caches.open(COQUE).then(c => c.match(base + cle)).then(r => r || fetch(e.request)));
});
