"""Local browser-test server (loopback only): serves dist/ and answers /api/* from the Python operations
server running in-process on a throw-away database. Nothing here touches production.

    python tests/serve_local.py --port 8800 [--enable ebene --enable amara] [--sample-reviews] [--fake-nokash]

GET /api/booking/public/google-reviews is a stub here (the Python API has no such route; PHP serves the real one):
it answers {"configured": false} unless started with --sample-reviews, which returns four clearly marked SAMPLE
reviews (with "sample": true so the page shows its "Sample layout" ribbon) to preview the layout.

--fake-nokash turns online payment on against an in-process fake gateway (Mobile Money and card, card switched on) and
seeds one confirmed booking: GET /_fake/info returns its reference and e-mail, GET /_fake/status?value=SUCCESS makes the
next status check answer SUCCESS (and lifts the 30 s polling cooldown). Nothing leaves this machine.
"""
import argparse
import datetime
import importlib.util
import json
import mimetypes
import os
import pathlib
import secrets
import sqlite3
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=8800)
parser.add_argument('--enable', action='append', default=[])
parser.add_argument('--sample-reviews', action='store_true', help='preview only: serve 4 SAMPLE Google reviews')
parser.add_argument('--fake-nokash', action='store_true', help='online payment against an in-process fake gateway')
args = parser.parse_args()

sys.path.insert(0, str(ROOT / 'operations-server'))
spec = importlib.util.spec_from_file_location('ops_local', ROOT / 'operations-server' / 'app.py')
ops = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ops
spec.loader.exec_module(ops)
work = pathlib.Path(tempfile.mkdtemp(prefix='sbo-local-'))
db = work / 'local.sqlite3'


class FakeGateway:
    def __init__(self):
        self.status = 'PENDING'
        self.orders = {}

    def __call__(self, method, path, payload=None, headers=None, query=None):
        if path.endswith('/api-payin-request/407'):
            txid = 'tx_' + secrets.token_hex(4)
            card = payload.get('payment_method') == 'I_CARD'
            self.orders[txid] = (payload['order_id'], payload['amount'], None if card else payload['user_data']['user_phone'])
            data = {'id': txid, 'status': 'PENDING', 'amount': payload['amount']}
            if card:
                data.update(order_id=payload['order_id'], payment_url='https://checkout.nokash.example/pay?t=' + txid)
            else:
                data.update(orderId=payload['order_id'], phone=payload['user_data']['user_phone'])
            return {'status': 'REQUEST_OK', 'message': 'ok', 'data': data}
        if path.endswith('/611/status-request'):
            order, amount, phone = self.orders[query['transaction_id']]
            data = {'id': query['transaction_id'], 'orderId': order, 'amount': amount, 'status': self.status, 'statusReason': None if self.status == 'SUCCESS' else 'reason'}
            if phone is not None:
                data['phone'] = phone
            return {'status': 'REQUEST_OK', 'message': 'ok', 'data': data}
        return {'status': 'REQUEST_OK', 'data': {}}


fake = None
if args.fake_nokash:
    os.environ.update(NOKASH_ENABLED='YES', NOKASH_I_SPACE_KEY='local_i_key', NOKASH_APP_SPACE_KEY='local_app_key', NOKASH_CARD_ENABLED='YES',
                      NOKASH_CALLBACK_URL='https://example.test/api/booking/nokash/callback')
    os.environ.pop('NOKASH_INTEGRATION_HEADER', None)
    fake = FakeGateway()
app = ops.create_app(db, work / 'mfa.key', nokash_transport=fake)
seeded = {}
if fake:
    a, b = datetime.date.today() + datetime.timedelta(days=20), datetime.date.today() + datetime.timedelta(days=22)
    with ops.db(db) as cx:
        booking = ops.core.create_booking(cx, {'guest': 'Local Guest', 'email': 'guest@example.invalid', 'phone': '670000000', 'checkin': a.isoformat(), 'checkout': b.isoformat(), 'guests': 1})
        cx.execute("UPDATE bookings SET status='confirmed', room_number='MIAGUE-01' WHERE id=?", (booking['id'],))
    staff_pw = secrets.token_urlsafe(18)  # throw-away account of this local database only
    ops.provision_user(db, 'qa_manager', staff_pw, 'manager')
    seeded = {'reference': booking['reference'], 'email': 'guest@example.invalid', 'staff_user': 'qa_manager', 'staff_password': staff_pw}
for code in args.enable:
    with sqlite3.connect(db) as cx:
        cx.execute('UPDATE properties SET enabled=1, units=5 WHERE code=?', (code.upper(),))
client = app.test_client()
mimetypes.add_type('application/manifest+json', '.webmanifest')


SAMPLE_REVIEWS = {
    'configured': True,
    'sample': True,
    'rating': 4.8,
    'count': 23,
    'maps_url': 'https://www.google.com/maps/search/?api=1&query=Bonapriso%2C%20Douala%2C%20Cameroun',
    'attribution': 'Reviews from Google',
    'reviews': [
        {'author': 'Sample reviewer 1', 'author_url': '', 'rating': 5, 'relative_time': '2 weeks ago', 'language': 'en',
         'text': 'SAMPLE TEXT, not a real review. This paragraph only shows how a long review is cut after four lines with a Show more link, so the layout can be judged before real Google reviews are connected. It keeps going on purpose to pass the fourth line.'},
        {'author': 'Sample reviewer 2', 'author_url': 'https://www.google.com/maps/contrib/0', 'rating': 4, 'relative_time': 'a month ago', 'language': 'en',
         'text': 'SAMPLE TEXT, not a real review. Short sample.'},
        {'author': 'Sample reviewer 3', 'author_url': '', 'rating': 5, 'relative_time': '3 months ago', 'language': 'fr',
         'text': 'TEXTE EXEMPLE, ce n’est pas un vrai avis. Cet exemple sert uniquement à voir la mise en page. Il est volontairement assez long pour dépasser quatre lignes sur une carte étroite et montrer le lien Afficher plus sous le texte, comme sur la maquette de référence.'},
        {'author': 'Sample reviewer 4', 'author_url': '', 'rating': 5, 'relative_time': '5 months ago', 'language': 'en',
         'text': 'SAMPLE TEXT, not a real review.'},
    ],
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def api(self):
        length = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(length) if length else None
        res = client.open(self.path, method=self.command, data=body, headers={'Content-Type': self.headers.get('Content-Type', 'application/json'), **{h: self.headers[h] for h in ('X-CSRF-Token',) if self.headers.get(h)}})
        self.send_response(res.status_code)
        for k, v in res.headers:
            if k.lower() not in ('connection', 'transfer-encoding', 'content-length'):
                self.send_header(k, v)
        data = res.get_data()
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self.api()

    def reviews_stub(self):
        body = json.dumps(SAMPLE_REVIEWS if args.sample_reviews else {'configured': False}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def fake_control(self):
        route, _, query = self.path.partition('?')
        if route == '/_fake/status' and fake:
            fake.status = dict(p.split('=', 1) for p in query.split('&') if '=' in p).get('value', 'PENDING')
            with sqlite3.connect(db) as cx:
                cx.execute('UPDATE payment_intents SET last_status_check_at=0')
        body = json.dumps(seeded).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith('/_fake/') and fake:
            return self.fake_control()
        if self.path.split('?')[0] == '/api/booking/public/google-reviews':
            return self.reviews_stub()
        if self.path.startswith('/api/'):
            return self.api()
        path = self.path.split('?')[0].split('#')[0]
        target = (DIST / path.lstrip('/')).resolve()
        if DIST.resolve() not in target.parents and target != DIST.resolve():
            self.send_error(403)
            return
        if target.is_dir():
            target = target / 'index.html'
        if not target.is_file():
            self.send_error(404)
            return
        data = target.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(str(target))[0] or 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


print('serving', DIST, 'on', args.port, 'db', db, flush=True)
ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()
