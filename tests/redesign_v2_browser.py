"""Browser checks for the redesigned guest site (loopback only, throw-away database).

    npm run build
    python tests/redesign_v2_browser.py            # needs: playwright + Brave; SBO_VENV_PY = python with the ops-server deps

Starts tests/serve_local.py (dist + Python operations API), drives Brave at 1440x900 and 390x844, writes screenshots to
previews/redesign-v2/ and exits non-zero on the first failed expectation group.
"""
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
ROOT = pathlib.Path(__file__).resolve().parents[1]
SHOTS = ROOT / 'previews' / 'redesign-v2'
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8811
BASE = f'http://127.0.0.1:{PORT}'
BRAVE = os.environ.get('SBO_BRAVE', r'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe')
VENV_PY = os.environ.get('SBO_VENV_PY', r'D:/code/sciblueocean/.venv-operations/Scripts/python.exe')
sys.path.insert(0, str(ROOT))
ROUTES = re.findall(r"'([^']*)'", (ROOT / 'src' / 'routes.ts').read_text(encoding='utf-8').split('ROUTES = [')[1].split(']')[0])
PRICE = re.compile(r'\d[\d\s.,\u202f\u00a0]{1,10}\s?(?:FCFA|XAF)')
today = datetime.date.today()
A, B = (today + datetime.timedelta(days=12)).isoformat(), (today + datetime.timedelta(days=15)).isoformat()
MA, MB = (today + datetime.timedelta(days=20)).isoformat(), (today + datetime.timedelta(days=80)).isoformat()
failures = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))
    if not ok:
        failures.append(name)


def pick(page, a, b):
    for d in (a, b):
        for _ in range(4):
            if page.locator(f'.sp-panel [data-date="{d}"]').count():
                break
            page.click('.sp-panel .cal-nav[data-nav="1"]')
        page.click(f'.sp-panel [data-date="{d}"]')


server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(PORT), '--enable', 'ebene'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(BASE + '/api/booking/public/properties', timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=BRAVE)
        problems = []

        def watch(page):
            page.on('pageerror', lambda e: problems.append(f'pageerror {e}'))
            page.on('console', lambda m: problems.append(f'console {m.text}') if m.type == 'error' else None)
            page.on('response', lambda r: problems.append(f'HTTP {r.status} {r.url}') if r.status >= 400 and 'favicon.ico' not in r.url else None)

        # 1. every route, both languages: no static price, no overflow at 390, alt/size on images, metadata
        desk = browser.new_page(viewport={'width': 1440, 'height': 900})
        mob = browser.new_page(viewport={'width': 390, 'height': 844})
        watch(desk), watch(mob)
        prices, overflow, imgs, meta = [], [], [], []
        for lang in ('', 'en/'):
            for route in ROUTES:
                path = f'/experience/{lang}{route}'
                desk.goto(BASE + path, wait_until='networkidle')
                desk.wait_for_timeout(250)
                found = PRICE.findall(desk.inner_text('body'))
                if found:
                    prices.append((path, found))
                bad = desk.evaluate("[...document.images].filter(i=>!i.hasAttribute('alt')||!(i.getAttribute('width')&&i.getAttribute('height'))).map(i=>i.src)")
                if bad:
                    imgs.append((path, bad))
                m = desk.evaluate("({lang:document.documentElement.lang,canon:document.querySelector('link[rel=canonical]')?.href,alts:document.querySelectorAll('link[rel=alternate][hreflang]').length,title:document.title,desc:document.querySelector('meta[name=description]')?.content,h1:document.querySelectorAll('h1').length,ld:[...document.querySelectorAll('script[type=\"application/ld+json\"]')].map(s=>{try{JSON.parse(s.textContent);return 1}catch(e){return 0}})})")
                if not (m['lang'] == ('en' if lang else 'fr') and m['canon'] == f'https://sciblueocean.com{path}' and m['alts'] == 3 and m['title'] and m['desc'] and m['h1'] == 1 and all(m['ld'])):
                    meta.append((path, m))
                mob.goto(BASE + path, wait_until='networkidle')
                if mob.evaluate('document.documentElement.scrollWidth') > 390:
                    overflow.append(path)
        check(f'{len(ROUTES) * 2} routes: no price text without dates', not prices, str(prices[:3]))
        check('no horizontal scroll at 390px on any route', not overflow, str(overflow))
        check('every image has alt + width/height', not imgs, str(imgs[:2]))
        check('lang, canonical, 3 hreflang, title, description, one h1, valid JSON-LD on every route', not meta, str(meta[:2]))
        titles = desk.evaluate('1') and None
        check('no console errors / HTTP errors while crawling', not problems, str(problems[:4]))
        problems.clear()

        # 2. home: pill, calendar by keyboard, live price on cards, URL state
        desk.goto(BASE + '/experience/en/', wait_until='networkidle')
        check('LCP image is eager + high priority', desk.evaluate("(()=>{const i=document.querySelector('[data-card] img');return i.loading==='eager'&&i.getAttribute('fetchpriority')==='high'})()"))
        desk.click('[data-seg=when]')
        pick(desk, A, B)
        desk.wait_for_timeout(1200)
        desk.keyboard.press('Escape')
        price = desk.inner_text('[data-card][data-slug=miague] [data-price]')
        check('home card shows live total after dates', 'FCFA' in price and 'for 3 nights' in price, price)
        check('home: monthly card priced when residence open', 'FCFA' in desk.inner_text('[data-card][data-slug=ebene] [data-price]'), desk.inner_text('[data-card][data-slug=ebene] [data-price]'))
        check('home: closed residence shows coming soon', 'Coming soon' in desk.inner_text('[data-card][data-slug=amara] [data-price]'))
        check('dates kept in URL', f'checkin={A}' in desk.url)
        desk.screenshot(path=str(SHOTS / 'home-dates-desktop.png'))
        desk.click('[data-card][data-slug=miague] [data-heart]')
        check('save heart persists in localStorage', 'miague-studio' in desk.evaluate("localStorage.getItem('bo_saved_v2')"))
        dl = desk.evaluate('window.dataLayer.map(e=>e.event)')
        check('dataLayer events: view_item_list, add_to_wishlist', 'view_item_list' in dl and 'add_to_wishlist' in dl, str(dl))
        desk.reload(wait_until='networkidle')
        check('heart state restored after reload', desk.get_attribute('[data-card][data-slug=miague] [data-heart]', 'aria-pressed') == 'true')
        # keyboard calendar
        desk.goto(BASE + '/experience/en/', wait_until='networkidle')
        desk.click('[data-seg=when]')
        desk.focus('.sp-panel .cal-day:not([disabled])')
        desk.keyboard.press('ArrowRight'); desk.keyboard.press('ArrowDown'); desk.keyboard.press('Enter')
        check('calendar usable by keyboard (arrows + Enter)', desk.evaluate("document.querySelector('.sp-panel .cal-day[aria-pressed=true]')!==null"))
        desk.keyboard.press('Escape')
        check('Escape closes the search popover', desk.evaluate("document.querySelector('.sp-panel').hidden"))

        # 3. search with dates: map pills only with dates, filters modal
        desk.goto(BASE + '/experience/en/search/', wait_until='networkidle')
        check('map pins have no price before dates', not PRICE.findall(desk.inner_text('[data-map]')))
        desk.goto(BASE + f'/experience/en/search/?checkin={A}&checkout={B}&guests=2', wait_until='networkidle')
        desk.wait_for_timeout(1200)
        check('map price pill appears with dates', any('FCFA' in x.inner_text() for x in desk.query_selector_all('.map-pin')))
        desk.screenshot(path=str(SHOTS / 'search-dates-desktop.png'))
        desk.click('[data-open-filters]'); desk.wait_for_timeout(250)
        desk.screenshot(path=str(SHOTS / 'filters-desktop.png'))
        for _ in range(12):
            desk.keyboard.press('Tab')
        check('filters dialog traps focus', desk.evaluate("document.querySelector('[data-filters]').contains(document.activeElement)"))
        desk.check('input[name=f-type][value=monthly]')
        check('type filter hides nightly card', desk.evaluate("document.querySelector('[data-card][data-slug=miague]').hidden"))
        desk.keyboard.press('Escape')

        # 4. listing: gallery, amenities modal, quote, focus trap, share/save
        desk.goto(BASE + f'/experience/en/stays/miague/?checkin={A}&checkout={B}&guests=2', wait_until='networkidle')
        desk.wait_for_timeout(1000)
        check('booking card total + breakdown', 'FCFA' in desk.inner_text('[data-bk-price]') and 'Nightly breakdown' in desk.inner_text('[data-bk-lines]'))
        check('final wording is "confirmed by the team" (API says not final)', 'confirmed by the team' in desk.inner_text('[data-bk-lines]') and 'include all fees' not in desk.inner_text('body'))
        desk.screenshot(path=str(SHOTS / 'listing-dates-desktop.png'))
        desk.click('.mosaic .show-all'); desk.wait_for_timeout(300)
        for _ in range(8):
            desk.keyboard.press('Tab')
        check('gallery is a modal with focus trap', desk.evaluate("document.querySelector('[data-gallery]').open && document.querySelector('[data-gallery]').contains(document.activeElement)"))
        desk.screenshot(path=str(SHOTS / 'gallery-desktop.png'))
        desk.keyboard.press('Escape')
        check('Escape closes the gallery', not desk.evaluate("document.querySelector('[data-gallery]').open"))
        desk.goto(BASE + f'/experience/en/stays/ebene/?checkin={MA}&checkout={MB}&guests=2', wait_until='networkidle')
        desk.wait_for_timeout(1200)
        check('monthly listing (open) quotes per month', 'FCFA' in desk.inner_text('[data-bk-price]') and 'months' in desk.inner_text('[data-bk-lines]'), desk.inner_text('[data-bk-lines]'))
        n = desk.locator('[data-open-amenities]').count()
        check('"Show all N amenities" present with many amenities', n == 1)
        desk.click('[data-open-amenities]'); desk.wait_for_timeout(250)
        check('amenities modal lists all amenities', desk.locator('[data-amenities] li').count() >= 9)
        desk.screenshot(path=str(SHOTS / 'amenities-desktop.png'))
        desk.keyboard.press('Escape')
        desk.goto(BASE + '/experience/en/stays/amara/', wait_until='networkidle'); desk.wait_for_timeout(900)
        check('closed monthly listing -> coming soon + interest link', 'Coming soon' in desk.inner_text('[data-bk-price]') and '#interest' in desk.get_attribute('[data-bk-cta]', 'href'))
        check('reviews hidden while empty', desk.locator('.reviews').count() == 0)

        # 5. request to book: submit, reference, manage lookup, payment page
        desk.goto(BASE + f'/experience/en/booking/?property=miague&checkin={A}&checkout={B}&guests=2', wait_until='networkidle')
        desk.wait_for_timeout(900)
        desk.goto(BASE + '/experience/en/booking/?property=miague', wait_until='networkidle'); desk.wait_for_timeout(500)
        check('request page: no dates -> submit disabled, dates dialog offered', desk.is_disabled('[data-rq-submit]') and desk.evaluate("document.querySelector('dialog.sheet[open]')!==null"))
        desk.goto(BASE + f'/experience/en/booking/?property=miague&checkin={A}&checkout={B}&guests=2', wait_until='networkidle')
        desk.wait_for_timeout(900)
        check('request page summary shows price breakdown', 'FCFA' in desk.inner_text('[data-rq-lines]'))
        desk.fill('[name=guest]', 'Test Guest'); desk.fill('[name=email]', 'guest@example.com'); desk.fill('[name=phone]', '+237 600 000 000'); desk.check('[name=ack]')
        desk.screenshot(path=str(SHOTS / 'booking-desktop.png'), full_page=True)
        desk.click('[data-rq-submit]'); desk.wait_for_timeout(1500)
        done = desk.inner_text('[data-rq-done]')
        ref = re.search(r'BO-[A-Z0-9]+', done)
        check('request accepted with a reference', bool(ref), done[:120])
        desk.screenshot(path=str(SHOTS / 'booking-sent-desktop.png'))
        desk.click('[data-rq-done] a.btn-primary'); desk.wait_for_load_state('networkidle'); desk.wait_for_timeout(1200)
        check('manage page finds the request (existing flow)', ref and ref.group(0) in desk.inner_text('[data-form-result]'), desk.inner_text('[data-form-result]')[:100])
        desk.screenshot(path=str(SHOTS / 'manage-desktop.png'))
        desk.goto(BASE + f'/experience/en/payment/?reference={ref.group(0)}&email=guest%40example.com', wait_until='networkidle'); desk.wait_for_timeout(1200)
        check('payment page looks the request up', ref.group(0) in desk.inner_text('[data-form-result]'))
        desk.screenshot(path=str(SHOTS / 'payment-desktop.png'))

        # 6. monthly request (open residence)
        desk.goto(BASE + f'/experience/en/booking/monthly/?property=ebene&checkin={MA}&months=2&guests=2', wait_until='networkidle'); desk.wait_for_timeout(1200)
        check('monthly page quotes per month', 'months' in desk.inner_text('[data-monthly-quote]') and 'FCFA' in desk.inner_text('[data-monthly-quote]'), desk.inner_text('[data-monthly-quote]'))
        desk.fill('[name=guest]', 'Month Guest'); desk.fill('[name=email]', 'm@example.com'); desk.fill('[name=phone]', '+237600000001'); desk.check('[name=ack]')
        desk.screenshot(path=str(SHOTS / 'booking-monthly-desktop.png'), full_page=True)
        desk.click('[data-monthly-booking] button[type=submit]'); desk.wait_for_timeout(1500)
        check('monthly request accepted', 'BO-' in desk.inner_text('[data-form-result]'), desk.inner_text('[data-form-result]')[:100])
        desk.goto(BASE + '/experience/en/contact/', wait_until='networkidle')
        desk.fill('[data-contact] [name=guest]', 'Contact Guest'); desk.fill('[data-contact] [name=email]', 'c@example.com'); desk.fill('[data-contact] [name=message]', 'Hello team, a question please.')
        desk.click('[data-contact] button[type=submit]'); desk.wait_for_timeout(1200)
        check('contact form still stores the message', 'MSG-' in desk.inner_text('[data-form-result]'), desk.inner_text('[data-form-result]')[:80])
        desk.goto(BASE + '/experience/en/monthly/', wait_until='networkidle'); desk.wait_for_timeout(1000)
        desk.fill('[data-interest-form] [name=guest]', 'Interest Guest'); desk.fill('[data-interest-form] [name=email]', 'i@example.com')
        desk.click('[data-interest-form] button[type=submit]'); desk.wait_for_timeout(1200)
        check('monthly interest form still works', 'INT-' in desk.inner_text('[data-interest-form] [data-form-result]'), desk.inner_text('[data-interest-form] [data-form-result]')[:80])
        check('no console/HTTP errors in the flows', not problems, str(problems[:4]))
        problems.clear()

        # 7. PWA
        desk.goto(BASE + '/experience/en/app/', wait_until='networkidle'); desk.wait_for_timeout(1500)
        man = desk.evaluate("fetch(document.querySelector('link[rel=manifest]').href).then(r=>r.json())")
        sw = desk.evaluate('navigator.serviceWorker.getRegistrations().then(r=>r.map(x=>x.scope))')
        check('manifest + service worker + QR still present', man['scope'] == '/experience/' and bool(sw) and desk.locator('.qr-box svg').count() == 1, f'{man.get("scope")} {sw}')
        desk.screenshot(path=str(SHOTS / 'app-desktop.png'))

        # 8. screenshots desktop + mobile of the key pages
        for slug, path in [('home', '/experience/'), ('search', '/experience/search/'), ('listing', '/experience/stays/miague/'), ('listing-monthly', '/experience/stays/ebene/'), ('booking', f'/experience/booking/?property=miague&checkin={A}&checkout={B}&guests=2'), ('monthly', '/experience/monthly/'), ('manage', '/experience/manage/'), ('payment', '/experience/payment/'), ('faq', '/experience/faq/'), ('policies', '/experience/policies/'), ('contact', '/experience/contact/'), ('our-story', '/experience/our-story/'), ('journal', '/experience/journal/'), ('bonapriso', '/experience/bonapriso/'), ('signin', '/experience/signin/'), ('home-en', '/experience/en/')]:
            for kind, pg in (('desktop', desk), ('mobile', mob)):
                pg.goto(BASE + path, wait_until='networkidle'); pg.wait_for_timeout(500)
                pg.screenshot(path=str(SHOTS / f'{slug}-{kind}.png'), full_page=slug in ('faq', 'policies', 'our-story', 'journal', 'bonapriso', 'monthly'))
        # mobile: pill sheet, calendar, sticky bar
        mob.goto(BASE + '/experience/', wait_until='networkidle')
        mob.click('[data-seg=when]'); mob.wait_for_timeout(300)
        mob.screenshot(path=str(SHOTS / 'search-sheet-mobile.png'))
        pick(mob, A, B)
        mob.click('.sp-panel-foot button[type=submit]'); mob.wait_for_load_state('networkidle'); mob.wait_for_timeout(1500)
        check('mobile: pill sheet -> search page with dates + live price', 'FCFA' in mob.inner_text('[data-card][data-slug=miague] [data-price]'), mob.url)
        mob.screenshot(path=str(SHOTS / 'search-dates-mobile.png'))
        mob.goto(BASE + f'/experience/stays/miague/?checkin={A}&checkout={B}&guests=2', wait_until='networkidle'); mob.wait_for_timeout(1000)
        check('mobile listing: sticky bottom bar shows total + CTA', 'FCFA' in mob.inner_text('[data-mbar]') and mob.is_visible('[data-mb-cta]'))
        mob.screenshot(path=str(SHOTS / 'listing-dates-mobile.png'))
        check('no console/HTTP errors on screenshots', not problems, str(problems[:4]))
        browser.close()
finally:
    server.terminate()
print('\nFAILED: ' + ', '.join(failures) if failures else '\nALL CHECKS PASSED')
sys.exit(1 if failures else 0)
