"""Isolated dispatch SMS tests: no real customer data or external messages."""
import json
import sqlite3
import time
import unittest
from unittest.mock import Mock, patch
import server
from test_update_coordination import CoordinatorFixture


class DispatchNotificationsTests(unittest.TestCase):
    def setUp(self):
        self.f = CoordinatorFixture()
        self.sender = Mock()
        self.sender.send.return_value = {'accepted': True, 'reference': 'test-only-reference'}
        self.provider = patch.object(server, 'dispatch_sms_service', return_value=self.sender)
        self.provider.start()
        self.addCleanup(self.provider.stop)
        self.addCleanup(self.f.close)
        self.assertEqual(self.f.call('vehicle', {'name': 'Test truck'})[0], 200)
        self.job_data = dict(type='Pickup', customer='Sample Customer', phone='(228) 555-0100',
                             address='Test address', items='Test box', vehicle='Test truck',
                             start='2099-06-01T09:00', end='2099-06-01T10:00', staff='', notes='Keep this note', status='Scheduled')
        self.assertEqual(self.f.call('save', self.job_data)[0], 200)
        self.job_id = self.job()['id']

    def job(self):
        return self.f.call('state')[1]['jobs'][0]

    def enable(self, **extra):
        config = self.f.call('dispatch-notifications/settings')[1]['settings']
        code, value = self.f.call('dispatch-notifications/settings', dict(config, on_way_enabled=True, completed_enabled=True, **extra))
        self.assertEqual(code, 200, value)

    def status(self, status, revision=None):
        job = self.job()
        return self.f.call('status', dict(id=job['id'], revision=job['revision'] if revision is None else revision, status=status))

    def entries(self):
        with server.connect() as c:
            return [dict(x) for x in c.execute('SELECT * FROM dispatch_sms_messages ORDER BY rowid')]

    def snapshot(self):
        return self.f.call('dispatch-notifications/message?job_id='+self.job_id)[1]

    def send(self, key='manual-test-request-001', **extra):
        return self.f.call('dispatch-notifications/send', dict(job_id=self.job_id, revision=self.job()['revision'], request_id=key, **extra))

    def test_defaults_save_templates_and_no_backfill(self):
        with patch.object(server, 'dispatch_sms_service', return_value=None):
            config = self.f.call('dispatch-notifications/settings')[1]
            self.assertFalse(config['service_ready'])
            settings = config['settings']
            self.assertFalse(settings['on_way_enabled'])
            self.assertEqual(self.f.call('dispatch-notifications/settings', dict(settings, on_way_enabled=True))[0], 400)
            self.assertEqual(self.f.call('dispatch-notifications/settings', dict(settings, on_way_message='Hi {customer}, your {type} is next.'))[0], 200)
            self.assertEqual(self.send()[0], 409)
        self.assertEqual(self.status('Completed')[0], 200)
        self.enable()
        server.init()
        self.assertEqual(self.entries(), [])
        self.assertEqual(self.status('Completed')[0], 200)
        self.assertEqual(self.entries(), [])
        self.sender.send.assert_not_called()

    def test_status_send_duplicate_guard_and_completion(self):
        self.enable()
        original = self.job()
        self.assertEqual(self.status('In Route / In Progress')[0], 200)
        self.assertEqual(len(self.entries()), 1)
        self.assertEqual(self.entries()[0]['status'], 'queued')
        self.sender.send.assert_not_called()  # status request never sends inline
        self.assertEqual(self.status('Completed', original['revision'])[0], 409)
        self.assertEqual(len(self.entries()), 1)
        self.assertEqual(self.send()[0], 409)  # cannot duplicate a queued text
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertEqual(self.entries()[0]['status'], 'accepted')
        self.assertEqual(self.sender.send.call_args[0][0]['phone'], '+12285550100')
        self.assertIn('scheduled pickup', self.sender.send.call_args[0][0]['message'])
        self.assertEqual(self.status('Scheduled')[0], 200)
        self.assertEqual(self.status('In Route / In Progress')[0], 200)
        self.assertEqual(len(self.entries()), 1)
        self.assertEqual(self.status('Completed')[0], 200)
        self.assertEqual(self.entries()[1]['event'], 'completed')
        server.dispatch_sms_process_one()
        self.assertEqual(self.sender.send.call_count, 2)
        self.assertEqual(self.job()['notes'], original['notes'])
        self.assertEqual(self.job()['id'], original['id'])

    def test_edit_status_also_sends_and_manual_first_prevents_auto_duplicate(self):
        self.enable()
        self.assertEqual(self.send()[0], 200)
        server.dispatch_sms_process_one()
        self.assertEqual(self.f.call('save', dict(self.job(), status='In Route / In Progress'))[0], 200)
        self.assertEqual(len(self.entries()), 1)
        self.assertEqual(self.f.call('save', dict(self.job(), status='Completed'))[0], 200)
        self.assertEqual(len(self.entries()), 2)

    def test_resend_confirmation_and_lost_response_idempotency(self):
        self.enable()
        self.status('In Route / In Progress')
        server.dispatch_sms_process_one()
        info = self.snapshot()
        self.assertTrue(info['confirmation_required'])
        self.assertEqual(self.send()[0], 409)
        self.assertEqual(self.send(resend=True, confirm_id='stale')[0], 409)
        self.assertEqual(self.send(resend=True, confirm_id=info['confirm_id'])[0], 200)
        self.assertEqual(self.send(resend=True, confirm_id=info['confirm_id'])[0], 200)
        self.assertEqual(len(self.entries()), 2)
        self.assertEqual(self.send('manual-test-request-002', resend=True, confirm_id=info['confirm_id'])[0], 409)
        server.dispatch_sms_process_one()
        self.assertEqual(self.send()[0], 200)
        self.assertEqual(self.sender.send.call_count, 2)

    def test_invalid_number_and_ambiguous_network_failures_keep_status(self):
        self.enable()
        self.assertEqual(self.f.call('save', dict(self.job(), phone='555-0100'))[0], 200)
        self.assertEqual(self.status('In Route / In Progress')[0], 200)
        self.assertEqual(self.entries()[0]['status'], 'failed')
        self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(self.job()['status'], 'In Route / In Progress')
        self.assertEqual(self.f.call('save', dict(self.job(), phone='2285550100'))[0], 200)
        self.assertEqual(self.send()[0], 200)
        self.sender.send.side_effect = TimeoutError('never leak provider secrets')
        server.dispatch_sms_process_one()
        self.assertEqual(self.entries()[1]['status'], 'unknown')
        self.assertNotIn('provider secrets', self.entries()[1]['detail'])
        self.assertFalse(server.dispatch_sms_process_one())
        self.assertTrue(self.snapshot()['confirmation_required'])
        self.assertEqual(self.job()['status'], 'In Route / In Progress')

    def test_queue_canceled_when_stale_phone_changes_or_setting_disabled(self):
        self.enable()
        self.status('In Route / In Progress')
        self.f.call('save', dict(self.job(), phone='2285550101'))
        server.dispatch_sms_process_one()
        self.assertEqual(self.entries()[0]['status'], 'failed')
        self.send()
        self.status('Canceled')
        server.dispatch_sms_process_one()
        self.assertEqual(self.entries()[1]['status'], 'failed')
        self.sender.send.assert_not_called()

    def test_restart_marks_inflight_unknown_without_resending(self):
        self.enable()
        self.status('In Route / In Progress')
        with server.connect() as c:
            c.execute("UPDATE dispatch_sms_messages SET status='sending'")
        # Schema initialization must not alter message history, even in-flight.
        server.init()
        self.assertEqual(self.entries()[0]['status'], 'sending')
        with patch.object(server, 'STOPPING', True):
            server.dispatch_sms_worker()
        self.assertEqual(self.entries()[0]['status'], 'unknown')
        self.assertFalse(server.dispatch_sms_process_one())
        self.sender.send.assert_not_called()

    def test_permissions_and_template_validation(self):
        employee = self.f.client('x')
        self.f.call('login', dict(name='Employee', password='testpassword'), employee)
        self.assertEqual(self.f.call('dispatch-notifications/settings', client=employee)[0], 403)
        grants = {key: key == 'manage_dispatch_notifications' for key in server.PERMISSIONS}
        self.f.call('admin/permissions', dict(name='Employee', grants=grants, can_create=False, see_requests=False))
        self.assertEqual(self.f.call('dispatch-notifications/settings', client=employee)[0], 200)
        self.assertEqual(self.f.call('dispatch-notifications/message?job_id='+self.job_id, client=employee)[0], 403)
        self.assertEqual(self.f.call('dispatch-notifications/send', dict(job_id=self.job_id), employee)[0], 403)
        settings = self.f.call('dispatch-notifications/settings')[1]['settings']
        for text in ('', '{unknown}', '{customer.__class__}', 'x'*1001):
            self.assertEqual(self.f.call('dispatch-notifications/settings', dict(settings, on_way_message=text))[0], 400)
        self.assertEqual(self.f.call('dispatch-notifications/settings', dict(settings, revision=-1))[0], 409)

    def test_additive_migration_and_backup_preserve_job_photos_and_sms_history(self):
        self.enable()
        self.status('In Route / In Progress')
        server.dispatch_sms_process_one()
        with server.connect() as c:
            c.execute('INSERT INTO photos VALUES(?,?,?)', (self.job_id, 0, b'test-only-photo'))
            before = {name:[tuple(r) for r in c.execute('SELECT * FROM '+name)] for name in ('jobs','photos','audit','dispatch_sms_messages')}
            backup = sqlite3.connect(':memory:')
        with server.connect() as c:
            c.backup(backup)
        server.init()
        with server.connect() as c:
            for name, records in before.items():
                self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM '+name)], records)
                self.assertEqual(backup.execute('SELECT * FROM '+name).fetchall(), records)
        backup.close()
        self.assertEqual(self.f.call('delete', self.job())[0], 200)
        self.assertEqual(len(self.entries()), 1)  # retained with historical job ID


if __name__ == '__main__':
    unittest.main()
