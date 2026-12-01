"""Isolated HTTP checks for local controller expiry; never contacts a live store."""
import hashlib
import os
import time
import unittest
from unittest.mock import patch

import server
from remote.client import Client, ClientError
from test_update_coordination import CoordinatorFixture


class ControllerSessionTests(unittest.TestCase):
    def setUp(self):
        self.control = patch.dict(os.environ, {'DISPATCH_CONTROL_TOKEN':'isolated-controller-secret'})
        self.control.start(); self.fixture = CoordinatorFixture()
        self.client = self.new_client(); self.client.login('Admin', 'testpassword')
        self.token = next(c.value for c in self.client.cookies if c.name=='session')
        self.token_hash = hashlib.sha256(self.token.encode()).hexdigest()

    def tearDown(self):
        self.fixture.close(); self.control.stop()

    def new_client(self):
        return Client(f'127.0.0.1:{self.fixture.port}', local_control='isolated-controller-secret')

    def age(self, seconds):
        with server.connect() as c:
            c.execute('UPDATE local_admin_activity SET last_active=? WHERE token_hash=?', (time.time()-seconds, self.token_hash))

    def test_default_and_background_checks_do_not_extend_session(self):
        self.age(3500)
        policy = self.client.request('admin/controller-session', activity=False)
        self.assertEqual(policy['timeout_minutes'], 60)
        self.assertEqual(policy['user'], 'Admin')
        self.client.request('admin/update-connections', activity=False)
        self.client.request('admin/status', activity=False)
        self.assertEqual(policy['last_active'], self.client.request('admin/controller-session', activity=False)['last_active'])
        # Reloading the native client / server session cache cannot renew an idle login.
        with server.LOCK: server.SESSIONS.pop(self.token, None)
        restored = self.new_client(); restored.session_token = self.token
        self.assertEqual(restored.request('admin/controller-session', activity=False)['last_active'], policy['last_active'])
        self.age(3601)
        with self.assertRaises(ClientError) as error: restored.request('admin/status', activity=False)
        self.assertEqual(error.exception.status, 401)
        self.assertFalse(server.STOPPING); self.assertFalse(server.RESTART)
        self.assertEqual(self.fixture.call('state')[0], 200)

    def test_human_action_renews_valid_session_but_never_revives_expired_one(self):
        self.age(3500)
        self.client.request('admin/status')
        self.assertGreater(self.client.request('admin/controller-session', activity=False)['expires_at'], time.time()+3590)
        self.age(3601)
        with self.assertRaises(ClientError): self.client.request('admin/status')
        self.assertFalse(self.fixture.done.is_set())

    def test_policy_validation_revision_access_and_audit(self):
        self.assertEqual(self.fixture.call('admin/controller-session')[0], 403)
        self.assertEqual(self.fixture.call('admin/controller-session', {'timeout_minutes':20,'revision':0})[0], 403)
        for invalid in (0, 1441, True, '60', 1.5):
            with self.assertRaises(ClientError): self.client.request('admin/controller-session', {'timeout_minutes':invalid,'revision':0})
        result = self.client.request('admin/controller-session', {'timeout_minutes':20,'revision':0})
        self.assertEqual((result['timeout_minutes'], result['revision']), (20,1))
        with self.assertRaises(ClientError) as error:
            self.client.request('admin/controller-session', {'timeout_minutes':30,'revision':0})
        self.assertEqual(error.exception.status, 409)
        self.age(1201)
        with self.assertRaises(ClientError): self.client.request('admin/status', activity=False)
        with server.connect() as c:
            self.assertEqual(server.server_controller_settings(c)['timeout_minutes'],20)
            self.assertTrue(any('control panel sign-in timeout' in row['action'] for row in c.execute('SELECT * FROM audit')))

    def test_logout_revokes_only_controller_and_preserves_operating_server(self):
        with server.connect() as c:
            before = {table:[tuple(row) for row in c.execute('SELECT * FROM '+table)]
                      for table in ('users','jobs','receipts','receipt_profiles','vehicles')}
        self.client.request('logout', {}, activity=False)
        copy = self.new_client(); copy.session_token = self.token
        with self.assertRaises(ClientError): copy.request('admin/status')
        self.assertEqual(self.fixture.call('admin/status')[0], 200)
        self.assertFalse(self.fixture.done.is_set()); self.assertFalse(server.RESTART); self.assertFalse(server.STOPPING)
        with server.connect() as c:
            for table, rows in before.items(): self.assertEqual([tuple(row) for row in c.execute('SELECT * FROM '+table)], rows)

    def test_old_tokens_fail_closed_without_changing_existing_records(self):
        with server.connect() as c:
            # Existing legacy tokens have no activity record, so require a fresh login.
            c.execute('DELETE FROM local_admin_activity WHERE token_hash=?',(self.token_hash,))
        with self.assertRaises(ClientError): self.client.request('admin/status', activity=False)
        self.client.login('Admin', 'testpassword')
        self.assertEqual(self.client.request('admin/controller-session', activity=False)['timeout_minutes'],60)

    def test_migration_keeps_legacy_session_writes_compatible_with_rollback(self):
        with server.connect() as c:
            self.assertEqual(len(c.execute('PRAGMA table_info(local_admin_sessions)').fetchall()),3)
            c.execute('INSERT INTO local_admin_sessions VALUES(?,?,?)',('legacy-token','Admin',server.updater.current()))
            c.execute('INSERT INTO local_admin_activity VALUES(?,?)',('legacy-token',time.time()))
            c.execute('DELETE FROM local_admin_sessions WHERE token_hash=?',('legacy-token',))
            self.assertIsNone(c.execute('SELECT 1 FROM local_admin_activity WHERE token_hash=?',('legacy-token',)).fetchone())


if __name__=='__main__': unittest.main()
