"""Web app checks: manifest, icons, service worker, offline behaviour and what the cache may hold.

    npm run build
    python tests/pwa_check.py        # needs playwright + Brave; SBO_VENV_PY = python with the ops-server deps

Serves dist/ with tests/serve_local.py on a loopback port and exits non-zero on the first failed group.
"""
import io
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
ROOT = pathlib.Path(__file__).resolve().parents[1]
PORT = 8817
BASE = f'http://127.0.0.1:{PORT}'
BRAVE = os.environ.get('SBO_BRAVE', r'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe')
VENV_PY = os.environ.get('SBO_VENV_PY', r'D:/code/sciblueocean/.venv-operations/Scripts/python.exe')
failures = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))
    if not ok:
        failures.append(name)


def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return r.status, r.headers.get('Content-Type', ''), r.read()


server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        try:
            fetch('/experience/')
            break
        except Exception:
            time.sleep(0.5)

    # 1. manifest ---------------------------------------------------------------------------------------------------
    status, ctype, raw = fetch('/manifest-guest.webmanifest')
    m = json.loads(raw)
    check('manifest served as JSON', status == 200 and ('json' in ctype or 'manifest' in ctype), ctype)
    for key in ('id', 'name', 'short_name', 'start_url', 'scope', 'display', 'background_color', 'theme_color', 'icons', 'shortcuts', 'screenshots'):
        check(f'manifest has {key}', key in m)
    check('start_url inside scope', m['start_url'].startswith(m['scope']))
    check('standalone display', m['display'] == 'standalone')
    purposes = {i.get('purpose') for i in m['icons']}
    check('any + maskable icons', {'any', 'maskable'} <= purposes)
    sizes = {i['sizes'] for i in m['icons']}
    check('192 and 512 icons', {'192x192', '512x512'} <= sizes)
    try:
        from PIL import Image
    except ImportError:
        Image = None
    for entry in m['icons'] + m['screenshots'] + [i for s in m['shortcuts'] for i in s.get('icons', [])]:
        st, ct, data = fetch(entry['src'])
        ok = st == 200 and ct.startswith('image/')
        if ok and Image:
            ok = 'x'.join(map(str, Image.open(io.BytesIO(data)).size)) == entry['sizes']
        check(f"asset {entry['src']} exists and is {entry['sizes']}", ok)
    for shortcut in m['shortcuts']:
        check(f"shortcut {shortcut['url']} inside scope and reachable", shortcut['url'].startswith(m['scope']) and fetch(shortcut['url'].split('?')[0])[0] == 200)
    check('narrow and wide screenshots', {s['form_factor'] for s in m['screenshots']} == {'narrow', 'wide'})
    html = fetch('/experience/')[2].decode('utf-8')
    for needle in ('rel="manifest"', 'rel="apple-touch-icon"', 'viewport-fit=cover', 'apple-mobile-web-app-capable', 'name="theme-color"'):
        check(f'home head has {needle}', needle in html)

    # 2. service worker, offline, cache contents ------------------------------------------------------------------------
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=BRAVE, headless=True)
        context = browser.new_context(viewport={'width': 390, 'height': 844})
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(BASE + '/experience/', wait_until='networkidle')
        ready = page.evaluate("navigator.serviceWorker.ready.then(r => !!r.active)")
        check('service worker active', ready is True)
        page.reload(wait_until='networkidle')
        check('page controlled by the worker after reload', page.evaluate('!!navigator.serviceWorker.controller'))
        for path in ('/experience/stays/miague/', '/experience/search/', '/experience/payment/?reference=BO-SECRET1&email=guest%40example.com'):
            page.goto(BASE + path, wait_until='networkidle')
            page.wait_for_timeout(300)
        page.evaluate("fetch('/api/booking/health').then(r => r.json())")
        page.wait_for_timeout(500)
        keys = page.evaluate("""async () => { const out = {}; for (const n of await caches.keys()) { out[n] = (await (await caches.open(n)).keys()).map(r => new URL(r.url).pathname + new URL(r.url).search); } return out; }""")
        flat = [u for urls in keys.values() for u in urls]
        check('three versioned caches', sorted(keys) == ['bo-assets-v2', 'bo-img-v2', 'bo-pages-v2'], str(sorted(keys)))
        check('pages cached by path only (no booking reference or e-mail)', not any(('reference=' in u or 'email=' in u) for u in flat) and '/experience/payment/' in keys['bo-pages-v2'], str(keys['bo-pages-v2']))
        check('API answers are never cached', not any(u.startswith('/api/') for u in flat))
        check('offline page and shell precached', '/offline.html' in keys['bo-pages-v2'] and '/experience/' in keys['bo-pages-v2'])

        context.set_offline(True)
        page.goto(BASE + '/experience/stays/miague/', wait_until='domcontentloaded')
        check('visited page opens offline', 'Miague' in page.title() or page.locator('h1').count() > 0 and 'Miague' in page.locator('h1').first.inner_text())
        page.goto(BASE + '/experience/contact/', wait_until='domcontentloaded')
        check('unvisited page shows the offline page', 'Pas de connexion' in page.content())
        page.goto(BASE + '/experience/payment/?reference=BO-OTHER&email=other%40example.com', wait_until='domcontentloaded')
        check('query string does not break the offline fallback', page.locator('body').count() == 1 and len(page.content()) > 500)
        context.set_offline(False)
        page.goto(BASE + '/experience/', wait_until='networkidle')
        check('back online: live page again', 'Offline' not in page.title() and page.locator('.card').count() > 0)
        check('no script errors', not errors, str(errors))
        browser.close()
finally:
    server.terminate()
print('\nFAILED: ' + ', '.join(failures) if failures else '\nAll PWA checks passed')
sys.exit(1 if failures else 0)
