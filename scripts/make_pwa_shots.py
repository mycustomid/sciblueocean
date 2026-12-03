"""Install-dialog screenshots for the web app manifest (public/pwa/shots/*.png).

    npm run build
    python scripts/make_pwa_shots.py     # then npm run build again so the files reach dist/

Serves dist/ with tests/serve_local.py and photographs the real pages in Brave: 390x844 (narrow) and 1280x800 (wide).
"""
import datetime
import os
import pathlib
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'public' / 'pwa' / 'shots'
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8816
BRAVE = os.environ.get('SBO_BRAVE', r'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe')
VENV_PY = os.environ.get('SBO_VENV_PY', r'D:/code/sciblueocean/.venv-operations/Scripts/python.exe')
today = datetime.date.today()
A, B = (today + datetime.timedelta(days=12)).isoformat(), (today + datetime.timedelta(days=15)).isoformat()
SHOTS = [
    ('home-narrow', 390, 844, '/experience/'),
    ('search-narrow', 390, 844, f'/experience/search/?checkin={A}&checkout={B}&guests=2'),
    ('listing-narrow', 390, 844, '/experience/stays/miague/'),
    ('home-wide', 1280, 800, '/experience/'),
    ('listing-wide', 1280, 800, '/experience/stays/miague/'),
]

server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{PORT}/experience/', timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=BRAVE, headless=True)
        for name, w, h, path in SHOTS:
            page = browser.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1, has_touch=w < 700, is_mobile=w < 700)
            page.goto(f'http://127.0.0.1:{PORT}{path}', wait_until='networkidle')
            page.add_style_tag(content='#bo-toast,[aria-label="Installer l’application"]{display:none!important}')
            page.wait_for_timeout(1400)
            page.screenshot(path=str(OUT / f'{name}.png'))
            print(name, (OUT / f'{name}.png').stat().st_size // 1024, 'KB')
            page.close()
        browser.close()
finally:
    server.terminate()
