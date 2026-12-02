"""Monthly stays for Ebène and Amara, paid through NOKASH. Disposable databases, fake gateway."""
import os
import sqlite3
import unittest
from contextlib import closing
from datetime import date, timedelta
from unittest import mock

from tests import test_operations_auth as auth
from tests import test_property_catalog as catalog

OPS = auth.OPS
core = OPS.core

LIVE_ENV = {'NOKASH_ENABLED': 'YES', 'NOKASH_I_SPACE_KEY': 'test-integrator-key',
            'NOKASH_APP_SPACE_KEY': 'test-app-key', 'NOKASH_INTEGRATION_HEADER': ''}


class FakeNokash:
    """Records payin requests and answers in the provider's shape."""

    def __init__(self):
        self.sent = []

    def __call__(self, method, path, payload=None, headers=None, query=None):
        self.sent.append(payload)
        return {'status': 'REQUEST_OK', 'message': 'ok', 'data': {
            'id': 'TX-%d' % len(self.sent), 'status': 'PENDING', 'orderId': payload['order_id'],
            'amount': payload['amount'], 'phone': payload['user_data']['user_phone']}}


class MonthlyBooking(unittest.TestCase):
    setUp = auth.OperationsAuth.setUp
    provision = auth.OperationsAuth.provision
    post = auth.OperationsAuth.post
    login = auth.OperationsAuth.login
    authenticate = auth.OperationsAuth.authenticate
    session_for = catalog.PropertyCatalog.session_for
    save = catalog.PropertyCatalog.save

    def enable(self, code='EBENE', units=2):
        client, csrf = self.session_for('owner') if not hasattr(self, 'owner') else self.owner
        self.owner = (client, csrf)
        response = self.save(client, csrf, code, True, units)
        self.assertEqual(response.status_code, 200, response.get_json())

    def request(self, slug='ebene', months=3, start=40, email='long@example.test'):
        first = (date.today() + timedelta(days=start)).isoformat()
        return self.post('/api/booking/public/request', {'property': slug, 'guest': 'Long Stay', 'email': email,
                         'phone': '+237670000000', 'checkin': first, 'months': months, 'guests': 2},
                         client=self.app.test_client())

    def quote(self, slug='ebene', months=3, start=40):
        first = (date.today() + timedelta(days=start)).isoformat()
        return self.app.test_client().get(
            f'/api/booking/public/quote?property={slug}&checkin={first}&months={months}&guests=1')

    def staff_bookings(self, client):
        return client.get('/api/staff/snapshot').get_json()['bookings']

    def test_month_arithmetic_clamps_to_month_end(self):
        self.assertEqual(core.add_months(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(core.add_months(date(2027, 11, 15), 3), date(2028, 2, 15))
        self.assertEqual(core.add_months(date(2027, 12, 1), 12), date(2028, 12, 1))

    def test_disabled_building_cannot_be_ordered(self):
        quote = self.quote().get_json()
        self.assertEqual((quote['available'], quote['booking_enabled']), (False, False))
        refused = self.request()
        self.assertEqual(refused.status_code, 400, refused.get_json())
        with closing(sqlite3.connect(self.db)) as cx:
            self.assertEqual(cx.execute('SELECT count(*) FROM bookings').fetchone()[0], 0)

    def test_published_monthly_prices_drive_the_total(self):
        self.enable('EBENE')
        self.enable('AMARA')
        self.assertEqual(self.quote('ebene', 3).get_json()['total_estimate_xaf'], 1200000)
        self.assertEqual(self.quote('amara', 12).get_json()['total_estimate_xaf'], 5400000)
        made = self.request('amara', 2)
        self.assertEqual(made.status_code, 201, made.get_json())
        self.assertEqual(made.get_json()['estimate_xaf'], 900000)
        for months in (0, 13, 'x', None, 1.5):
            self.assertEqual(self.request(months=months).status_code, 400, months)

    def test_inventory_is_per_building(self):
        self.enable('EBENE', 1)
        self.enable('AMARA', 1)
        self.assertEqual(self.request('ebene').status_code, 201)
        self.assertEqual(self.request('ebene', email='second@example.test').status_code, 400)
        self.assertEqual(self.request('amara').status_code, 201)
        miague = self.app.test_client().get('/api/booking/public/quote?checkin=%s&checkout=%s&guests=1' % (
            (date.today() + timedelta(days=40)).isoformat(), (date.today() + timedelta(days=42)).isoformat()))
        self.assertEqual(miague.get_json()['available_rooms'], 25)
        owner, csrf = self.owner
        self.assertEqual(self.save(owner, csrf, 'EBENE', True, 0).status_code, 400)
        self.assertEqual(self.save(owner, csrf, 'EBENE', False, 0).status_code, 400)

    def test_staff_confirm_then_guest_pays_full_amount_by_nokash(self):
        fake = FakeNokash()
        with mock.patch.dict(os.environ, LIVE_ENV):
            self.app = OPS.create_app(self.db, self.key, nokash_transport=fake)
            self.enable('EBENE')
            made = self.request('ebene', 3).get_json()
            guest = {'reference': made['reference'], 'email': 'long@example.test',
                     'phone': '670000000', 'payment_method': 'MTN_MOMO'}
            early = self.post('/api/booking/public/nokash/payin', guest, client=self.app.test_client())
            self.assertEqual(early.status_code, 409, early.get_json())
            desk, csrf = self.session_for('manager')
            row = self.staff_bookings(desk)[0]
            self.assertEqual((row['property'], row['available_room_numbers']), ('EBENE', ['EBENE-01', 'EBENE-02']))
            wrong = self.post('/api/staff/booking/transition', {'id': row['id'], 'action': 'confirm',
                              'room_number': 'MIAGUE-01'}, csrf=csrf, client=desk)
            self.assertEqual(wrong.status_code, 409, wrong.get_json())
            good = self.post('/api/staff/booking/transition', {'id': row['id'], 'action': 'confirm',
                             'room_number': 'EBENE-02'}, csrf=csrf, client=desk)
            self.assertEqual(good.status_code, 200, good.get_json())
            looked = self.post('/api/booking/public/lookup', guest, client=self.app.test_client()).get_json()['booking']
            self.assertEqual((looked['property'], looked['payable_xaf'], looked['can_pay']), ('EBENE', 1200000, True))
            paid = self.post('/api/booking/public/nokash/payin', guest, client=self.app.test_client())
            self.assertEqual(paid.status_code, 201, paid.get_json())
            self.assertEqual(int(fake.sent[0]['amount']), 1200000)
            snapshot = desk.get('/api/staff/snapshot').get_json()
            self.assertEqual(snapshot['payments'][0]['booking_reference'], made['reference'])
            proforma = self.post('/api/staff/proformas', {'booking_id': row['id']}, csrf=csrf, client=desk)
            self.assertIn(proforma.status_code, (200, 201), proforma.get_json())


if __name__ == '__main__':
    unittest.main()
