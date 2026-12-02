"""Runs the existing HTTP tests against the PHP backend: python -m tests.php_parity

Python still builds each disposable database (the schema is shared); every web
request is answered by PHP. A local fake stands in for NOKASH.
"""
import base64
import json
import os
import pathlib
import secrets
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.parse
from http.cookies import SimpleCookie
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
PHP = os.environ.get('SBO_PHP', r'D:\code\.system_tools\php83\php.exe')
MODULES = ['test_staff_admin', 'test_monthly_booking', 'test_property_catalog', 'test_operations_auth',
           'test_inventory_availability', 'test_role_regressions', 'test_reservation_discount',
           'test_proforma_subtotal', 'test_nokash_operations']
APPS = {}
# These describe the old Flask process, not the hosted site; live checks cover them instead.
NOT_FOR_PHP = {
    'test_dot_segment_urls_cannot_bypass_staff_page_guard',      # pages are static files on the web host
    'test_direct_personal_password_login_and_demo_login_disabled',  # ends on a Flask-served page
    'test_cookie_session_logout_and_csrf_origin_host_controls',   # includes the loopback-only Host check
    'test_ip_ban_is_permanent_across_time_and_restart_until_local_unblock',  # mocks the Python clock
}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class Gateway(BaseHTTPRequestHandler):
    """Passes PHP's gateway calls to the Python fake used by the test."""
    def log_message(self, *args):
        pass

    def handle_any(self):
        url = urllib.parse.urlsplit(self.path)
        _, token, rest = url.path.split('/', 2)
        app = APPS[token]
        length = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(length)
        payload = json.loads(raw) if raw else None
        query = dict(urllib.parse.parse_qsl(url.query)) or None
        skip = {'host', 'content-type', 'accept', 'user-agent', 'content-length', 'expect'}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in skip} or None
        transport = app.config.get('NOKASH_TRANSPORT')
        try:
            if transport is None:
                raise RuntimeError('no gateway configured for this test')
            status, answer = 200, transport(self.command, '/' + rest, payload=payload, headers=headers, query=query)
        except Exception as exc:  # the fake decides how the provider fails
            moved = getattr(exc, 'money_may_have_moved', True)
            status = 500 if moved else 401
            answer = {'status': getattr(exc, 'nokash_status', ''), 'message': str(exc)}
        body = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = handle_any


class Cookie:
    def __init__(self, value):
        self.value = value


class Response:
    def __init__(self, status, headers, body):
        self.status_code, self.data = status, body
        self.headers = headers

    def get_json(self, silent=False):
        try:
            return json.loads(self.data)
        except ValueError:
            return None

    def get_data(self, as_text=False):
        return self.data.decode('utf-8', 'replace') if as_text else self.data


class Client:
    def __init__(self, app):
        self.app, self.jar = app, {}

    def get_cookie(self, name):
        return Cookie(self.jar[name]) if name in self.jar else None

    def set_cookie(self, name, value, **_):
        self.jar[name] = value

    def open(self, path, method='GET', json=None, data=None, headers=None, environ_overrides=None, content_type=None):
        sent = {str(k): str(v) for k, v in dict(headers or {}).items()}
        body = data
        if json is not None:
            body = JSON.dumps(json).encode()
            sent.setdefault('Content-Type', 'application/json')
        elif isinstance(data, str):
            body = data.encode()
        if content_type:
            sent['Content-Type'] = content_type
        # The previous service compared Origin with the host the test client used.
        if sent.get('Origin') in ('http://localhost', 'http://127.0.0.1'):
            sent['Origin'] = 'http://localhost'
        sent.setdefault('Host', 'localhost')
        if self.jar:
            sent['Cookie'] = '; '.join(f'{k}={v}' for k, v in self.jar.items())
        env = {k: v for k, v in os.environ.items() if k.startswith(('NOKASH_', 'PROXY_'))}
        env.update(OPERATIONS_DB_PATH=str(self.app.path),
                   NOKASH_BASE_URL=f'http://127.0.0.1:{GATEWAY_PORT}/{self.app.token}')
        sent['X-Sbo-Test-Config'] = base64.b64encode(JSON.dumps(env).encode()).decode()
        remote = (environ_overrides or {}).get('REMOTE_ADDR')
        # Stand-in for the old forwarder test: the web host now sees the visitor itself.
        if sent.get('X-SBO-Proxy-Key') and sent['X-SBO-Proxy-Key'] == env.get('PROXY_SHARED_KEY'):
            remote = sent.get('X-SBO-Client-IP')
        if remote:
            sent['X-Sbo-Test-Remote'] = remote
        # A fake provider may call back while PHP is still waiting on it; `php -S` serves one request at a time.
        nested = threading.current_thread() is not threading.main_thread()
        connection = HTTPConnection('127.0.0.1', SECOND_PORT if nested else PHP_PORT, timeout=60)
        connection.request(method, urllib.parse.quote(path, safe='/?&=%:+@.-_~'), body=body, headers=sent)
        raw = connection.getresponse()
        content = raw.read()
        for line in raw.headers.get_all('Set-Cookie') or []:
            parsed = SimpleCookie()
            parsed.load(line)
            for name, morsel in parsed.items():
                if morsel.value and morsel.value != 'deleted':
                    self.jar[name] = morsel.value
                else:
                    self.jar.pop(name, None)
        connection.close()
        return Response(raw.status, raw.headers, content)

    def get(self, path, **kwargs):
        return self.open(path, 'GET', **kwargs)

    def post(self, path, **kwargs):
        return self.open(path, 'POST', **kwargs)


JSON = json


class App:
    def __init__(self, path, transport):
        self.path, self.token = pathlib.Path(path).resolve(), secrets.token_hex(8)
        self.config = {'NOKASH_TRANSPORT': transport}
        self.testing = True
        APPS[self.token] = self

    def test_client(self):
        return Client(self)


def swap(module):
    """Keep the Python initialiser for the schema, answer requests with PHP."""
    original = module.create_app

    def create_app(database=None, key_path=None, nokash_transport=None):
        original(database, key_path, nokash_transport)
        return App(database, nokash_transport)

    module.create_app = create_app


GATEWAY_PORT, PHP_PORT, SECOND_PORT = free_port(), free_port(), free_port()

if __name__ == '__main__':
    gateway = ThreadingHTTPServer(('127.0.0.1', GATEWAY_PORT), Gateway)
    threading.Thread(target=gateway.serve_forever, daemon=True).start()
    log = open(ROOT / 'QA' / 'php-parity-server.log', 'w')
    servers = [subprocess.Popen([PHP, '-d', 'log_errors=1', '-S', f'127.0.0.1:{port}', str(ROOT / 'tests' / 'php' / 'router.php')],
                                stdout=log, stderr=log, cwd=ROOT) for port in (PHP_PORT, SECOND_PORT)]
    try:
        for _ in range(50):
            try:
                socket.create_connection(('127.0.0.1', PHP_PORT), timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)
        names = sys.argv[1:] or MODULES
        loaded = [__import__('tests.' + name, fromlist=[name]) for name in names]
        swapped = []
        for module in loaded:
            for attribute in ('OPS', 'ops', 'app_module', 'APP'):
                target = getattr(module, attribute, None) or getattr(getattr(module, 'auth', None), attribute, None)
                if target is not None and hasattr(target, 'create_app') and target not in swapped:
                    swap(target)
                    swapped.append(target)
        if 'tests.test_inventory_availability' in sys.modules or 'tests.test_proforma_subtotal' in sys.modules:
            for module in loaded:
                for value in list(vars(module).values()):
                    if type(value).__name__ == 'module' and hasattr(value, 'create_app') and value not in swapped:
                        swap(value)
                        swapped.append(value)
        def cases(item):
            if isinstance(item, unittest.TestSuite):
                for child in item:
                    yield from cases(child)
            else:
                yield item
        everything = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m) for m in loaded)
        suite = unittest.TestSuite(t for t in cases(everything) if t.id().split('.')[-1] not in NOT_FOR_PHP)
        result = unittest.TextTestRunner(verbosity=1).run(suite)
        sys.exit(0 if result.wasSuccessful() else 1)
    finally:
        for server in servers:
            server.terminate()
        gateway.shutdown()
