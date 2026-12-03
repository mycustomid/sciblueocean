"""Staff side of card payments, against tests/serve_local.py --fake-nokash (nothing leaves this machine).

    python tests/serve_local.py --port 8822 --fake-nokash
    python tests/card_staff_browser.py [http://127.0.0.1:8822]

Checks: a manager signs in, opens Payments, "Encaisser" offers the card option, a card payment can be created without a
phone number, the secure link is shown, and the payments table then lists it as "Carte bancaire" with a status button.
"""
import json
import sys
import urllib.request

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8822'
BRAVE = r'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'
info = json.load(urllib.request.urlopen(BASE + '/_fake/info', timeout=5))
problems = []


def check(ok, label):
    print(('PASS ' if ok else 'FAIL ') + label)
    if not ok:
        problems.append(label)


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=BRAVE, headless=True)
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(BASE + '/studio/', wait_until='networkidle')
    pg.fill('input[name=username]', info['staff_user'])
    pg.fill('input[name=password]', info['staff_password'])
    pg.click('form[data-account-login] button[type=submit]')
    pg.wait_for_url('**/studio/dashboard/**', timeout=10000)
    pg.goto(BASE + '/studio/payments/', wait_until='networkidle')
    pg.wait_for_timeout(800)
    pg.screenshot(path='previews/redesign-v2/staff-payments-before.png')
    opener = pg.locator('[data-action="nokash-payin"]').first
    check(opener.count() > 0, 'an Encaisser button exists on the payments page')
    opener.click()
    modal = pg.locator('dialog[open], .modal, [role=dialog]').first
    modal.wait_for(timeout=5000)
    select = modal.locator('select[name=payment_method]')
    check('I_CARD' in select.inner_html(), 'the operator list offers the card option')
    select.select_option('I_CARD')
    pg.wait_for_timeout(200)
    phone = modal.locator('input[name=phone]')
    phone_required = phone.evaluate('e => e.required && e.offsetParent !== null')
    check(not phone_required, 'the phone number is not required for a card payment')
    pg.screenshot(path='previews/redesign-v2/staff-card-modal.png')
    modal.locator('button[type=submit]').click()
    pg.wait_for_timeout(1500)
    link = modal.locator('input[readonly]')
    check(link.count() == 1 and link.input_value().startswith('https://checkout.nokash.example/'), 'the secure payment link is shown to the staff member')
    check(modal.locator('a[target=_blank][rel*=noopener]').count() == 1, 'the link can be opened in a new tab safely')
    check(modal.locator('[data-copy-link]').count() == 1, 'there is a copy button')
    pg.screenshot(path='previews/redesign-v2/staff-card-link.png')
    pg.wait_for_timeout(500)
    pg.goto(BASE + '/studio/payments/', wait_until='networkidle')
    pg.wait_for_timeout(800)
    row_text = pg.inner_text('table')
    check('Carte bancaire' in row_text, 'the payments table lists the payment as Carte bancaire')
    check('Vérifier 611' in row_text or 'Check 611' in row_text, 'a pending card payment can be checked from the table')
    pg.screenshot(path='previews/redesign-v2/staff-payments-after.png')
    check(not errors, 'no page errors: ' + '; '.join(errors)[:200])
    b.close()

print('\nAll staff card checks passed' if not problems else '\nFAILED: ' + ', '.join(problems))
sys.exit(1 if problems else 0)
