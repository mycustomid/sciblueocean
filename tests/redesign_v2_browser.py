"""Browser checks for the redesigned guest site (loopback only, throw-away database).

    npm run build
    python tests/redesign_v2_browser.py --listing  # only the listing calendar / location / reviews checks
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
SAMPLE_PORT = 8813  # second local server started with --sample-reviews (layout preview only)
BASE = f'http://127.0.0.1:{PORT}'
SAMPLE = f'http://127.0.0.1:{SAMPLE_PORT}'
THIRD_PARTY = re.compile(r'(^|\.)(google\.com|gstatic\.com|googleapis\.com|googleusercontent\.com)$')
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


def rect(page, selector):
    return page.evaluate("s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}}", selector)


def overlaps(a, b):
    return not (a['r'] <= b['l'] + 0.5 or b['r'] <= a['l'] + 0.5 or a['b'] <= b['t'] + 0.5 or b['b'] <= a['t'] + 0.5)


def to_day(page, root, date):
    for _ in range(8):
        if page.locator(f'{root} [data-date="{date}"]').count():
            return
        page.click(f'{root} .cal-nav[data-nav="1"]')


def listing_ux(browser, watch, problems):
    """Calendar vs sticky card at four desktop widths, Airbnb-style location block, Google reviews block."""
    path = '/experience/en/stays/miague/'
    # ---- 1. calendar never covered by the booking card
    for width in (1024, 1280, 1440, 1920):
        pg = browser.new_page(viewport={'width': width, 'height': 900})
        watch(pg)
        pg.goto(BASE + path, wait_until='networkidle')
        bad = []
        for target in ('#availability', '#location', 'footer', 'bottom'):
            pg.evaluate("t=>{if(t==='bottom')window.scrollTo(0,document.documentElement.scrollHeight);else document.querySelector(t).scrollIntoView({block:'start'})}", target)
            pg.wait_for_timeout(250)
            cal, card, main, nav, foot = (rect(pg, x) for x in ('[data-inline-cal] .cal', '.book-card', '.l-main', '[data-sections-nav]', 'footer'))
            if overlaps(cal, card):
                bad.append(f'{target}: calendar {cal} intersects card {card}')
            if card['l'] < main['r'] - 1:
                bad.append(f'{target}: card starts at {card["l"]} inside the content column (ends {main["r"]})')
            if cal['l'] < main['l'] - 1 or cal['r'] > main['r'] + 1:
                bad.append(f'{target}: calendar {cal["l"]:.0f}-{cal["r"]:.0f} leaves its column {main["l"]:.0f}-{main["r"]:.0f}')
            if target in ('footer', 'bottom') and card['b'] > foot['t'] + 1:
                bad.append(f'{target}: card bottom {card["b"]:.0f} runs into the footer at {foot["t"]:.0f}')
            if target in ('#availability', '#location') and card['t'] < nav['b'] - 1:
                bad.append(f'{target}: card top {card["t"]:.0f} hidden under the sticky nav (bottom {nav["b"]:.0f})')
        pg.evaluate("document.querySelector('#availability').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(300)
        stats = pg.evaluate("""()=>{const cal=document.querySelector('[data-inline-cal] .cal').getBoundingClientRect();
          const days=[...document.querySelectorAll('[data-inline-cal] .cal-day')];
          const clipped=days.filter(d=>{const r=d.getBoundingClientRect();return r.left<cal.left-0.5||r.right>cal.right+0.5||r.width<30||r.height<30}).length;
          const months=[...document.querySelectorAll('[data-inline-cal] .cal-month')].map(m=>Math.round(m.getBoundingClientRect().width));
          return {months, clipped, scroll: document.querySelector('[data-inline-cal] .cal-months').scrollWidth - document.querySelector('[data-inline-cal] .cal-months').clientWidth}}""")
        check(f'calendar vs card at {width}px: no overlap, no clipping, card stays in its column, footer not covered', not bad, '; '.join(bad[:3]))
        check(f'calendar at {width}px shows two months, each at least 252px wide, no clipped day', len(stats['months']) == 2 and min(stats['months']) >= 252 and stats['clipped'] == 0 and stats['scroll'] <= 0, str(stats))
        if width in (1024, 1440):
            pg.screenshot(path=str(SHOTS / f'listing-calendar-{width}.png'))
        pg.close()
    # one month when the column is too narrow (tablet without card, then phone)
    for width, expected in ((560, 1), (700, 2), (900, 2), (390, 1)):
        pg = browser.new_page(viewport={'width': width, 'height': 844})
        pg.goto(BASE + path, wait_until='networkidle')
        pg.evaluate("document.querySelector('#availability').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(300)
        n = pg.locator('[data-inline-cal] .cal-month').count()
        navs = pg.locator('[data-inline-cal] .cal-nav[data-nav]').count()
        check(f'calendar at {width}px: {expected} month(s) with previous/next arrows', n == expected and navs == 2, f'{n} months, {navs} arrows')
        if width == 390:
            check('mobile: no horizontal scroll on the listing', pg.evaluate('document.documentElement.scrollWidth') <= 390)
            pg.screenshot(path=str(SHOTS / 'listing-calendar-390.png'))
        pg.close()

    # ---- 2. dates picked in the calendar drive the card, title and quote; clear; keyboard
    pg = browser.new_page(viewport={'width': 1440, 'height': 900})
    watch(pg)
    pg.goto(BASE + path, wait_until='networkidle')
    pg.evaluate("document.querySelector('#availability').scrollIntoView({block:'start'})")
    check('calendar title before dates', pg.inner_text('[data-cal-title]') == 'Select check-in date')
    for d in (A, B):
        to_day(pg, '[data-inline-cal]', d)
        pg.click(f'[data-inline-cal] [data-date="{d}"]')
    pg.wait_for_timeout(1200)
    nights = (datetime.date.fromisoformat(B) - datetime.date.fromisoformat(A)).days
    check('title becomes "N nights in Douala" with the date range', pg.inner_text('[data-cal-title]') == f'{nights} nights in Douala' and '–' in pg.inner_text('[data-cal-sub]'), pg.inner_text('[data-cal-title]') + ' / ' + pg.inner_text('[data-cal-sub]'))
    check('card + live quote follow the calendar', 'FCFA' in pg.inner_text('[data-bk-price]') and pg.inner_text('[data-bf-v=checkin]') != 'Add date', pg.inner_text('[data-bk-price]'))
    check('check-in and check-out are dark dots with range shading between', pg.locator('[data-inline-cal] .cal-day[aria-pressed=true]').count() == 2 and pg.locator('[data-inline-cal] .cal-day.in-range').count() == nights - 1)
    check('past days are struck through', pg.evaluate("(()=>{const d=document.querySelector('[data-inline-cal] .cal-day:disabled');return !d||getComputedStyle(d).textDecorationLine==='line-through'})()"))
    pg.screenshot(path=str(SHOTS / 'listing-calendar-dates-1440.png'))
    pg.click('[data-inline-cal] [data-clear]')
    pg.wait_for_timeout(400)
    check('Clear dates resets title, card and price', pg.inner_text('[data-cal-title]') == 'Select check-in date' and pg.inner_text('[data-bk-price]') == 'Add dates for prices' and pg.locator('[data-inline-cal] .cal-day[aria-pressed=true]').count() == 0)
    pg.focus('[data-inline-cal] .cal-day[tabindex="0"]')
    pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowDown'); pg.keyboard.press('Enter')
    check('inline calendar keeps keyboard navigation', pg.locator('[data-inline-cal] .cal-day[aria-pressed=true]').count() == 1 and pg.inner_text('[data-cal-title]') == 'Select check-out date')
    pg.close()

    # ---- 3. location: nothing third-party before the visitor gets near, then a real Google map
    for width, height, tag in ((1440, 900, '1440'), (390, 844, '390')):
        pg = browser.new_page(viewport={'width': width, 'height': height})
        watch(pg)
        hosts = []
        pg.on('request', lambda r: hosts.append(r.url.split('/')[2]) if r.url.startswith('http') else None)
        pg.goto(BASE + path, wait_until='networkidle')
        pg.wait_for_timeout(300)
        check(f'[{tag}] no Google request and no iframe src before the visitor scrolls near the map', not [h for h in hosts if THIRD_PARTY.search(h)] and not pg.evaluate("document.querySelector('[data-map-embed] iframe').getAttribute('src')"), str(sorted(set(hosts))))
        pg.evaluate("document.querySelector('#location').scrollIntoView({block:'start'})")
        pg.wait_for_function("document.querySelector('[data-map-embed] iframe').getAttribute('src')", timeout=5000)
        info = pg.evaluate("""()=>{const f=document.querySelector('[data-map-embed] iframe'),box=document.querySelector('[data-map-embed]'),main=document.querySelector('.l-main').getBoundingClientRect();
          const r=f.getBoundingClientRect();return {src:f.getAttribute('src'),h:Math.round(r.height),w:Math.round(r.width),mainW:Math.round(main.width),title:f.title,loading:f.loading,ref:f.referrerPolicy,radius:getComputedStyle(box).borderRadius,
          h2:document.querySelector('#loc-h').textContent,sub:document.querySelector('.loc-sub').textContent,
          link:document.querySelector('.maps-link').href,pin:!!document.querySelector('.maps-link svg'),linkText:document.querySelector('.maps-link').textContent.trim()}}""")
        want_h = 480 if width >= 768 else 320
        check(f'[{tag}] map iframe: keyless Google embed, src set, {want_h}px tall, rounded 16px, accessible title', info['src'].startswith('https://www.google.com/maps/embed?pb=') and '0x106113002376c975' in info['src'] and info['h'] == want_h and info['radius'] == '16px' and info['title'] and info['loading'] == 'lazy' and info['ref'] == 'no-referrer-when-downgrade', str(info))
        if width >= 768:
            check('[1440] map spans the full content column', abs(info['w'] - info['mainW']) <= 2, str(info))
        check(f'[{tag}] heading, locality subtitle, Open in Google Maps link with pin', info['h2'] == "Where you’ll be" and info['sub'] == 'Bonapriso, Douala, Cameroon' and info['link'] == 'https://maps.app.goo.gl/L5MqQB1DoDzLbaDCA' and info['pin'] and info['linkText'] == 'Open in Google Maps', str(info))
        loaded = True
        try:
            pg.wait_for_selector('[data-map-embed].is-loaded', timeout=15000)
        except Exception:
            loaded = False
        print(('INFO ' if loaded else 'INFO NOT LOADED (offline?) ') + f'[{tag}] Google map frame load event')
        hosts_after = {h for h in hosts if THIRD_PARTY.search(h)}
        check(f'[{tag}] the only third-party hosts are Google (map frame)', all(THIRD_PARTY.search(h) or h.startswith('127.0.0.1') for h in hosts), str(sorted(set(hosts))))
        # text: two short sentences, rest behind "Show more"; precise address line kept while no public address exists
        details = pg.evaluate("""()=>{const d=document.querySelector('.showmore');const vis=document.querySelector('.loc-text > p').innerText;return {open:d.open,vis,n:(vis.match(/\\./g)||[]).length}}""")
        check(f'[{tag}] two short sentences visible, rest behind Show more', not details['open'] and details['n'] == 2 and 'Bonapriso' in details['vis'], str(details))
        pg.evaluate("window.scrollBy(0,-60)")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(SHOTS / f'listing-location-{tag}.png'))  # collapsed text, as a visitor first sees it
        pg.click('.showmore summary')
        more = pg.inner_text('.showmore')
        check(f'[{tag}] Show more reveals the city-centre line and the listed address', 'city centre' in more and 'Address: 2P84+79X, Douala' in more and 'Show less' in pg.inner_text('.showmore summary'), more)
        pg.close()
    pg = browser.new_page(viewport={'width': 1440, 'height': 900})
    pg.goto(BASE + '/experience/stays/miague/', wait_until='networkidle')
    check('French location heading and subtitle', pg.inner_text('#loc-h') == 'Où vous serez' and pg.inner_text('.loc-sub') == 'Bonapriso, Douala, Cameroun')
    pg.close()

    # ---- 4. sticky section nav
    pg = browser.new_page(viewport={'width': 1440, 'height': 900})
    watch(pg)
    pg.goto(BASE + path, wait_until='networkidle')
    check('section nav under the gallery: Photos, Amenities, Reviews, Location', pg.eval_on_selector_all('[data-sections-nav] li:not([hidden]) a', 'a=>a.map(x=>x.textContent)') == ['Photos', 'Amenities', 'Reviews', 'Location'])
    pg.evaluate("document.querySelector('#amenities').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(400)
    nav, hdr = rect(pg, '[data-sections-nav]'), rect(pg, '.hdr')
    check('nav sticks right under the header', pg.evaluate("document.querySelector('[data-sections-nav]').classList.contains('is-stuck')") and abs(nav['t'] - hdr['b']) <= 1.5, f'{nav} {hdr}')
    pg.click('[data-sections-nav] a[data-sec=location]')
    pg.wait_for_timeout(1500)
    nav, loc = rect(pg, '[data-sections-nav]'), rect(pg, '#loc-h')
    check('clicking Location lands below the sticky nav (heading visible)', loc['t'] >= nav['b'] - 1 and loc['b'] < 900, f'{nav} {loc}')
    pg.close()

    # ---- 5. reviews: saved Google listing copy without a live service, live data (sample stub) replaces it
    for lang, root, title, day in (('en', '/experience/en/', '1 Google review', '4 December 2026'), ('fr', '/experience/', '1 avis Google', '4 décembre 2026')):
        pg = browser.new_page(viewport={'width': 1440, 'height': 900})
        watch(pg)
        pg.goto(BASE + root + 'stays/miague/', wait_until='networkidle')
        pg.wait_for_timeout(300)
        check(f'[{lang}] saved review shown when {{configured:false}}: one real card, count, read date, no sample ribbon', pg.is_visible('#reviews') and pg.locator('.rv-card').count() == 1 and title in pg.inner_text('[data-rv-title]') and day in pg.inner_text('[data-rv-sub]') and 'Elodie Epee' in pg.inner_text('.rv-card') and pg.get_attribute('.rv-text', 'lang') == 'fr' and not pg.is_visible('[data-rv-ribbon]') and pg.get_attribute('[data-rv-all]', 'href') == 'https://maps.app.goo.gl/L5MqQB1DoDzLbaDCA', pg.inner_text('#reviews'))
        pg.goto(BASE + root + 'stays/amara/', wait_until='networkidle')
        pg.wait_for_timeout(300)
        check(f'[{lang}] residence without reviews keeps block, rating line and nav entry hidden', not pg.is_visible('#reviews') and pg.locator('[data-rate]:visible').count() == 0 and pg.locator('[data-nav-reviews]:visible').count() == 0)
        pg.close()
    sample_page = None
    for width, height, tag in ((1440, 900, '1440'), (390, 844, '390')):
        pg = browser.new_page(viewport={'width': width, 'height': height})
        watch(pg)
        pg.goto(SAMPLE + path, wait_until='networkidle')
        pg.wait_for_timeout(400)
        check(f'[{tag}] reviews visible with sample data: rating, count, 4 cards', pg.is_visible('#reviews') and pg.locator('.rv-card').count() == 4 and '4.8' in pg.inner_text('[data-rv-title]') and '23 Google reviews' in pg.inner_text('[data-rv-title]'), pg.inner_text('[data-rv-title]'))
        check(f'[{tag}] sample ribbon shown only because the response says sample:true', pg.is_visible('[data-rv-ribbon]') and 'Sample layout: real Google reviews will appear here' in pg.inner_text('[data-rv-ribbon]'))
        check(f'[{tag}] attribution, wording does not claim "all reviews", link to Google', 'Reviews from Google' in pg.inner_text('[data-rv-attr]') and 'Not every review is shown' in pg.inner_text('[data-rv-sub]') and 'google.com' in pg.get_attribute('[data-rv-all]', 'href') and pg.inner_text('[data-rv-all]') == 'Show all reviews on Google')
        check(f'[{tag}] compact rating under the title', '4.8' in pg.inner_text('.l-title [data-rate]') and '23 reviews' in pg.inner_text('.l-title [data-rate]'))
        cards = pg.evaluate("[...document.querySelectorAll('.rv-card')].map(c=>{const r=c.getBoundingClientRect();return {l:Math.round(r.left),t:Math.round(r.top)}})")
        two_cols = cards[0]['t'] == cards[1]['t'] and cards[1]['l'] > cards[0]['l']
        check(f'[{tag}] {"two-column" if width >= 768 else "single-column"} review grid', two_cols == (width >= 768), str(cards))
        pg.evaluate("document.querySelector('#reviews').scrollIntoView({block:'start'})")
        pg.evaluate("window.scrollBy(0,-120)")
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(SHOTS / f'listing-reviews-{tag}.png'))  # clamped text, as a visitor first sees it
        long_card = pg.locator('.rv-card').nth(0)
        check(f'[{tag}] long review is clamped with Show more; short one has none', long_card.locator('.rv-more').is_visible() and not pg.locator('.rv-card').nth(1).locator('.rv-more').is_visible())
        long_card.locator('.rv-more').click()
        check(f'[{tag}] Show more expands the review', long_card.locator('.rv-more').get_attribute('aria-expanded') == 'true' and long_card.locator('.rv-more').inner_text() == 'Show less')
        check(f'[{tag}] author profile link only when given, safe target', pg.locator('.rv-card a.rv-name').count() == 1 and pg.get_attribute('.rv-card a.rv-name', 'rel') == 'noopener noreferrer')
        if width >= 768:
            pg.evaluate("document.querySelector('#location').scrollIntoView({block:'start'})")
            pg.wait_for_timeout(300)
            check('[1440] sticky nav now lists Reviews and shows the rating', pg.eval_on_selector_all('[data-sections-nav] li:not([hidden]) a', 'a=>a.map(x=>x.textContent)') == ['Photos', 'Amenities', 'Reviews', 'Location'] and pg.is_visible('.l-nav-rate'))
        if width == 390:
            check('[390] no horizontal scroll with reviews visible', pg.evaluate('document.documentElement.scrollWidth') <= 390)
        pg.close()
    pg = browser.new_page(viewport={'width': 1440, 'height': 900})
    pg.goto(SAMPLE + '/experience/stays/miague/', wait_until='networkidle')
    pg.wait_for_timeout(400)
    check('French reviews header and ribbon', '4,8' in pg.inner_text('[data-rv-title]') and '23 avis Google' in pg.inner_text('[data-rv-title]') and 'Maquette' in pg.inner_text('[data-rv-ribbon]') and 'Avis provenant de Google' in pg.inner_text('[data-rv-attr]'), pg.inner_text('[data-rv-title]'))
    pg.close()
    shipped = [f.name for f in (ROOT / 'dist').rglob('*') if f.is_file() and f.suffix in ('.js', '.html') and b'Sample reviewer' in f.read_bytes()]
    check('no sample review text anywhere in the production build (the ribbon needs sample:true from the local stub)', not shipped, str(shipped))


server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(PORT), '--enable', 'ebene'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
sample_server = subprocess.Popen([VENV_PY, str(ROOT / 'tests' / 'serve_local.py'), '--port', str(SAMPLE_PORT), '--enable', 'ebene', '--sample-reviews'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
try:
    for url in (BASE, SAMPLE):
        for _ in range(60):
            try:
                urllib.request.urlopen(url + '/api/booking/public/properties', timeout=1)
                break
            except Exception:
                time.sleep(0.5)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=BRAVE)
        problems = []
        quick = '--listing' in sys.argv  # only the calendar / location / reviews checks (about a minute)

        def watch(page):
            page.on('pageerror', lambda e: problems.append(f'pageerror {e}'))
            page.on('console', lambda m: problems.append(f'console {m.text}') if m.type == 'error' and not THIRD_PARTY.search((m.location.get('url') or '').split('/')[2] if (m.location.get('url') or '').startswith('http') else '') else None)
            page.on('response', lambda r: problems.append(f'HTTP {r.status} {r.url}') if r.status >= 400 and 'favicon.ico' not in r.url and not THIRD_PARTY.search(r.url.split('/')[2]) else None)

        if quick:
            def watch_quick(page):
                page.on('pageerror', lambda e: problems.append(f'pageerror {e}'))
            listing_ux(browser, watch_quick, problems)
            check('no page errors', not problems, str(problems[:3]))
            browser.close()
            print(('\nFAILED: ' + ', '.join(failures)) if failures else '\nLISTING CHECKS PASSED')
            sys.exit(1 if failures else 0)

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
        check('reviews hidden while the service has no data', not desk.is_visible('#reviews'))

        # 4b. listing UX: calendar vs card, location, reviews
        listing_ux(browser, watch, problems)
        check('no console/HTTP errors in the listing UX checks (Google frame noise excluded)', not problems, str(problems[:4]))
        problems.clear()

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
        # home editorial sections and the journal
        pg = browser.new_page(viewport={'width': 1280, 'height': 900}); watch(pg)
        pg.goto(BASE + '/experience/en/', wait_until='networkidle')
        check('home: spotlight, strip, area, review, long stays, steps, journal, FAQ and closing are present', all(pg.locator(s).count() == 1 for s in ('.hx-spot', '.hx-strip', '.hx-area', '.hx-quote', '.hx-long', '.hx-how', '.hx-journal', '.hx-faq', '.hx-end')) and pg.locator('.hx-posts a').count() == 5 and pg.locator('.hx-faq details').count() == 5)
        check('home: the quoted review is the saved Google review with its read date', 'Elodie Epee' in pg.inner_text('.hx-quote') and '4 December 2026' in pg.inner_text('.hx-quote'))
        pg.goto(BASE + '/experience/en/journal/', wait_until='networkidle')
        total = pg.locator('[data-jr] li:visible').count()
        pg.click('[data-topic=sante]')
        check('journal: 8 articles, topic chip filters them', total == 8 and pg.locator('[data-jr] li:visible').count() == 1, f'{total}')
        hrefs = [r for r in ROUTES if r.startswith('journal/') and r != 'journal/']
        bad = []
        for r in hrefs:
            for root in ('/experience/', '/experience/en/'):
                resp = pg.goto(BASE + root + r, wait_until='networkidle')
                if resp.status != 200 or pg.locator('.ar h1').count() != 1 or pg.evaluate('document.documentElement.scrollWidth - innerWidth') > 0: bad.append(root + r)
        check(f'journal: {len(hrefs) * 2} article pages load with a heading', len(hrefs) == 8 and not bad, str(bad))
        pg.set_viewport_size({'width': 360, 'height': 780})
        over = []
        for path in ['/experience/', '/experience/journal/'] + ['/experience/' + r for r in hrefs]:
            pg.goto(BASE + path, wait_until='networkidle')
            if pg.evaluate('document.documentElement.scrollWidth - innerWidth') > 0: over.append(path)
        check('home and journal: no horizontal scroll at 360 px', not over, str(over))
        pg.close()

        # icon navigation and booking journey
        pg = browser.new_page(viewport={'width': 1280, 'height': 900}); watch(pg)
        pg.goto(BASE + '/experience/', wait_until='networkidle')
        check('home desktop: 4 icon tabs, every category has an icon, no phone tab bar', pg.locator('.hdr-tabs a .icon').count() == 4 and pg.is_visible('.hdr-tabs') and pg.locator('.cats .chip .icon').count() == pg.locator('.cats .chip').count() and not pg.is_visible('.tabbar'))
        pg.evaluate('scrollTo({top: 400, behavior: "instant"})'); pg.wait_for_timeout(300)
        check('home desktop: header tabs leave once the pill is docked', float(pg.evaluate("getComputedStyle(document.querySelector('.hdr-tabs')).opacity")) <= 0.01 or pg.evaluate("getComputedStyle(document.querySelector('.hdr-tabs')).visibility") == 'hidden')
        pg.close()
        pg = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); watch(pg)
        pg.goto(BASE + '/experience/', wait_until='networkidle')
        check('phone: tab bar with 5 destinations', pg.is_visible('.tabbar') and pg.locator('.tabbar a .icon').count() == 5)
        pg.goto(BASE + '/experience/?saved=1', wait_until='networkidle')
        check('phone: favourites tab opens the saved filter', pg.get_attribute('[data-chip=saved]', 'aria-pressed') == 'true' and pg.get_attribute('[data-tab=saved]', 'aria-current') == 'page')
        hidden = []
        for path in ('/experience/stays/miague/', f'/experience/booking/?property=miague&checkin={A}&checkout={B}&guests=2', '/experience/booking/monthly/'):
            pg.goto(BASE + path, wait_until='networkidle')
            hidden.append(pg.locator('.tabbar').count())
        check('phone: no tab bar on the listing and booking pages', hidden == [0, 0, 0], str(hidden))
        steps = []
        for path in (f'/experience/booking/?property=miague&checkin={A}&checkout={B}&guests=2', '/experience/manage/', '/experience/payment/'):
            pg.goto(BASE + path, wait_until='networkidle')
            steps.append(pg.inner_text('[data-journey] [aria-current=step]').strip())
        check('booking journey marks request, confirmation, payment', steps == ['Demande', 'Confirmation', 'Paiement'], str(steps))
        pg.goto(BASE + '/experience/booking/monthly/?property=amara', wait_until='networkidle'); pg.wait_for_timeout(600)
        names = pg.inner_text('[data-mo-name]')
        chosen = pg.eval_on_selector('[data-monthly-booking] [name=property]', 'e => e.options[e.selectedIndex].text')
        check('monthly summary names the residence chosen in the form', chosen in names, f'{chosen} / {names}')
        pg.close()

        # 9. scroll regression: the home header used to change height at scrollY = 24, which pushed the scroll position back
        #    and made the page impossible to scroll past the top (collapse / expand loop). Wheel in 8 px steps must be monotonic,
        #    the header height must stay constant, and the pill must be docked after 52 px.
        for label, path in (('home', '/experience/'), ('search', '/experience/search/'), ('listing', '/experience/stays/miague/')):
            desk.goto(BASE + path, wait_until='networkidle'); desk.wait_for_timeout(400)
            desk.evaluate('window.scrollTo({top: 0, behavior: "instant"})'); desk.wait_for_timeout(150)
            ys, hs = [], set()
            for _ in range(40):
                desk.mouse.wheel(0, 8); desk.wait_for_timeout(45)
                ys.append(desk.evaluate('Math.round(scrollY)')); hs.add(desk.evaluate('Math.round(document.querySelector(".hdr").getBoundingClientRect().height)'))
            check(f'scroll [{label}]: wheel steps are monotonic (no snap-back)', all(b > a for a, b in zip(ys, ys[1:])) and ys[-1] >= 240, str(ys[:12]))
            check(f'scroll [{label}]: header height constant while scrolling', len(hs) == 1, str(hs))
        desk.goto(BASE + '/experience/', wait_until='networkidle'); desk.wait_for_timeout(400)
        desk.evaluate('window.scrollTo({top: 60, behavior: "instant"})'); desk.wait_for_timeout(200)
        check('home pill is docked (p = 1) after 52 px', desk.evaluate('getComputedStyle(document.querySelector(".hdr")).getPropertyValue("--p").trim()') == '1.0000')
        check('no console/HTTP errors during the scroll checks', not problems, str(problems[:4]))
        browser.close()
finally:
    server.terminate()
    sample_server.terminate()
print('\nFAILED: ' + ', '.join(failures) if failures else '\nALL CHECKS PASSED')
sys.exit(1 if failures else 0)
