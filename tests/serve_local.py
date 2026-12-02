"""Local browser-test server (loopback only): serves dist/ and answers /api/* from the Python operations
server running in-process on a throw-away database. Nothing here touches production.

    python tests/serve_local.py --port 8800 [--enable ebene --enable amara] [--sample-reviews]

GET /api/booking/public/google-reviews is a stub here (the Python API has no such route; PHP serves the real one):
it answers {"configured": false} unless started with --sample-reviews, which returns four clearly marked SAMPLE
reviews (with "sample": true so the page shows its "Sample layout" ribbon) to preview the layout.
"""
import argparse
import importlib.util
import json
import mimetypes
import pathlib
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
args = parser.parse_args()

sys.path.insert(0, str(ROOT / 'operations-server'))
spec = importlib.util.spec_from_file_location('ops_local', ROOT / 'operations-server' / 'app.py')
ops = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ops
spec.loader.exec_module(ops)
work = pathlib.Path(tempfile.mkdtemp(prefix='sbo-local-'))
db = work / 'local.sqlite3'
app = ops.create_app(db, work / 'mfa.key')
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
        res = client.open(self.path, method=self.command, data=body, headers={'Content-Type': self.headers.get('Content-Type', 'application/json')})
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

    def do_GET(self):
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
