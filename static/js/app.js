
document.addEventListener("DOMContentLoaded", () => {
  const alerts = document.querySelectorAll(".alert");
  alerts.forEach(a => {
    setTimeout(() => { a.style.opacity = "0"; a.style.transition = "opacity .5s"; setTimeout(()=>a.remove(), 600); }, 4500);
  });
  document.querySelectorAll("[data-confirm]").forEach(btn => {
    btn.addEventListener("click", e => {
      if (!confirm(btn.dataset.confirm)) e.preventDefault();
    });
  });
  document.querySelectorAll("[data-search]").forEach(input => {
    input.addEventListener("input", () => {
      const term = input.value.toLowerCase();
      const target = document.querySelector(input.dataset.search);
      if (!target) return;
      target.querySelectorAll("tbody tr").forEach(row => {
        row.style.display = row.innerText.toLowerCase().includes(term) ? "" : "none";
      });
    });
  });
});


// Mobile/PWA enhancement: register a service worker when supported.
if ("serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/static/sw.js").catch(() => {}));
}
// Prevent accidental double-submit on mobile connections.
document.querySelectorAll("form").forEach(form => {
  form.addEventListener("submit", () => {
    const btn = form.querySelector('button[type="submit"]');
    if (!btn || btn.dataset.noLock === "1") return;
    setTimeout(() => { btn.disabled = true; btn.style.opacity = ".7"; }, 0);
  });
});


// VSMS near-real-time service notifications for web/PWA sessions.
(function(){
  if (!('fetch' in window)) return;
  if (!document.querySelector('.layout')) return; // only for signed-in pages
  let first = true;
  async function pollNotifications(){
    try{
      const r = await fetch('/api/notifications',{cache:'no-store'});
      if(!r.ok) return;
      const d = await r.json();
      const items = Array.isArray(d.items) ? d.items : [];
      if(!items.length) return;
      const latest = items[0];
      const key = 'vsms:last-update';
      const old = sessionStorage.getItem(key);
      const current = String(latest.updated_at || latest.id || '');
      sessionStorage.setItem(key,current);
      if(first || !old || old === current){ first=false; return; }
      first=false;
      const text = latest.customer ? `${latest.customer} · ${latest.service} · ${latest.status}` : `${latest.service} · ${latest.status}`;
      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification('VSMS Service Update',{body:text});
      }
      let toast=document.getElementById('vsmsLiveToast');
      if(!toast){
        toast=document.createElement('div'); toast.id='vsmsLiveToast';
        toast.style.cssText='position:fixed;right:18px;bottom:96px;z-index:10050;max-width:340px;background:var(--text);color:var(--bg);padding:14px 18px;border-radius:16px;box-shadow:var(--shadow-lg);font:600 13px var(--font-body);';
        document.body.appendChild(toast);
      }
      toast.textContent='⚡ VSMS Live Update — '+text;
      clearTimeout(window.__vsmsToastTimer); window.__vsmsToastTimer=setTimeout(()=>toast.remove(),4500);
    }catch(e){}
  }
  pollNotifications(); setInterval(pollNotifications,2000);
  if('Notification' in window && Notification.permission==='default'){
    const request=()=>Notification.requestPermission().catch(()=>{});
    document.addEventListener('click',request,{once:true});
  }
})();


/* =====================================================================
   VSMS luxury appearance: 5 themes + independent light / dark mode.
   Preference is stored in localStorage and applied before paint (see base.html).
   ===================================================================== */
(function(){
  const root = document.documentElement;
  const THEMES = {midnight:'#0b0b0f', ocean:'#07112a', emerald:'#051d17', royal:'#110b27', sunset:'#220e0a'};
  const metaColor = document.getElementById('vsmsThemeColor');
  const safeGet = k => { try { return localStorage.getItem(k); } catch(e) { return null; } };
  const safeSet = (k,v) => { try { localStorage.setItem(k,v); } catch(e) {} };

  function paint(){
    const theme = root.dataset.theme, mode = root.dataset.mode;
    document.querySelectorAll('[data-theme-choice]').forEach(b => b.classList.toggle('on', b.dataset.themeChoice === theme));
    document.querySelectorAll('[data-mode-choice]').forEach(b => b.classList.toggle('on', b.dataset.modeChoice === mode));
    if (metaColor) metaColor.setAttribute('content', mode === 'dark' ? '#0a0a0e' : (THEMES[theme] || '#0b0b0f'));
    document.dispatchEvent(new CustomEvent('vsms:themechange', {detail:{theme, mode}}));
  }
  function setTheme(t){ if(!THEMES[t]) t='midnight'; root.dataset.theme=t; safeSet('vsms:theme',t); paint(); }
  function setMode(m){ m = m==='dark' ? 'dark' : 'light'; root.dataset.mode=m; safeSet('vsms:mode',m); paint(); }

  document.querySelectorAll('[data-theme-choice]').forEach(b => b.addEventListener('click', () => setTheme(b.dataset.themeChoice)));
  document.querySelectorAll('[data-mode-choice]').forEach(b => b.addEventListener('click', () => setMode(b.dataset.modeChoice)));

  // Popovers: appearance + account menu
  const appearance = document.getElementById('appearance');
  const appBtn = document.getElementById('appearanceBtn');
  const menu = document.querySelector('.account-menu');
  const trigger = document.getElementById('accountTrigger');
  const dropdown = document.getElementById('accountDropdown');
  function closeAppearance(){ if(appearance){ appearance.classList.remove('open'); appBtn && appBtn.setAttribute('aria-expanded','false'); } }
  function closeAccount(){ if(menu){ menu.classList.remove('open'); trigger && trigger.setAttribute('aria-expanded','false'); dropdown && dropdown.setAttribute('aria-hidden','true'); } }
  if (appearance && appBtn) {
    appBtn.addEventListener('click', e => { e.stopPropagation(); closeAccount(); const o = appearance.classList.toggle('open'); appBtn.setAttribute('aria-expanded', o ? 'true':'false'); });
  }
  if (menu && trigger && dropdown) {
    trigger.addEventListener('click', e => { e.stopPropagation(); closeAppearance(); const o = menu.classList.toggle('open'); trigger.setAttribute('aria-expanded', o?'true':'false'); dropdown.setAttribute('aria-hidden', o?'false':'true'); });
  }
  document.addEventListener('click', e => {
    if (appearance && !appearance.contains(e.target)) closeAppearance();
    if (menu && !menu.contains(e.target)) closeAccount();
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeAppearance(); closeAccount(); closeNav(); } });

  // Mobile / tablet navigation drawer
  const scrim = document.getElementById('scrim');
  function openNav(){ document.body.classList.add('nav-open'); }
  function closeNav(){ document.body.classList.remove('nav-open'); }
  ['menuBtn','menuBtn2'].forEach(id => { const b = document.getElementById(id); if (b) b.addEventListener('click', e => { e.stopPropagation(); document.body.classList.contains('nav-open') ? closeNav() : openNav(); }); });
  if (scrim) scrim.addEventListener('click', closeNav);
  document.querySelectorAll('.sidebar .nav a').forEach(a => a.addEventListener('click', closeNav));

  paint();
})();


/* Count-up animation for KPI numbers: <div class="num" data-count="123" data-prefix="₹" data-decimals="2"> */
(function(){
  function run(el){
    const target = parseFloat(el.dataset.count); if (isNaN(target)) return;
    const dec = parseInt(el.dataset.decimals || '0', 10), prefix = el.dataset.prefix || '';
    const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    const fmt = v => prefix + v.toLocaleString('en-IN', {minimumFractionDigits:dec, maximumFractionDigits:dec});
    if (reduce || target === 0) { el.textContent = fmt(target); return; }
    const t0 = performance.now(), dur = 1100;
    (function tick(t){
      const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(target * e);
      if (p < 1) requestAnimationFrame(tick);
    })(t0);
  }
  document.addEventListener('DOMContentLoaded', () => document.querySelectorAll('[data-count]').forEach(run));
})();


/* Scroll-reveal for landing sections */
(function(){
  document.addEventListener('DOMContentLoaded', () => {
    const els = document.querySelectorAll('.reveal');
    if (!els.length) return;
    if (!('IntersectionObserver' in window)) { els.forEach(e => e.classList.add('in')); return; }
    const io = new IntersectionObserver(entries => entries.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } }), {threshold:.12});
    els.forEach(e => io.observe(e));
  });
})();


/* Cursor spotlight on cards (luxury hover glow) */
(function(){
  if (window.matchMedia && matchMedia('(hover: none)').matches) return;
  document.addEventListener('pointermove', e => {
    const c = e.target.closest && e.target.closest('.card, .lp-feature, .lp-step');
    if (!c) return;
    const r = c.getBoundingClientRect();
    c.style.setProperty('--mx', (e.clientX - r.left) + 'px');
    c.style.setProperty('--my', (e.clientY - r.top) + 'px');
  }, {passive:true});
})();
