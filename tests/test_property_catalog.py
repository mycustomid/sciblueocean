"""Owner switch (enable/disable) and room count per building. Disposable databases only."""
import sqlite3
import unittest
from contextlib import closing
from datetime import date, timedelta

from tests import test_operations_auth as auth

OPS = auth.OPS


class PropertyCatalog(unittest.TestCase):
    setUp = auth.OperationsAuth.setUp
    provision = auth.OperationsAuth.provision
    post = auth.OperationsAuth.post
    login = auth.OperationsAuth.login
    authenticate = auth.OperationsAuth.authenticate

    def session_for(self, role):
        name = role + '-test'
        self.provision(name, role)
        client = self.app.test_client()
        return client, self.authenticate(name, client)

    def save(self, client, csrf, code, enabled, units):
        return self.post('/api/staff/properties', {'code': code, 'enabled': enabled, 'units': units},
                         csrf=csrf, client=client)

    def public(self):
        response = self.app.test_client().get('/api/booking/public/properties')
        self.assertEqual(response.status_code, 200, response.get_json())
        return {row['code']: row for row in response.get_json()['properties']}

    def stay(self, start=30):
        first = date.today() + timedelta(days=start)
        return first.isoformat(), (first + timedelta(days=2)).isoformat()

    def guest_booking(self, start=30):
        a, b = self.stay(start)
        return self.post('/api/booking/public/request', {'property': 'miague', 'guest': 'QA Guest',
                         'email': 'qa@example.test', 'phone': '+237600000000', 'checkin': a,
                         'checkout': b, 'guests': 2}, client=self.app.test_client())

    def interest(self, slug):
        return self.post('/api/booking/public/interest', {'property': slug, 'guest': 'QA Guest',
                         'email': 'qa@example.test', 'message': 'Interested'}, client=self.app.test_client())

    def quote(self):
        a, b = self.stay()
        response = self.app.test_client().get(f'/api/booking/public/quote?checkin={a}&checkout={b}&guests=2')
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()

    def booking_rows(self):
        with closing(sqlite3.connect(self.db)) as cx:
            return cx.execute('SELECT count(*) FROM bookings').fetchone()[0]

    def test_defaults_are_public_without_staff_details(self):
        rows = self.public()
        self.assertEqual((rows['MIAGUE']['enabled'], rows['MIAGUE']['units']), (True, 25))
        self.assertEqual((rows['EBENE']['enabled'], rows['EBENE']['units']), (False, 0))
        self.assertEqual((rows['AMARA']['enabled'], rows['AMARA']['units']), (False, 0))
        self.assertNotIn('updated_at', rows['EBENE'])
        self.assertEqual((rows['EBENE']['billing'], rows['EBENE']['monthly_rate_xaf']), ('monthly', 400000))
        self.assertEqual((rows['AMARA']['billing'], rows['AMARA']['monthly_rate_xaf']), ('monthly', 450000))

    def test_existing_database_gains_the_property_table_on_restart(self):
        with closing(sqlite3.connect(self.db)) as cx:
            cx.execute('DROP TABLE properties')
            cx.commit()
        self.app = OPS.create_app(self.db, self.key)
        self.assertEqual((self.public()['MIAGUE']['enabled'], self.public()['MIAGUE']['units']), (True, 25))

    def test_owner_enables_building_and_change_is_audited_and_survives_restart(self):
        client, csrf = self.session_for('owner')
        saved = self.save(client, csrf, 'EBENE', True, 12)
        self.assertEqual(saved.status_code, 200, saved.get_json())
        OPS.create_app(self.db, self.key)
        self.assertEqual((self.public()['EBENE']['enabled'], self.public()['EBENE']['units']), (True, 12))
        with closing(sqlite3.connect(self.db)) as cx:
            row = cx.execute("SELECT actor,action FROM audit WHERE reference='EBENE'").fetchone()
        self.assertEqual(row, ('owner-test', 'property:disabled/0->enabled/12'))

    def test_only_owner_writes_and_csrf_is_required(self):
        self.assertEqual(self.app.test_client().get('/api/staff/properties').status_code, 401)
        for role in ('manager', 'reception', 'finance', 'housekeeping', 'maintenance'):
            client, csrf = self.session_for(role)
            self.assertEqual(self.save(client, csrf, 'EBENE', True, 5).status_code, 403, role)
        owner, _ = self.session_for('owner')
        self.assertEqual(self.save(owner, None, 'EBENE', True, 5).status_code, 403)
        self.assertFalse(self.public()['EBENE']['enabled'])

    def test_invalid_input_is_rejected(self):
        client, csrf = self.session_for('owner')
        for code, enabled, units in (('NOPE', True, 1), ('EBENE', 'true', 1), ('EBENE', 1, 1), ('EBENE', True, 0),
                                     ('EBENE', True, 100), ('EBENE', False, -1), ('EBENE', True, '5'),
                                     ('EBENE', True, 2.5), ('EBENE', True, True), ('MIAGUE', True, 0)):
            response = self.save(client, csrf, code, enabled, units)
            self.assertEqual(response.status_code, 400, (code, enabled, units, response.get_json()))

    def test_disabled_building_refuses_interest_until_enabled(self):
        client, csrf = self.session_for('owner')
        refused = self.interest('ebene')
        self.assertEqual(refused.status_code, 400, refused.get_json())
        with closing(sqlite3.connect(self.db)) as cx:
            self.assertEqual(cx.execute('SELECT count(*) FROM interests').fetchone()[0], 0)
        self.save(client, csrf, 'EBENE', True, 12)
        self.assertEqual(self.interest('ebene').status_code, 201)
        self.assertEqual(self.interest('amara').status_code, 400)
        self.save(client, csrf, 'EBENE', False, 12)
        self.assertEqual(self.interest('ebene').status_code, 400)

    def test_disabled_miague_blocks_guests_but_keeps_staff_and_existing_bookings(self):
        client, csrf = self.session_for('owner')
        self.assertEqual(self.guest_booking().status_code, 201)
        off = self.save(client, csrf, 'MIAGUE', False, 25)
        self.assertEqual(off.status_code, 200, off.get_json())
        quote = self.quote()
        self.assertEqual((quote['available'], quote['available_rooms'], quote['booking_enabled']), (False, 0, False))
        refused = self.guest_booking(60)
        self.assertEqual(refused.status_code, 400, refused.get_json())
        self.assertIn('closed', refused.get_json()['error'])
        self.assertEqual(self.booking_rows(), 1)
        desk, desk_csrf = self.session_for('reception')
        existing = desk.get('/api/staff/snapshot').get_json()['bookings'][0]
        confirmed = self.post('/api/staff/booking/transition', {'id': existing['id'], 'action': 'confirm',
                              'room_number': 'MIAGUE-01'}, csrf=desk_csrf, client=desk)
        self.assertEqual(confirmed.status_code, 200, confirmed.get_json())
        a, b = self.stay(90)
        walk_in = self.post('/api/staff/booking/create', {'guest': 'Walk In', 'email': 'walk@example.test',
                            'phone': '+237600000001', 'checkin': a, 'checkout': b, 'guests': 1},
                            csrf=desk_csrf, client=desk)
        self.assertIn(walk_in.status_code, (200, 201), walk_in.get_json())
        self.save(client, csrf, 'MIAGUE', True, 25)
        self.assertEqual(self.guest_booking(60).status_code, 201)

    def test_miague_count_drives_booking_inventory_and_room_assignment(self):
        client, csrf = self.session_for('owner')
        self.assertEqual(self.save(client, csrf, 'MIAGUE', True, 30).status_code, 200)
        self.assertEqual(self.quote()['room_count'], 30)
        self.assertEqual(len(client.get('/api/staff/snapshot').get_json()['rooms']), 30)
        self.assertEqual(self.guest_booking().status_code, 201)
        desk, desk_csrf = self.session_for('reception')
        booking = desk.get('/api/staff/snapshot').get_json()['bookings'][0]
        self.assertIn('MIAGUE-30', booking['available_room_numbers'])
        over = self.post('/api/staff/booking/transition', {'id': booking['id'], 'action': 'confirm',
                         'room_number': 'MIAGUE-31'}, csrf=desk_csrf, client=desk)
        self.assertEqual(over.status_code, 409, over.get_json())
        ok = self.post('/api/staff/booking/transition', {'id': booking['id'], 'action': 'confirm',
                       'room_number': 'MIAGUE-28'}, csrf=desk_csrf, client=desk)
        self.assertEqual(ok.status_code, 200, ok.get_json())
        blocked = self.save(client, csrf, 'MIAGUE', True, 27)
        self.assertEqual(blocked.status_code, 400)
        self.assertIn('28', blocked.get_json()['error'])
        self.assertEqual(self.save(client, csrf, 'MIAGUE', True, 28).status_code, 200)


if __name__ == '__main__':
    unittest.main()
