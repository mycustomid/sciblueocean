"""PHP route GET /api/booking/public/google-reviews against a fake Google Places endpoint.

    python -m unittest tests.test_google_reviews_php        # python with the operations-server deps (Flask), PHP 8.3 (SBO_PHP)

Python only builds the disposable database (shared schema); PHP answers every request. The fake Google server
stands in for places.googleapis.com through GOOGLE_PLACES_BASE_URL, so nothing here reaches the network.
"""
import base64
import importlib.util
import itertools
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
PHP = os.environ.get('SBO_PHP', r'D:\code\.system_tools\php83\php.exe')
API_KEY = 'TEST-KEY-never-real-123'
SECRET_MARKERS = (API_KEY,)
VISITORS = itertools.count(1)
PLACE = {'miague': 'ChIJ-test-place-miague', 'ebene': 'ChIJ-test-place-ebene'}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def google_place(n=7):
    return {
        'rating': 4.76,
        'userRatingCount': 23,
        'googleMapsUri': 'https://maps.google.com/?cid=1234567890',
        'reviews': [
            {'name': f'places/x/reviews/{i}', 'relativePublishTimeDescription': f'{i} weeks ago', 'rating': 5 - (i % 2),
             'text': {'text': f'Translated review {i}', 'languageCode': 'en'},
             'originalText': {'text': f'Avis original {i}', 'languageCode': 'fr'},
             'authorAttribution': {'displayName': f'Reviewer {i}', 'uri': f'https://www.google.com/maps/contrib/{i}', 'photoUri': 'https://lh3.example/x'}}
            for i in range(1, n + 1)
        ] + [{'rating': 5, 'text': {'text': '', 'languageCode': 'en'}, 'authorAttribution': {'displayName': 'Silent star'}}],
    }


class FakeGoogle(BaseHTTPRequestHandler):
    calls = []
    mode = 'ok'

    def log_message(self, *args):
        pass

    def do_GET(self):
        FakeGoogle.calls.append({'path': self.path, 'key': self.headers.get('X-Goog-Api-Key'), 'mask': self.headers.get('X-Goog-FieldMask')})
        if FakeGoogle.mode == 'error':
            body, status = b'{"error":{"message":"quota"}}', 429
        elif FakeGoogle.mode == 'garbage':
            body, status = b'<html>not json</html>', 200
        else:
            body, status = json.dumps(google_place()).encode(), 200
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class GoogleReviewsPHP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        work = pathlib.Path(cls.tmp.name)
        sys.path.insert(0, str(ROOT / 'operations-server'))
        spec = importlib.util.spec_from_file_location('ops_reviews_test', ROOT / 'operations-server' / 'app.py')
        ops = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = ops
        spec.loader.exec_module(ops)
        cls.db = work / 'ops.sqlite3'
        ops.create_app(cls.db, work / 'mfa.key')
        cls.google_port, cls.php_port = free_port(), free_port()
        cls.google = ThreadingHTTPServer(('127.0.0.1', cls.google_port), FakeGoogle)
        threading.Thread(target=cls.google.serve_forever, daemon=True).start()
        cls.log = open(work / 'php.log', 'w')
        cls.php = subprocess.Popen([PHP, '-d', 'log_errors=1', '-S', f'127.0.0.1:{cls.php_port}', str(ROOT / 'tests' / 'php' / 'router.php')],
                                   stdout=cls.log, stderr=cls.log, cwd=ROOT)
        for _ in range(50):
            try:
                socket.create_connection(('127.0.0.1', cls.php_port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.php.terminate()
        cls.php.wait(timeout=10)
        cls.google.shutdown()
        cls.log.close()
        cls.tmp.cleanup()

    def setUp(self):
        FakeGoogle.calls.clear()
        FakeGoogle.mode = 'ok'
        self.cache = tempfile.mkdtemp(dir=self.tmp.name)
        self.config = {'OPERATIONS_DB_PATH': str(self.db), 'GOOGLE_PLACES_API_KEY': API_KEY, 'GOOGLE_PLACE_ID_MIAGUE': PLACE['miague'],
                       'GOOGLE_PLACE_ID_EBENE': PLACE['ebene'], 'GOOGLE_PLACES_BASE_URL': f'http://127.0.0.1:{self.google_port}/v1',
                       'GOOGLE_REVIEWS_CACHE_DIR': self.cache}
        self.ip = f'10.7.{next(VISITORS) // 250}.{next(VISITORS) % 250 + 1}'

    def get(self, query='?property=miague', method='GET', ip=None, **override):
        config = {**self.config, **override}
        headers = {'X-Sbo-Test-Config': base64.b64encode(json.dumps(config).encode()).decode(), 'X-Sbo-Test-Remote': ip or self.ip}
        request = urllib.request.Request(f'http://127.0.0.1:{self.php_port}/api/booking/public/google-reviews{query}', headers=headers, method=method,
                                         data=b'{}' if method == 'POST' else None)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.load(response), response.headers
        except urllib.error.HTTPError as error:
            return error.code, json.load(error), error.headers

    def test_missing_keys_answer_not_configured_without_calling_google(self):
        for override in ({'GOOGLE_PLACES_API_KEY': ''}, {'GOOGLE_PLACE_ID_MIAGUE': ''}, {'GOOGLE_PLACE_ID_MIAGUE': 'bad id/with slash'}):
            status, body, _ = self.get(**override)
            self.assertEqual((status, body), (200, {'configured': False}), override)
        status, body, _ = self.get('?property=amara')  # no Place ID configured for this residence
        self.assertEqual((status, body), (200, {'configured': False}))
        self.assertEqual(FakeGoogle.calls, [])

    def test_success_shape_and_google_request(self):
        status, body, headers = self.get()
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {'configured', 'rating', 'count', 'maps_url', 'reviews', 'attribution'})  # never a "sample" flag
        self.assertTrue(body['configured'])
        self.assertEqual((body['rating'], body['count'], body['maps_url'], body['attribution']), (4.8, 23, 'https://maps.google.com/?cid=1234567890', 'Reviews from Google'))
        self.assertEqual(len(body['reviews']), 5)  # Google sends 5 at most; empty-text reviews are dropped
        first = body['reviews'][0]
        self.assertEqual(set(first), {'author', 'author_url', 'rating', 'text', 'relative_time', 'language'})
        self.assertEqual((first['author'], first['text'], first['language'], first['relative_time']), ('Reviewer 1', 'Avis original 1', 'fr', '1 weeks ago'))
        self.assertTrue(all(r['author_url'].startswith('https://') for r in body['reviews']))
        self.assertEqual(len(FakeGoogle.calls), 1)
        call = FakeGoogle.calls[0]
        self.assertEqual(call['path'], f'/v1/places/{PLACE["miague"]}')
        self.assertEqual((call['key'], call['mask']), (API_KEY, 'rating,userRatingCount,reviews,googleMapsUri'))
        self.assertNotIn(API_KEY, json.dumps(body))
        self.assertNotIn(API_KEY, ''.join(f'{k}: {v}' for k, v in headers.items()))
        self.assertIn('json', headers['Content-Type'])

    def test_second_visitor_is_served_from_the_cache(self):
        first = self.get(ip='10.8.0.1')
        second = self.get(ip='10.8.0.2')
        self.assertEqual(first[:2], second[:2])
        self.assertEqual(len(FakeGoogle.calls), 1)
        other = self.get('?property=ebene', ip='10.8.0.3')  # another residence has its own Place ID and cache entry
        self.assertEqual(other[0], 200)
        self.assertEqual([c['path'] for c in FakeGoogle.calls], [f'/v1/places/{PLACE["miague"]}', f'/v1/places/{PLACE["ebene"]}'])

    def test_stale_data_is_served_when_google_fails_and_google_is_not_hammered(self):
        good = self.get(ip='10.9.0.1')
        FakeGoogle.mode = 'error'
        stale = self.get(ip='10.9.0.2', GOOGLE_REVIEWS_TTL='0', GOOGLE_REVIEWS_RETRY='300')  # cache expired, Google down
        self.assertEqual(stale[:2], good[:2])
        self.assertEqual(len(FakeGoogle.calls), 2)
        again = self.get(ip='10.9.0.3', GOOGLE_REVIEWS_TTL='0', GOOGLE_REVIEWS_RETRY='300')  # inside the retry pause
        self.assertEqual(again[:2], good[:2])
        self.assertEqual(len(FakeGoogle.calls), 2)
        FakeGoogle.mode = 'garbage'
        retried = self.get(ip='10.9.0.4', GOOGLE_REVIEWS_TTL='0', GOOGLE_REVIEWS_RETRY='0')  # pause over: asks again, still stale-on-error
        self.assertEqual(retried[:2], good[:2])
        self.assertEqual(len(FakeGoogle.calls), 3)
        FakeGoogle.mode = 'ok'
        recovered = self.get(ip='10.9.0.5', GOOGLE_REVIEWS_TTL='0', GOOGLE_REVIEWS_RETRY='0')
        self.assertEqual(recovered[0], 200)
        self.assertEqual(len(FakeGoogle.calls), 4)

    def test_google_down_and_nothing_cached_is_a_503_and_is_not_retried_at_once(self):
        FakeGoogle.mode = 'error'
        status, body, _ = self.get(ip='10.10.0.1')
        self.assertEqual((status, body), (503, {'error': 'Reviews unavailable'}))
        self.assertEqual(self.get(ip='10.10.0.2')[0], 503)
        self.assertEqual(len(FakeGoogle.calls), 1)

    def test_validation_methods_and_rate_limit(self):
        self.assertEqual(self.get('?property=nope')[:2], (400, {'error': 'Unknown property'}))
        self.assertEqual(self.get(method='POST')[:2], (405, {'error': 'Method not allowed'}))
        self.assertEqual(self.get('')[0], 200)  # property defaults to miague like the quote route
        limited = [self.get(ip='10.11.0.9')[0] for _ in range(32)]
        self.assertEqual(limited[:29].count(200), 29)
        self.assertEqual(limited[-1], 429)
        self.assertEqual(self.get(ip='10.11.0.10')[0], 200)  # another visitor is not affected


if __name__ == '__main__':
    unittest.main()
