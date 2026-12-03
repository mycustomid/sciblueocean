"""Guest payment page with the card option (loopback only, in-process fake NOKASH, nothing leaves this machine).

    npm run build
    python tests/card_checkout_browser.py

Checks: both payment methods are offered when the gateway reports card_enabled, the card button opens the NOKASH page in a
new tab, the original tab shows the pending card panel and flips to "paid" after the status check, Mobile Money is still
there, English wording, and no horizontal overflow at 390 px.
"""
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
SHOTS = ROOT / 'previews' / 'redesign-v2'
PORT = 8818
BASE = f'http://127.0.0.1:{PORT}'
BRAVE = os.environ.get('SBO_BRAVE', r'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe')
VENV_PY = os.environ.get('SBO_VENV_PY', r'D:/code/sciblueocean/.venv-operations/Scripts/python.exe')
failures = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))
    if not ok:
        failures.append(name)


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.loads(r.read())


def run(lang, viewport, tag, shot):
    info = get('/_fake/info')
    prefix = '/experience/' + ('en/' if lang == 'en' else '')
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=BRAVE, headless=True)
        context = browser.new_context(viewport=viewport)
        context.route('https://checkout.nokash.example/**', lambda route: route.fulfill(status=200, content_type='text/html', body='<title>NOKASH secure payment</title><h1>NOKASH</h1>'))
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'checkout.nokash' not in m.text else None)
        page.goto(f"{BASE}{prefix}payment/?reference={info['reference']}&email={info['email']}", wait_until='networkidle')
        page.wait_for_selector('[data-mode="card"]')
        label = 'Carte bancaire' if lang == 'fr' else 'Bank card'
        check(f'{tag}: both methods offered', page.locator('[data-mode="momo"]').count() == 1 and page.locator('[data-mode="card"]').inner_text() == label)
        check(f'{tag}: Mobile Money form is the default', page.locator('[data-pay-phone]').count() == 1)
        page.click('[data-mode="card"]')
        check(f'{tag}: card panel without phone field', page.locator('[data-pay-card]').count() == 1 and page.locator('[data-pay-phone]').count() == 0)
        check(f'{tag}: card data stays on NOKASH (notice)', 'NOKASH' in page.locator('.bo-pay-panel').inner_text())
        page.click('[data-mode="momo"]')
        check(f'{tag}: switching back restores Mobile Money', page.locator('[data-pay-phone]').count() == 1)
        page.click('[data-mode="card"]')
        page.screenshot(path=str(SHOTS / f'payment-card-{shot}.png'))
        with context.expect_page() as popup:
            page.click('[data-pay-card]')
        tab = popup.value
        try:
            tab.wait_for_url('https://checkout.nokash.example/**', timeout=8000)
        except Exception:
            pass
        check(f'{tag}: NOKASH page opened in a new tab', tab.url.startswith('https://checkout.nokash.example/pay'), tab.url)
        page.wait_for_selector('[data-pay-open]')
        link = page.locator('[data-pay-open]')
        check(f'{tag}: pending panel keeps a link to the secure page', link.get_attribute('href').startswith('https://checkout.nokash.example/pay') and 'noopener' in link.get_attribute('rel'))
        check(f'{tag}: no overflow', page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'))
        page.screenshot(path=str(SHOTS / f'payment-card-pending-{shot}.png'))
        get('/_fake/status?value=SUCCESS')
        page.click('[data-pay-check]')
        page.wait_for_selector('.bo-pay-panel.is-paid', timeout=8000)
        check(f'{tag}: status check confirms the payment', 'tx_' in page.locator('.bo-pay-panel.is-paid').inner_text())
        check(f'{tag}: no page errors', not errors, str(errors))
        page.screenshot(path=str(SHOTS / f'payment-card-paid-{shot}.png'))
        browser.close()


server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(PORT), '--fake-nokash'], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        try:
            get('/_fake/info')
            break
        except Exception:
            time.sleep(0.5)
    run('fr', {'width': 1280, 'height': 900}, 'FR desktop', 'desktop')
    server.terminate()
    server.wait()
    server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(PORT), '--fake-nokash'], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            get('/_fake/info')
            break
        except Exception:
            time.sleep(0.5)
    run('en', {'width': 390, 'height': 844}, 'EN mobile', 'mobile')
finally:
    server.terminate()
print('\nFAILED: ' + ', '.join(failures) if failures else '\nAll card checkout checks passed')
sys.exit(1 if failures else 0)
