/* Registers the service worker and offers "install the app" on Android/desktop (native prompt)
   and on iPhone (instructions), in the language of the page. */
(() => {
  if ('serviceWorker' in navigator) { addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {})); }
  const lang = (document.documentElement.lang || 'fr').slice(0, 2) === 'en' ? 'en' : 'fr';
  const text = {
    fr: { install: 'Installer l’application', how: 'Sur iPhone : touchez Partager, puis « Sur l’écran d’accueil ».', close: 'Fermer' },
    en: { install: 'Install the app', how: 'On iPhone: tap Share, then “Add to Home Screen”.', close: 'Close' },
  }[lang];
  const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  if (standalone || navigator.webdriver || sessionStorage.getItem('bo-install-dismissed')) { return; }
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent) && !/crios|fxios/i.test(navigator.userAgent);
  let deferred = null;
  const bar = document.createElement('div');
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', text.install);
  bar.style.cssText = 'position:fixed;left:12px;right:12px;bottom:12px;z-index:60;display:none;gap:12px;align-items:center;justify-content:space-between;background:#102f46;color:#f4eee4;padding:12px 14px;border-radius:16px;box-shadow:0 10px 30px rgba(0,0,0,.25);font:600 15px/1.35 system-ui,sans-serif;max-width:560px;margin:0 auto';
  const label = document.createElement('span');
  const go = document.createElement('button');
  const x = document.createElement('button');
  go.type = x.type = 'button';
  go.style.cssText = 'border:0;border-radius:999px;background:#f4eee4;color:#102f46;padding:10px 16px;font:inherit;cursor:pointer;white-space:nowrap';
  x.style.cssText = 'border:0;background:none;color:inherit;font:inherit;font-size:20px;line-height:1;cursor:pointer;padding:4px 8px';
  x.textContent = '×'; x.setAttribute('aria-label', text.close);
  go.textContent = text.install;
  label.textContent = ios ? text.how : 'Blue Ocean';
  bar.append(label); if (!ios) { bar.append(go); } bar.append(x);
  const show = () => { if (!document.body.contains(bar)) { document.body.append(bar); } bar.style.display = 'flex'; };
  x.addEventListener('click', () => { bar.style.display = 'none'; sessionStorage.setItem('bo-install-dismissed', '1'); });
  go.addEventListener('click', async () => { if (!deferred) { return; } deferred.prompt(); await deferred.userChoice; deferred = null; bar.style.display = 'none'; });
  addEventListener('beforeinstallprompt', event => { event.preventDefault(); deferred = event; show(); });
  addEventListener('appinstalled', () => { bar.style.display = 'none'; });
  if (ios) { setTimeout(show, 4000); }
})();
