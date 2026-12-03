"""NOKASH v6 operations flow tests: disposable DB, fake transport, no network."""
import hashlib
import hmac
import importlib.util
import os
import secrets
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'operations-server'))
spec = importlib.util.spec_from_file_location('nokash_ops_test_app', ROOT / 'operations-server' / 'app.py')
ops = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ops)

I_KEY, APP_KEY, HDR = 'test_i_key', 'test_app_key', 'test_integration_header'


def sign(body, key=I_KEY):
    parts = ['null' if body.get(k) is None else str(body.get(k)) for k in ('id', 'amount', 'orderId', 'status', 'phone')]
    return 't=1,s=' + hmac.new(key.encode(), ':'.join(parts).encode(), hashlib.sha256).hexdigest()


def sign_card(body, key=I_KEY):
    parts = ['null' if body.get(k) is None else str(body.get(k)) for k in ('id', 'amount', 'orderId', 'status', 'user_name')]
    return hmac.new(key.encode(), ':'.join(parts).encode(), hashlib.sha256).hexdigest()


class FakeNokash:
    def __init__(self):
        self.calls = []
        self.status = 'PENDING'
        self.orders = {}
        self.card_url = 'https://checkout.nokash.example/pay?t=abc'

    def __call__(self, method, path, payload=None, headers=None, query=None):
        self.calls.append((method, path, payload, headers, query))
        if path.endswith('/api-payin-request/407') or path.endswith('/api-payout-request/407'):
            txid = 'tx_' + secrets.token_hex(4)
            if payload.get('payment_method') == 'I_CARD':
                self.orders[txid] = (payload['order_id'], payload['amount'], None)
                return {'status': 'REQUEST_OK', 'message': 'Payment pending validation', 'data': {'id': txid, 'order_id': payload['order_id'], 'amount': payload['amount'], 'currency': 'XAF', 'country': 'CM', 'status': 'PENDING', 'payment_url': self.card_url, 'user_name': payload['user_data']['user_name'], 'user_email': payload['user_data']['user_email']}}
            self.orders[txid] = (payload['order_id'], payload['amount'], payload['user_data']['user_phone'])
            return {'status': 'REQUEST_OK', 'message': 'ok', 'data': {'id': txid, 'status': 'PENDING', 'amount': payload['amount'], 'orderId': payload['order_id'], 'phone': payload['user_data']['user_phone']}}
        if path.endswith('/611/status-request'):
            order, amount, phone = self.orders[query['transaction_id']]
            data = {'id': query['transaction_id'], 'orderId': order, 'amount': amount, 'status': self.status, 'statusReason': None if self.status == 'SUCCESS' else 'reason'}
            if phone is not None:
                data['phone'] = phone
            return {'status': 'REQUEST_OK', 'message': 'ok', 'data': data}
        if path.endswith('/trans/auth'):
            return {'status': 'LOGIN_SUCCESS', 'message': 'ok', 'data': 'CODE'}
        if path.endswith('/301/get-balance'):
            return {'status': 'GET_SUCCESS', 'message': 'ok', 'data': {'totalBalance': 1000, 'balancePerApps': []}}
        return {'status': 'REQUEST_OK', 'data': {}}


class NokashOperations(unittest.TestCase):
    def setUp(self):
        self.env = {k: os.environ.get(k) for k in ('NOKASH_ENABLED', 'NOKASH_I_SPACE_KEY', 'NOKASH_APP_SPACE_KEY', 'NOKASH_INTEGRATION_HEADER', 'NOKASH_CALLBACK_URL', 'NOKASH_TEST_CHECKOUT', 'NOKASH_CARD_ENABLED')}
        os.environ.update(NOKASH_TEST_CHECKOUT='YES', NOKASH_ENABLED='YES', NOKASH_I_SPACE_KEY=I_KEY, NOKASH_APP_SPACE_KEY=APP_KEY, NOKASH_INTEGRATION_HEADER=HDR, NOKASH_CALLBACK_URL='https://example.test/api/booking/nokash/callback')
        self.addCleanup(self.restore)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'QA')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'ops.sqlite3'
        self.fake = FakeNokash()
        self.app = ops.create_app(self.path, nokash_transport=self.fake)
        self.client = self.app.test_client()
        self.origin = {'Origin': 'http://localhost'}
        self.pw = secrets.token_urlsafe(24)
        for role in ('manager', 'finance', 'reception', 'housekeeping'):
            ops.provision_user(self.path, 'qa_' + role, self.pw, role)
        a, b = date.today() + timedelta(days=20), date.today() + timedelta(days=22)
        with ops.db(self.path) as cx:
            self.booking = ops.core.create_booking(cx, {'guest': 'Pay Guest', 'email': 'pay@example.invalid', 'phone': '670000000', 'checkin': a.isoformat(), 'checkout': b.isoformat(), 'guests': 1})
        self.bid, self.ref = self.booking['id'], self.booking['reference']

    def restore(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def confirm(self):
        with ops.db(self.path) as cx:
            cx.execute("UPDATE bookings SET status='confirmed', room_number='MIAGUE-01' WHERE id=?", (self.bid,))

    def login(self, role):
        c = self.app.test_client()
        r = c.post('/api/staff/login', json={'username': 'qa_' + role, 'password': self.pw}, headers=self.origin)
        self.assertEqual(r.status_code, 200)
        return c, {**self.origin, 'X-CSRF-Token': c.get('/api/staff/me').get_json()['csrf']}

    def payin(self, phone='670000000', method=''):
        return self.client.post('/api/booking/public/nokash/payin', json={'reference': self.ref, 'email': 'pay@example.invalid', 'phone': phone, 'payment_method': method}, headers=self.origin)

    def status(self):
        return self.client.post('/api/booking/public/nokash/status', json={'reference': self.ref, 'email': 'pay@example.invalid'}, headers=self.origin)

    def intent(self):
        with ops.db(self.path) as cx:
            return dict(cx.execute('SELECT * FROM payment_intents WHERE booking_id=?', (self.bid,)).fetchone())

    def card(self):
        return self.client.post('/api/booking/public/nokash/payin', json={'reference': self.ref, 'email': 'pay@example.invalid', 'payment_method': 'I_CARD'}, headers=self.origin)

    def test_card_is_on_by_default_and_can_be_switched_off(self):
        os.environ.pop('NOKASH_CARD_ENABLED', None)
        self.assertIn('I_CARD', self.client.get('/api/booking/health').get_json()['payment_gateway']['methods'])
        os.environ['NOKASH_CARD_ENABLED'] = 'NO'
        self.confirm()
        self.assertEqual(self.card().status_code, 409)
        self.assertEqual(self.fake.calls, [])
        self.assertNotIn('I_CARD', self.client.get('/api/booking/health').get_json()['payment_gateway']['methods'])
        self.assertEqual(self.intent_or_none(), None)

    def intent_or_none(self):
        with ops.db(self.path) as cx:
            row = cx.execute('SELECT * FROM payment_intents WHERE booking_id=?', (self.bid,)).fetchone()
            return dict(row) if row else None

    def test_card_payin_status_and_checkout_url(self):
        os.environ['NOKASH_CARD_ENABLED'] = 'YES'
        self.assertIn('I_CARD', self.client.get('/api/booking/health').get_json()['payment_gateway']['methods'])
        self.assertEqual(self.card().status_code, 409)  # not confirmed yet
        self.confirm()
        with ops.db(self.path) as cx:
            cx.execute("UPDATE bookings SET guest=? WHERE id=?", ("Jean-Luc O'Brien (VIP)", self.bid))
        r = self.card()
        self.assertEqual(r.status_code, 201, r.get_json())
        data = r.get_json()
        self.assertEqual(data['payment_method'], 'I_CARD')
        self.assertEqual(data['payment_url'], self.fake.card_url)
        method, path, payload, headers, query = self.fake.calls[0]
        self.assertTrue(path.endswith('/api-payin-request/407'))
        self.assertEqual((payload['country'], payload['payment_method'], payload['payment_type']), ('CM', 'I_CARD', 'CM_I_CARD'))
        self.assertIsInstance(payload['amount'], str)
        self.assertEqual(payload['user_data'], {'user_name': 'Jean Luc O Brien VIP', 'user_email': 'pay@example.invalid'})
        with ops.db(self.path) as cx:
            cx.execute("UPDATE payment_intents SET state='failed'")
            cx.execute("UPDATE bookings SET guest=? WHERE id=?", ('Hélène Nguéma-Çelik', self.bid))
        self.assertEqual(self.card().status_code, 201)
        self.assertEqual(self.fake.calls[-1][2]['user_data']['user_name'], 'Helene Nguema Celik')
        with ops.db(self.path) as cx:
            cx.execute("UPDATE payment_intents SET state='failed'")
            cx.execute("UPDATE bookings SET guest=? WHERE id=?", ("Jean-Luc O'Brien (VIP)", self.bid))
        self.assertEqual(self.card().status_code, 201)
        self.assertNotIn('user_phone', payload['user_data'])
        self.assertEqual(headers['X-NK-Integration'], HDR)
        self.assertNotIn('hmac-signature', headers)
        self.assertEqual(payload['callback_url'], 'https://example.test/api/booking/nokash/callback')
        row = self.intent()
        self.assertEqual((row['state'], row['payment_method'], row['payer_phone']), ('pending', 'I_CARD', ''))
        lookup = self.client.post('/api/booking/public/lookup', json={'reference': self.ref, 'email': 'pay@example.invalid'}, headers=self.origin).get_json()['booking']
        self.assertEqual(lookup['payment']['checkout_url'], self.fake.card_url)
        self.assertFalse(lookup['can_pay'])
        self.assertEqual(self.card().status_code, 409)  # pending already
        self.assertEqual(self.payin().status_code, 409)  # mobile money cannot start a second payment either
        with ops.db(self.path) as cx:
            cx.execute('UPDATE payment_intents SET last_status_check_at=0')
        self.fake.status = 'SUCCESS'
        done = self.status().get_json()
        self.assertEqual(done['intent']['state'], 'paid')
        self.assertNotIn('checkout_url', done['intent'])

    def test_card_failure_allows_a_new_card_payment(self):
        os.environ['NOKASH_CARD_ENABLED'] = 'YES'
        self.confirm()
        self.assertEqual(self.card().status_code, 201)
        first = self.intent()['external_reference']
        with ops.db(self.path) as cx:
            cx.execute('UPDATE payment_intents SET last_status_check_at=0')
        self.fake.status = 'CANCELED'
        self.assertEqual(self.status().get_json()['intent']['state'], 'canceled')
        lookup = self.client.post('/api/booking/public/lookup', json={'reference': self.ref, 'email': 'pay@example.invalid'}, headers=self.origin).get_json()['booking']
        self.assertTrue(lookup['can_pay'])
        self.assertNotIn('checkout_url', lookup['payment'])
        self.assertEqual(self.card().status_code, 201)
        self.assertNotEqual(self.intent()['external_reference'], first)

    def test_card_callback_uses_user_name_signature(self):
        os.environ['NOKASH_CARD_ENABLED'] = 'YES'
        self.confirm()
        self.assertEqual(self.card().status_code, 201)
        it = self.intent()
        body = {'id': it['provider_transaction_id'], 'orderId': it['external_reference'], 'status': 'SUCCESS', 'statusReason': None, 'amount': it['amount_xaf'],
                'initiatedAt': '2026-09-22T16:38:05', 'user_name': 'Pay Guest', 'user_email': 'pay@example.invalid', 'user_bank_code': None, 'user_bank_account': None}
        post = lambda header: self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': header} if header else {})
        self.assertEqual(post(sign_card(body, 'wrong')).status_code, 401)
        self.assertEqual(post('').status_code, 401)
        self.assertEqual(post(sign_card({**body, 'user_name': 'Someone Else'})).status_code, 401)
        self.fake.status = 'PENDING'  # signed SUCCESS that NOKASH does not confirm must not credit
        post(sign_card(body))
        self.assertEqual(self.intent()['state'], 'pending')
        self.fake.status = 'SUCCESS'
        ok = post(sign_card(body))
        self.assertEqual(ok.status_code, 200, ok.get_json())
        self.assertEqual(self.intent()['state'], 'paid')
        self.assertTrue(post(sign_card(body)).get_json().get('duplicate'))
        # a sender that prints the amount as 5000.0 is accepted too
        floaty = {**body, 'amount': float(body['amount'])}
        self.assertEqual(self.client.post('/api/booking/nokash/callback', json=floaty, headers={'hmac-signature': sign_card(body)}).status_code, 200)
        # the Mobile Money signature scheme still works for the same endpoint
        self.assertEqual(post('t=1,s=' + sign_card(body)).status_code, 200)

    def test_card_response_without_secure_page_is_not_trusted(self):
        os.environ['NOKASH_CARD_ENABLED'] = 'YES'
        self.confirm()
        self.fake.card_url = 'http://insecure.example/pay'
        self.assertEqual(self.card().status_code, 502)
        row = self.intent()
        self.assertEqual(row['state'], 'unknown')
        self.assertEqual(row['checkout_url'], '')

    def test_unconfirmed_booking_cannot_pay_and_secrets_not_leaked(self):
        self.assertEqual(self.payin().status_code, 409)
        health = self.client.get('/api/booking/health').get_data(as_text=True)
        for secret in (I_KEY, APP_KEY, HDR):
            self.assertNotIn(secret, health)
        self.assertEqual(self.client.get('/api/booking/health').get_json()['payment'], 'NOKASH_INTEGRATION')

    def test_payin_status_success_and_headers(self):
        self.confirm()
        r = self.payin()
        self.assertEqual(r.status_code, 201, r.get_json())
        call = self.fake.calls[0]
        self.assertEqual(call[3]['X-NK-Integration'], HDR)
        self.assertRegex(call[3]['hmac-signature'], r'^t=\d+,s=[0-9a-f]{64}$')
        self.assertIsInstance(call[2]['amount'], str)
        self.assertEqual(self.payin().status_code, 409)  # pending already
        lookup = self.client.post('/api/booking/public/lookup', json={'reference': self.ref, 'email': 'pay@example.invalid'}, headers=self.origin).get_json()['booking']
        self.assertEqual(lookup['payment']['state'], 'pending')
        self.assertFalse(lookup['can_pay'])
        self.assertNotIn('id', lookup)
        # 30s cooldown applies to non-forced polling
        self.assertFalse(self.status().get_json()['checked'])
        with ops.db(self.path) as cx:
            cx.execute('UPDATE payment_intents SET last_status_check_at=0')
        self.fake.status = 'SUCCESS'
        data = self.status().get_json()
        self.assertTrue(data['checked'])
        self.assertEqual(data['intent']['state'], 'paid')
        self.assertEqual(self.payin().status_code, 409)  # already paid

    def test_legacy_underpayment_is_not_booking_settlement(self):
        self.confirm()
        self.payin()
        intent = self.intent()
        with ops.db(self.path) as cx:
            cx.execute('UPDATE bookings SET estimate_xaf=estimate_xaf+500 WHERE id=?', (self.bid,))
            cx.execute('UPDATE payment_intents SET last_status_check_at=0 WHERE booking_id=?', (self.bid,))
        self.fake.status = 'SUCCESS'
        data = self.status().get_json()
        self.assertEqual(data['intent']['state'], 'partial')
        self.assertEqual(self.payin().status_code, 409)

    def test_callback_before_gateway_response_preserves_final_state(self):
        self.confirm()
        def callback_first(method, path, payload=None, headers=None, query=None):
            result = self.fake(method, path, payload, headers, query)
            if path.endswith('/api-payin-request/407'):
                data = result['data']
                body = {'id': data['id'], 'orderId': data['orderId'], 'amount': data['amount'],
                        'status': 'SUCCESS', 'phone': data['phone']}
                self.fake.status = 'SUCCESS'
                response = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
                self.assertEqual(response.status_code, 200)
            return result
        self.app.config['NOKASH_TRANSPORT'] = callback_first
        result = self.payin()
        self.assertEqual(result.status_code, 201)
        self.assertEqual(self.intent()['state'], 'paid')

    def test_concurrent_payins_send_only_one_gateway_request(self):
        self.confirm()
        started = threading.Event()
        release = threading.Event()
        calls = []
        def slow_transport(method, path, payload=None, headers=None, query=None):
            if path.endswith('/api-payin-request/407'):
                calls.append(payload['order_id'])
                started.set()
                if not release.wait(5):
                    raise RuntimeError('test release timed out')
            return self.fake(method, path, payload, headers, query)
        errors = []
        def first():
            try:
                ops.payments.initiate_booking_payin_flow(ops.db, self.path, self.bid, '670000000', transport=slow_transport)
            except Exception as exc:
                errors.append(exc)
        thread = threading.Thread(target=first)
        thread.start()
        try:
            self.assertTrue(started.wait(5))
            with self.assertRaises(RuntimeError):
                ops.payments.initiate_booking_payin_flow(ops.db, self.path, self.bid, '670000000', transport=slow_transport)
        finally:
            release.set()
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(calls), 1)

    def test_timeout_preserves_order_and_prevents_duplicate_payin(self):
        self.confirm()
        def ambiguous(method, path, payload=None, headers=None, query=None):
            if path.endswith('/api-payin-request/407'):
                raise ops.payments.NokashGatewayError('ambiguous', money_may_have_moved=True)
            return self.fake(method, path, payload, headers, query)
        self.app.config['NOKASH_TRANSPORT'] = ambiguous
        self.assertEqual(self.payin().status_code, 502)
        intent = self.intent()
        self.assertEqual(intent['state'], 'unknown')
        self.assertTrue(intent['external_reference'].startswith('BO-NK-'))
        self.assertEqual(self.payin().status_code, 409)
        self.assertEqual(self.intent()['external_reference'], intent['external_reference'])

    def test_failure_callback_wrong_order_does_not_cancel_existing_payment(self):
        self.confirm()
        self.payin()
        intent = self.intent()
        body = {'id': intent['provider_transaction_id'], 'orderId': 'BO-WRONG-ORDER',
                'amount': str(intent['amount_xaf']), 'status': 'FAILED', 'phone': intent['payer_phone']}
        response = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.intent()['state'], 'pending')

    def test_failure_callback_wrong_amount_does_not_cancel_payout(self):
        record = ops.payments.initiate_staff_payout_flow(ops.db, self.path, 500, '690000000', 'ORANGE_MONEY', 'Refund test', 'qa', transport=self.fake)
        body = {'id': record['provider_transaction_id'], 'orderId': record['external_reference'],
                'amount': '900', 'status': 'FAILED', 'phone': record['beneficiary_phone']}
        response = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertEqual(response.status_code, 503)
        with ops.db(self.path) as cx:
            self.assertEqual(cx.execute('SELECT state FROM payment_payouts WHERE id=?', (record['id'],)).fetchone()['state'], 'pending')

    def test_unknown_payin_recovers_id_from_pending_provider_check(self):
        self.confirm()
        self.payin()
        intent = self.intent()
        with ops.db(self.path) as cx:
            cx.execute("UPDATE payment_intents SET state='unknown',provider_transaction_id='' WHERE booking_id=?", (self.bid,))
        body = {'id': intent['provider_transaction_id'], 'orderId': intent['external_reference'],
                'amount': str(intent['amount_xaf']), 'status': 'SUCCESS', 'phone': intent['payer_phone']}
        self.fake.status = 'PENDING'
        response = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.intent()['state'], 'pending')
        self.assertEqual(self.intent()['provider_transaction_id'], body['id'])
        self.fake.status = 'SUCCESS'
        self.assertEqual(ops.payments.sync_intent_status_flow(ops.db, self.path, self.bid, force=True, transport=self.fake)['intent']['state'], 'paid')

    def test_unknown_payout_recovers_id_from_pending_provider_check(self):
        record = ops.payments.initiate_staff_payout_flow(ops.db, self.path, 500, '690000000', 'ORANGE_MONEY', 'Refund test', 'qa', transport=self.fake)
        with ops.db(self.path) as cx:
            cx.execute("UPDATE payment_payouts SET state='unknown',provider_transaction_id='' WHERE id=?", (record['id'],))
        body = {'id': record['provider_transaction_id'], 'orderId': record['external_reference'],
                'amount': str(record['amount_xaf']), 'status': 'SUCCESS', 'phone': record['beneficiary_phone']}
        self.fake.status = 'PENDING'
        response = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertEqual(response.status_code, 200)
        with ops.db(self.path) as cx:
            recovered = cx.execute('SELECT * FROM payment_payouts WHERE id=?', (record['id'],)).fetchone()
            self.assertEqual(recovered['state'], 'pending')
            self.assertEqual(recovered['provider_transaction_id'], body['id'])
        self.fake.status = 'SUCCESS'
        self.assertEqual(ops.payments.sync_payout_status_flow(ops.db, self.path, record['id'], force=True, transport=self.fake)['payout']['state'], 'paid')

    def test_successful_matching_payout_cannot_be_sent_again(self):
        self.confirm()
        record = ops.payments.initiate_staff_payout_flow(ops.db, self.path, 500, '690000000', 'ORANGE_MONEY', 'Refund test', 'qa', transport=self.fake)
        self.fake.status = 'SUCCESS'
        result = ops.payments.sync_payout_status_flow(ops.db, self.path, record['id'], force=True, transport=self.fake)
        self.assertEqual(result['payout']['state'], 'paid')
        with self.assertRaises(RuntimeError):
            ops.payments.initiate_staff_payout_flow(ops.db, self.path, 500, '690000000', 'ORANGE_MONEY', 'Refund test', 'qa', transport=self.fake)
        self.assertEqual(len([c for c in self.fake.calls if c[1].endswith('/api-payout-request/407')]), 1)

    def test_timeout_preserves_payout_and_blocks_repeat(self):
        self.confirm()
        fin, fh = self.login('finance')
        def ambiguous(method, path, payload=None, headers=None, query=None):
            if path.endswith('/api-payout-request/407'):
                raise ops.payments.NokashGatewayError('ambiguous', money_may_have_moved=True)
            return self.fake(method, path, payload, headers, query)
        self.app.config['NOKASH_TRANSPORT'] = ambiguous
        body = {'amount_xaf': 500, 'phone': '690000000', 'payment_method': 'ORANGE_MONEY', 'reason': 'Refund test'}
        self.assertEqual(fin.post('/api/staff/payments/nokash/payout', json=body, headers=fh).status_code, 502)
        with ops.db(self.path) as cx:
            rows = cx.execute('SELECT * FROM payment_payouts').fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['state'], 'unknown')
        with self.assertRaises(RuntimeError):
            ops.payments.initiate_staff_payout_flow(ops.db, self.path, 500, '690000000', 'ORANGE_MONEY', 'Refund test', 'qa', transport=ambiguous)

    def test_failed_then_retry_uses_new_order_id(self):
        self.confirm()
        self.payin()
        first = self.intent()['external_reference']
        with ops.db(self.path) as cx:
            cx.execute('UPDATE payment_intents SET last_status_check_at=0')
        self.fake.status = 'CANCELED'
        self.assertEqual(self.status().get_json()['intent']['state'], 'canceled')
        self.assertEqual(self.payin().status_code, 201)
        second = self.intent()
        self.assertNotEqual(first, second['external_reference'])
        self.assertEqual(second['state'], 'pending')

    def test_callback_signature_idempotency_and_611_recheck(self):
        self.confirm()
        self.payin()
        it = self.intent()
        body = {'id': it['provider_transaction_id'], 'orderId': it['external_reference'], 'amount': str(it['amount_xaf']), 'status': 'SUCCESS', 'statusReason': None, 'phone': it['payer_phone']}
        bad = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body, 'wrong')})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(self.client.post('/api/booking/nokash/callback', json=body).status_code, 401)
        # Signed SUCCESS but provider says PENDING: must NOT mark paid.
        self.fake.status = 'PENDING'
        self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertEqual(self.intent()['state'], 'pending')
        self.fake.status = 'SUCCESS'
        ok = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertEqual(ok.status_code, 200, ok.get_json())
        self.assertEqual(self.intent()['state'], 'paid')
        dup = self.client.post('/api/booking/nokash/callback', json=body, headers={'hmac-signature': sign(body)})
        self.assertTrue(dup.get_json().get('duplicate'))
        with ops.db(self.path) as cx:
            self.assertEqual(cx.execute("SELECT COUNT(*) FROM payment_events WHERE status='SUCCESS'").fetchone()[0], 1)

    def test_staff_rbac_integration_amount_cap_and_balance(self):
        self.confirm()
        hk, hh = self.login('housekeeping')
        self.assertEqual(hk.post('/api/staff/payments/nokash/payin', json={'booking_id': self.bid, 'phone': '670000000'}, headers=hh).status_code, 403)
        self.assertEqual(hk.get_json if False else hk.get('/api/staff/snapshot').get_json()['payments'], [])
        fin, fh = self.login('finance')
        over = fin.post('/api/staff/payments/nokash/payin', json={'booking_id': self.bid, 'phone': '670000000', 'test_amount_xaf': 5000}, headers=fh)
        self.assertEqual(over.status_code, 400)
        partial = fin.post('/api/staff/payments/nokash/payin', json={'booking_id': self.bid, 'phone': '670000000', 'test_amount_xaf': 300}, headers=fh)
        self.assertEqual(partial.status_code, 400)
        with ops.db(self.path) as cx:
            cx.execute('UPDATE bookings SET estimate_xaf=300 WHERE id=?', (self.bid,))
        okr = fin.post('/api/staff/payments/nokash/payin', json={'booking_id': self.bid, 'phone': '670000000', 'test_amount_xaf': 300}, headers=fh)
        self.assertEqual(okr.status_code, 201, okr.get_json())
        self.assertEqual(self.intent()['amount_xaf'], 300)
        snap = fin.get('/api/staff/snapshot').get_json()
        self.assertEqual(len(snap['payments']), 1)
        bal = fin.get('/api/staff/payments/nokash/balance')
        self.assertEqual(bal.get_json()['balance']['totalBalance'], 1000)
        po = fin.post('/api/staff/payments/nokash/payout', json={'amount_xaf': 500, 'phone': '690000000', 'payment_method': 'ORANGE_MONEY', 'reason': 'Remboursement test'}, headers=fh)
        self.assertEqual(po.status_code, 201, po.get_json())
        guest = self.payin()  # guests can never set test amount; normal path blocked as pending
        self.assertEqual(guest.status_code, 409)
        g2 = self.client.post('/api/booking/public/nokash/payin', json={'reference': self.ref, 'email': 'pay@example.invalid', 'phone': '670000000', 'test_amount_xaf': 200}, headers=self.origin)
        self.assertIn(g2.status_code, (409,))

    def test_disabled_gateway_returns_503(self):
        os.environ['NOKASH_ENABLED'] = 'NO'
        self.confirm()
        self.assertEqual(self.payin().status_code, 503)

    def test_integration_checkout_fixed_200_xaf_and_status(self):
        a, b = date.today() + timedelta(days=5), date.today() + timedelta(days=7)
        res = self.client.post(
            '/api/booking/public/nokash/integration-checkout',
            json={
                'checkin': a.isoformat(),
                'checkout': b.isoformat(),
                'guests': 2,
                'guest': 'Test Integration',
                'email': 'test200@example.invalid',
                'phone': '670000123',
                'amount_xaf': 99999,
                'estimate_xaf': 99999,
                'request_id': 'req-integration-200-happy-01',
            },
            headers=self.origin,
        )
        self.assertEqual(res.status_code, 201, res.get_json())
        body = res.get_json()
        self.assertTrue(body['ok'])
        self.assertTrue(body['integration_mode'])
        self.assertEqual(body['amount_xaf'], 200)
        self.assertEqual(body['booking']['status'], 'confirmed')
        self.assertEqual(body['booking']['estimate_xaf'], 200)
        self.assertEqual(body['booking']['payable_xaf'], 200)
        self.assertEqual(body['payment']['state'], 'pending')
        self.assertEqual(body['payment']['amount_xaf'], 200)
        self.assertEqual(body['instructions']['code'], '*126#')
        payin_calls = [c for c in self.fake.calls if c[1].endswith('/api-payin-request/407')]
        self.assertEqual(len(payin_calls), 1)
        self.assertEqual(payin_calls[0][2]['amount'], '200')

        # Status check transitions to paid
        with ops.db(self.path) as cx:
            cx.execute('UPDATE payment_intents SET last_status_check_at=0')
        self.fake.status = 'SUCCESS'
        status_res = self.client.post(
            '/api/booking/public/nokash/status',
            json={'reference': body['booking']['reference'], 'email': 'test200@example.invalid'},
            headers=self.origin,
        )
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.get_json()['intent']['state'], 'paid')

    def test_integration_checkout_is_off_unless_switched_on(self):
        os.environ.pop('NOKASH_TEST_CHECKOUT')
        response = self.client.post('/api/booking/public/nokash/integration-checkout', json={}, headers=self.origin)
        self.assertEqual(response.status_code, 404)

    def test_integration_checkout_blocked_in_production_mode(self):
        os.environ['NOKASH_INTEGRATION_HEADER'] = ''
        a, b = date.today() + timedelta(days=5), date.today() + timedelta(days=6)
        with ops.db(self.path) as cx:
            before = cx.execute('SELECT COUNT(*) FROM bookings').fetchone()[0]
        res = self.client.post(
            '/api/booking/public/nokash/integration-checkout',
            json={
                'checkin': a.isoformat(),
                'checkout': b.isoformat(),
                'guests': 1,
                'guest': 'Prod Block',
                'email': 'prod@example.invalid',
                'phone': '670000123',
            },
            headers=self.origin,
        )
        self.assertEqual(res.status_code, 403)
        with ops.db(self.path) as cx:
            after = cx.execute('SELECT COUNT(*) FROM bookings').fetchone()[0]
        self.assertEqual(before, after)

    def test_integration_checkout_invalid_phone_does_not_create_booking(self):
        a, b = date.today() + timedelta(days=5), date.today() + timedelta(days=6)
        with ops.db(self.path) as cx:
            before = cx.execute('SELECT COUNT(*) FROM bookings').fetchone()[0]
        res = self.client.post(
            '/api/booking/public/nokash/integration-checkout',
            json={
                'checkin': a.isoformat(),
                'checkout': b.isoformat(),
                'guests': 1,
                'guest': 'Bad Phone',
                'email': 'bad@example.invalid',
                'phone': '12345',
            },
            headers=self.origin,
        )
        self.assertEqual(res.status_code, 400)
        with ops.db(self.path) as cx:
            after = cx.execute('SELECT COUNT(*) FROM bookings').fetchone()[0]
        self.assertEqual(before, after)
        self.assertEqual(self.fake.calls, [])

    def test_integration_checkout_idempotency(self):
        a, b = date.today() + timedelta(days=8), date.today() + timedelta(days=9)
        payload = {
            'checkin': a.isoformat(),
            'checkout': b.isoformat(),
            'guests': 1,
            'guest': 'Idem Guest',
            'email': 'idem@example.invalid',
            'phone': '690000123',
            'request_id': 'req-integration-200-idem-01',
        }
        r1 = self.client.post('/api/booking/public/nokash/integration-checkout', json=payload, headers=self.origin)
        self.assertEqual(r1.status_code, 201, r1.get_json())
        r2 = self.client.post('/api/booking/public/nokash/integration-checkout', json=payload, headers=self.origin)
        self.assertEqual(r2.status_code, 200, r2.get_json())
        self.assertTrue(r2.get_json().get('repeated'))
        self.assertEqual(r1.get_json()['booking']['reference'], r2.get_json()['booking']['reference'])
        payin_calls = [c for c in self.fake.calls if c[1].endswith('/api-payin-request/407')]
        self.assertEqual(len(payin_calls), 1)
        # Same request_id with changed payload -> 409
        changed = {**payload, 'guest': 'Different Name'}
        r3 = self.client.post('/api/booking/public/nokash/integration-checkout', json=changed, headers=self.origin)
        self.assertEqual(r3.status_code, 409)


if __name__ == '__main__':
    unittest.main(verbosity=2)
