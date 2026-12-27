/* Les animations de l'appli (pas celles de Pépite). Chacune répond à un geste ou montre ce qui vient de changer. Tout se coupe si le téléphone demande moins d'animations. */
window.MOUV = (() => {
  const calme = () => matchMedia('(prefers-reduced-motion:reduce)').matches, racine = document.documentElement;

  /* Ouverture : deux panneaux s'écartent. */
  function rideau() {
    if (calme()) return; const d = document.createElement('div'); d.id = 'rideau'; d.setAttribute('aria-hidden', 'true'); d.innerHTML = '<i></i><i></i>'; document.body.append(d);
    requestAnimationFrame(() => requestAnimationFrame(() => d.classList.add('va'))); setTimeout(() => d.remove(), 900);
  }
  /* Thème : le blanc (ou le noir) grandit en cercle depuis le bouton. */
  function cercle(pose, ou) {
    if (calme() || !document.startViewTransition || !ou) { pose(); return; }
    const b = ou.getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2, r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    racine.classList.add('cercle'); const t = document.startViewTransition(pose);
    t.ready.then(() => racine.animate({ clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`] }, { duration: 520, easing: 'cubic-bezier(.4,0,.2,1)', pseudoElement: '::view-transition-new(root)' })).catch(() => {});
    t.finished.finally(() => racine.classList.remove('cercle'));
  }
  /* Compteur : chaque chiffre roule jusqu'à sa valeur, comme sur un vieux tableau d'affichage. */
  const der = new Map();
  function rouler(e, fin) {
    const cle = e.id || 'gros', avant = der.get(cle); der.set(cle, fin); if (calme() || !avant || avant === fin || /•/.test(fin)) return;
    const a = avant.padStart(fin.length), monte = parseFloat(fin.replace(/[^\d,-]/g, '').replace(',', '.')) >= parseFloat(avant.replace(/[^\d,-]/g, '').replace(',', '.'));
    e.dataset.roule = 1; e.setAttribute('aria-label', fin); e.innerHTML = [...fin].map((c, i) => c === a[a.length - fin.length + i] || !/\d/.test(c) ? `<span aria-hidden="true">${c === ' ' ? '&nbsp;' : c}</span>` : `<span class="roue ${monte ? 'h' : 'b'}" aria-hidden="true" style="--i:${fin.length - i}"><i>${/\d/.test(a[a.length - fin.length + i] || '') ? a[a.length - fin.length + i] : '&nbsp;'}</i><i>${c}</i></span>`).join('');
    setTimeout(() => { if (e.isConnected) e.textContent = fin; }, 1100);
  }
  function compteurs() { for (const e of document.querySelectorAll('#vue .gros[data-n],#vue #total[data-n]')) rouler(e, e.textContent.trim()); }

  /* La barre du menu glisse d'un onglet à l'autre. */
  const nav = document.getElementById('nav'), trait = document.createElement('i'); trait.id = 'glisse'; trait.setAttribute('aria-hidden', 'true');
  function glisser() {
    const b = [...nav.querySelectorAll('[aria-selected=true]')].find(x => x.offsetWidth); if (!b) return; if (!trait.isConnected) nav.append(trait); const n = nav.getBoundingClientRect(), r = b.getBoundingClientRect(), bas = innerWidth <= 820;
    trait.style.width = bas ? r.width * .5 + 'px' : '2px'; trait.style.height = bas ? '2px' : r.height - 16 + 'px'; trait.style.transform = bas ? `translate(${r.left - n.left + r.width * .25}px,0)` : `translate(0,${r.top - n.top + 8 + nav.scrollTop}px)`;
  }
  /* Boutons : l'encre part du doigt. */
  addEventListener('pointerdown', e => {
    const b = e.target.closest?.('button:not(:disabled),.bt'); if (!b || calme() || b.id === 'pepite' || b.closest('.zone,.pep')) return; const r = b.getBoundingClientRect(), t = Math.max(r.width, r.height) * 2.1, o = document.createElement('span'); o.className = 'encre'; o.setAttribute('aria-hidden', 'true');
    const cadre = document.createElement('span'); cadre.className = 'encre-c'; cadre.append(o); o.style.cssText = `width:${t}px;height:${t}px;left:${e.clientX - r.left - t / 2}px;top:${e.clientY - r.top - t / 2}px`; if (getComputedStyle(b).position === 'static') b.style.position = 'relative'; b.append(cadre); setTimeout(() => cadre.remove(), 520);
  }, { passive: true });

  /* Les courbes et les barres se dessinent quand elles arrivent à l'écran, une seule fois par page ouverte. */
  const oeil = 'IntersectionObserver' in window ? new IntersectionObserver(l => { for (const x of l) if (x.isIntersecting) { x.target.classList.add('vu'); oeil.unobserve(x.target); } }, { rootMargin: '0px 0px -50px 0px' }) : null;
  function guetter() { if (!oeil || calme()) return; for (const e of document.querySelectorAll('#vue.anime>*')) { if (e.getBoundingClientRect().top > innerHeight) { e.classList.add('guet'); oeil.observe(e); } } }

  new MutationObserver(() => { glisser(); compteurs(); guetter(); }).observe(document.getElementById('vue'), { childList: true });
  addEventListener('resize', glisser);
  return { rideau, cercle, glisser };
})();
