"""Staff accounts from the Studio, residence operations, client address and payment retries."""
import os
import sqlite3
import unittest
from contextlib import closing
from datetime import date, timedelta
from unittest import mock

from tests import test_operations_auth as auth
from tests import test_property_catalog as catalog

OPS = auth.OPS
NEW_PASSWORD = 'a-completely-new-passphrase-2026'


class StaffAdmin(unittest.TestCase):
    setUp = auth.OperationsAuth.setUp
    provision = auth.OperationsAuth.provision
    post = auth.OperationsAuth.post
    login = auth.OperationsAuth.login
    authenticate = auth.OperationsAuth.authenticate
    session_for = catalog.PropertyCatalog.session_for
    save = catalog.PropertyCatalog.save

    def users(self, client):
        return {row['username']: row for row in client.get('/api/staff/users').get_json()['users']}

    def sign_in(self, name, password, ip=None, key=None):
        client = self.app.test_client()
        headers = {'Origin': 'http://localhost'}
        if key:
            headers.update({'X-SBO-Proxy-Key': key, 'X-SBO-Client-IP': ip})
        response = client.post('/api/staff/login', json={'username': name, 'password': password}, headers=headers)
        return client, response

    def test_owner_creates_resets_and_disables_accounts(self):
        owner, csrf = self.session_for('owner')
        made = self.post('/api/staff/users', {'action': 'create', 'username': 'New.Desk', 'role': 'reception',
                         'password': NEW_PASSWORD}, csrf=csrf, client=owner)
        self.assertEqual(made.status_code, 201, made.get_json())
        self.assertNotIn('password', str(made.get_json()))
        person, response = self.sign_in('new.desk', NEW_PASSWORD)
        self.assertEqual(response.status_code, 200, response.get_json())
        target = self.users(owner)['new.desk']['id']
        reset = self.post('/api/staff/users', {'id': target, 'action': 'password', 'password': NEW_PASSWORD + '-2'},
                          csrf=csrf, client=owner)
        self.assertEqual(reset.status_code, 200, reset.get_json())
        self.assertEqual(person.get('/api/staff/me').status_code, 401)
        self.assertEqual(self.sign_in('new.desk', NEW_PASSWORD)[1].status_code, 401)
        self.assertEqual(self.sign_in('new.desk', NEW_PASSWORD + '-2')[1].status_code, 200)
        off = self.post('/api/staff/users', {'id': target, 'action': 'active', 'value': False}, csrf=csrf, client=owner)
        self.assertEqual(off.status_code, 200, off.get_json())
        self.assertEqual(self.sign_in('new.desk', NEW_PASSWORD + '-2')[1].status_code, 401)

    def test_only_owner_manages_accounts_and_guards_hold(self):
        owner, csrf = self.session_for('owner')
        manager, manager_csrf = self.session_for('manager')
        self.assertEqual(manager.get('/api/staff/users').status_code, 200)
        create = {'action': 'create', 'username': 'intruder', 'role': 'owner', 'password': NEW_PASSWORD}
        self.assertEqual(self.post('/api/staff/users', create, csrf=manager_csrf, client=manager).status_code, 403)
        self.assertEqual(self.post('/api/staff/users', create, client=owner).status_code, 403)
        desk, _ = self.session_for('reception')
        self.assertEqual(desk.get('/api/staff/users').status_code, 403)
        me = self.users(owner)['owner-test']['id']
        own = self.post('/api/staff/users', {'id': me, 'action': 'active', 'value': False}, csrf=csrf, client=owner)
        self.assertEqual(own.status_code, 400)
        for bad in ({**create, 'password': 'short'}, {**create, 'role': 'root'}, {**create, 'username': 'a'},
                    {**create, 'username': 'manager-test'}):
            self.assertEqual(self.post('/api/staff/users', bad, csrf=csrf, client=owner).status_code, 400, bad)

    def test_everyone_changes_own_password(self):
        desk, csrf = self.session_for('reception')
        wrong = self.post('/api/staff/account/password', {'current_password': 'x' * 20, 'new_password': NEW_PASSWORD},
                          csrf=csrf, client=desk)
        self.assertEqual(wrong.status_code, 400)
        current = self.password
        done = self.post('/api/staff/account/password', {'current_password': current, 'new_password': NEW_PASSWORD},
                         csrf=csrf, client=desk)
        self.assertEqual(done.status_code, 200, done.get_json())
        self.assertEqual(desk.get('/api/staff/me').status_code, 200)
        self.assertEqual(self.sign_in('reception-test', NEW_PASSWORD)[1].status_code, 200)
        self.assertEqual(self.sign_in('reception-test', current)[1].status_code, 401)

    def test_login_blocks_follow_the_visitor_address_only_with_the_key(self):
        self.provision('manager-test', 'manager')
        key = 'k' * 48
        with mock.patch.dict(os.environ, {'PROXY_SHARED_KEY': key}):
            for attempt in range(10):
                self.sign_in('nobody%d' % attempt, 'wrong', ip='203.0.113.9', key=key)
            blocked = self.sign_in('nobody', 'wrong', ip='203.0.113.9', key=key)[1]
            self.assertEqual(blocked.status_code, 403)
            other = self.sign_in('nobody', 'wrong', ip='198.51.100.4', key=key)[1]
            self.assertEqual(other.status_code, 401)
            forged = self.sign_in('nobody', 'wrong', ip='203.0.113.9', key='z' * 48)[1]
            self.assertEqual(forged.status_code, 401)
        with closing(sqlite3.connect(self.db)) as cx:
            self.assertEqual(cx.execute('SELECT count(*) FROM login_ip_bans').fetchone()[0], 1)
        owner, csrf = self.session_for('owner')
        cleared = self.post('/api/staff/security/unblock', {}, csrf=csrf, client=owner)
        self.assertEqual(cleared.get_json()['cleared'], 1)

    def test_residence_tasks_blocks_walkins_and_calendar(self):
        owner, owner_csrf = self.session_for('owner')
        self.assertEqual(self.save(owner, owner_csrf, 'EBENE', True, 2).status_code, 200)
        manager, csrf = self.session_for('manager')
        task = self.post('/api/staff/task/create', {'property': 'EBENE', 'room': 'EBENE-01', 'title': 'Clean'},
                         csrf=csrf, client=manager)
        self.assertEqual(task.get_json()['record']['property'], 'EBENE', task.get_json())
        moved = self.post('/api/staff/task/update', {'id': task.get_json()['record']['id'], 'status': 'in_progress'},
                          csrf=csrf, client=manager)
        self.assertEqual(moved.status_code, 200, moved.get_json())
        start = (date.today() + timedelta(days=40)).isoformat()
        walk = self.post('/api/staff/booking/create', {'property': 'ebene', 'guest': 'Walk In', 'email': 'w@example.test',
                         'phone': '+237600000001', 'checkin': start, 'months': 2, 'guests': 1,
                         'identity_type': 'CNI', 'identity_number': 'X1'}, csrf=csrf, client=manager)
        self.assertEqual(walk.status_code, 200, walk.get_json())
        self.assertEqual(walk.get_json()['record']['identity_number'], 'X1')
        far = (date.today() + timedelta(days=200)).isoformat()
        end = (date.today() + timedelta(days=203)).isoformat()
        block = self.post('/api/staff/inventory/block', {'property': 'EBENE', 'checkin': far, 'checkout': end,
                          'reason': 'Works'}, csrf=csrf, client=manager)
        self.assertEqual(block.status_code, 200, block.get_json())
        public = self.app.test_client()
        ebene = public.get(f'/api/booking/public/quote?property=ebene&checkin={far}&months=1&guests=1').get_json()
        miague = public.get(f'/api/booking/public/quote?checkin={far}&checkout={end}&guests=1').get_json()
        self.assertEqual((ebene['available'], miague['available_rooms']), (False, 25))
        snapshot = manager.get('/api/staff/snapshot').get_json()
        self.assertEqual(snapshot['metrics']['units'], 27)
        self.assertIn('EBENE', {row['property'] for row in snapshot['calendar_bookings']})
        self.assertIn('EBENE-02', {row['room_number'] for row in snapshot['rooms']})


if __name__ == '__main__':
    unittest.main()
