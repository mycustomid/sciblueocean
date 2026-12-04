/* Registers the service worker and offers "install the app": the native prompt on Android and desktop, instructions on
   iPhone, in the language of the page. The offer waits for a second page view (or 30 s), sits above the mobile
   booking bar and, once dismissed, stays away for 14 days. */
(() => {
  const store = {
    get: (key) => { try { return localStorage.getItem(key); } catch { return null; } },
    set: (key, value) => { try { localStorage.setItem(key, value); } catch { /* private mode */ } },
  };
  if ('serviceWorker' in navigator) {
    addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).then((registration) => {
        document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { registration.update().catch(() => {}); } });
      }).catch(() => {});
    });
  }
  const lang = (document.documentElement.lang || 'fr').slice(0, 2) === 'en' ? 'en' : 'fr';
  const text = {
    fr: { install: 'Installer l’application', how: 'Sur iPhone : touchez Partager (⬆), puis « Sur l’écran d’accueil ».', title: 'Blue Ocean sur votre écran d’accueil', close: 'Fermer' },
    en: { install: 'Install the app', how: 'On iPhone: tap Share (⬆), then “Add to Home Screen”.', title: 'Blue Ocean on your home screen', close: 'Close' },
  }[lang];
  const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  const visits = Number(store.get('bo-visits') || 0) + 1;
  store.set('bo-visits', String(visits));
  const dismissed = Number(store.get('bo-install-dismissed') || 0);
  if (standalone || navigator.webdriver || store.get('bo-installed') === '1' || (dismissed && Date.now() - dismissed < 14 * 864e5)) { return; }
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent) && !/crios|fxios/i.test(navigator.userAgent);
  let deferred = null;
  const bar = document.createElement('div');
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', text.install);
  bar.style.cssText = 'position:fixed;left:12px;right:12px;z-index:60;display:none;gap:12px;align-items:center;justify-content:space-between;background:#102f46;color:#f4eee4;padding:12px 14px;border-radius:16px;box-shadow:0 10px 30px rgba(0,0,0,.25);font:600 15px/1.35 system-ui,sans-serif;max-width:560px;margin:0 auto';
  const label = document.createElement('span');
  const go = document.createElement('button');
  const x = document.createElement('button');
  go.type = x.type = 'button';
  go.style.cssText = 'border:0;border-radius:999px;background:#f4eee4;color:#102f46;padding:10px 16px;font:inherit;cursor:pointer;white-space:nowrap';
  x.style.cssText = 'border:0;background:none;color:inherit;font:inherit;font-size:20px;line-height:1;cursor:pointer;padding:4px 8px';
  x.textContent = '×'; x.setAttribute('aria-label', text.close);
  go.textContent = text.install;
  label.textContent = ios ? text.how : text.title;
  bar.append(label); if (!ios) { bar.append(go); } bar.append(x);
  const place = () => { bar.style.bottom = document.body.matches('.has-mbar, .has-tabs') && innerWidth < 1024 ? 'calc(84px + env(safe-area-inset-bottom))' : 'calc(12px + env(safe-area-inset-bottom))'; };
  const show = () => { if (!document.body.contains(bar)) { document.body.append(bar); } place(); bar.style.display = 'flex'; };
  const hide = () => { bar.style.display = 'none'; };
  x.addEventListener('click', () => { hide(); store.set('bo-install-dismissed', String(Date.now())); });
  go.addEventListener('click', async () => { if (!deferred) { return; } deferred.prompt(); const choice = await deferred.userChoice; deferred = null; hide(); if (choice && choice.outcome === 'dismissed') { store.set('bo-install-dismissed', String(Date.now())); } });
  const offer = () => { if (visits >= 2 || ios) { show(); } else { setTimeout(() => { if (deferred) { show(); } }, 30000); } };
  addEventListener('beforeinstallprompt', (event) => { event.preventDefault(); deferred = event; offer(); });
  addEventListener('appinstalled', () => { hide(); store.set('bo-installed', '1'); });
  if (ios) { setTimeout(() => { if (visits >= 2) { show(); } }, 4000); }
})();
