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
        self.preset()
        with server.connect() as c:
            c.execute('INSERT INTO photos VALUES(?,?,?)', (self.job_id, 0, b'test-only-photo'))
            before = {name:[tuple(r) for r in c.execute('SELECT * FROM '+name)] for name in ('jobs','photos','audit','dispatch_sms_messages','dispatch_sms_presets','dispatch_sms_settings')}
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

    def preview(self, event, **extra):
        code, info = self.f.call('dispatch-notifications/preview', dict(job_id=self.job_id, event=event, **extra))
        self.assertEqual(code, 200, info)
        return info

    def reviewed_send(self, info, key='reviewed-request-0001', **extra):
        payload = dict(event=info['event'], message_version=info['message_version'],
                       resend=info['confirmation_required'], confirm_id=info['confirm_id'])
        payload.update(extra)
        return self.send(key, **payload)

    def preset(self, name='Arrival delayed', message='Hi {customer}, your {type} is delayed.'):
        code, info = self.f.call('dispatch-notifications/presets', dict(action='add', name=name, message=message))
        self.assertEqual(code, 200, info)
        return next(p for p in info['presets'] if p['name'] == name)

    def test_both_automatic_messages_once_across_toggles_restart_and_wording_changes(self):
        self.enable()
        for milestone in ('In Route / In Progress', 'Completed'):
            self.assertEqual(self.status(milestone)[0], 200)
            self.assertTrue(server.dispatch_sms_process_one())
        self.enable(on_way_message='Changed wording for {customer}', completed_message='A new thank you, {customer}')
        server.init()
        with patch.object(server, 'STOPPING', True):
            server.dispatch_sms_worker()
        for _ in range(3):
            for milestone in ('Scheduled', 'In Route / In Progress', 'Completed'):
                self.assertEqual(self.status(milestone)[0], 200)
                self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(self.sender.send.call_count, 2)
        self.assertEqual([(x['event'], x['mode']) for x in self.entries()], [('on_way', 'automatic'), ('completed', 'automatic')])

    def test_failed_automatic_attempt_is_not_retried_by_status_changes(self):
        self.enable()
        self.sender.send.side_effect = TimeoutError('test-only')
        self.status('In Route / In Progress');server.dispatch_sms_process_one()
        self.status('Completed')
        self.status('Scheduled');server.dispatch_sms_process_one()  # completion text now stale
        self.assertEqual([x['status'] for x in self.entries()], ['unknown', 'failed'])
        for milestone in ('In Route / In Progress', 'Completed'):
            self.status(milestone)
        self.assertEqual(len(self.entries()), 2)
        self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(self.sender.send.call_count, 1)

    def test_completed_snapshot_manual_thank_you_confirmation_and_retry(self):
        self.enable();self.status('Completed');server.dispatch_sms_process_one()
        info = self.snapshot()
        self.assertEqual(info['title'], 'Text Thank You')
        self.assertEqual(info['event'], 'completed')
        self.assertIn('is complete', info['message'])
        self.assertTrue(info['confirmation_required'])
        self.assertEqual(self.reviewed_send(info, resend=False)[0], 409)
        self.assertEqual(self.reviewed_send(info)[0], 200)
        self.assertEqual(self.reviewed_send(info)[0], 200)
        self.assertEqual(len(self.entries()), 2)
        self.assertEqual(self.entries()[1]['event'], 'completed')
        self.assertTrue(server.dispatch_sms_process_one())
        self.status('Scheduled')
        self.assertEqual(self.reviewed_send(info, key='another-request-0001')[0], 409)
        self.status('Completed');self.assertFalse(server.dispatch_sms_process_one())

    def test_preset_crud_stale_preview_and_history_survive_deletion(self):
        p = self.preset()
        event = 'preset:'+p['id']
        info = self.preview(event)
        self.assertEqual(info['message'], 'Hi Sample Customer, your pickup is delayed.\n\n'+server.DISPATCH_SMS_CONTACT_NOTE)
        updated = dict(p, action='edit', message='Hi {customer}, we will arrive a little later for your {type}.')
        self.assertEqual(self.f.call('dispatch-notifications/presets', updated)[0], 200)
        self.assertEqual(self.reviewed_send(info)[0], 409)  # must review changed wording
        info = self.preview(event)
        self.assertEqual(self.reviewed_send(info)[0], 200)
        self.assertEqual(self.f.call('dispatch-notifications/presets', dict(p, action='delete'))[0], 409)
        self.assertEqual(self.f.call('dispatch-notifications/presets', dict(p, revision=2, action='delete'))[0], 200)
        self.assertEqual(self.f.call('dispatch-notifications/preview', dict(job_id=self.job_id, event=event))[0], 409)
        # A retry of the already-accepted send remains safe even after preset deletion.
        self.assertEqual(self.reviewed_send(info)[0], 200)
        self.assertEqual(self.reviewed_send(info, key='another-request-0001')[0], 409)
        server.init();server.dispatch_sms_process_one()
        self.assertEqual(self.entries()[0]['message'], info['message'])
        self.assertEqual(self.sender.send.call_count, 1)
        replacement = self.preset()
        self.assertNotEqual(replacement['id'], p['id'])

    def test_preset_only_preview_permissions_and_duplicate_guard(self):
        p=self.preset();event='preset:'+p['id']
        for endpoint in ('preview', 'send'):
            self.assertEqual(self.f.call('dispatch-notifications/'+endpoint, dict(job_id=self.job_id, event='custom', custom_message='Driver-written message'))[0], 400)
        info = self.preview(event)
        self.assertEqual(self.entries(), [])  # preview is never a send
        self.assertEqual(self.reviewed_send(info, custom_message='Ignored attempt to replace the preset')[0], 200)
        self.assertEqual(self.entries()[0]['message'],info['message'])
        self.assertEqual(self.reviewed_send(info)[0], 200)
        self.assertEqual(self.reviewed_send(info, key='another-request-0001')[0], 409)
        server.dispatch_sms_process_one()
        again = self.preview(event)
        self.assertTrue(again['confirmation_required'])
        self.assertEqual(self.reviewed_send(again, key='another-request-0001', resend=False)[0], 409)
        self.assertEqual(self.reviewed_send(again, key='another-request-0001')[0], 200)
        other=self.preset('At the door','Our team is at your door.')
        self.assertFalse(self.preview('preset:'+other['id'])['confirmation_required'])
        employee = self.f.client('preset-permissions')
        self.f.call('login', dict(name='Employee', password='testpassword'), employee)
        grants = {key:False for key in server.PERMISSIONS}
        self.f.call('admin/permissions', dict(name='Employee', grants=grants, can_create=False, see_requests=False))
        for endpoint in ('preview', 'send', 'presets'):
            self.assertEqual(self.f.call('dispatch-notifications/'+endpoint, dict(job_id=self.job_id, event=event), employee)[0], 403)
        grants.update(view_schedule=True, text_contacts=True)
        self.f.call('admin/permissions', dict(name='Employee', grants=grants, can_create=False, see_requests=False))
        code, preview = self.f.call('dispatch-notifications/preview', dict(job_id=self.job_id, event='preset:'+other['id']), employee)
        self.assertEqual(code, 200)
        self.assertEqual(self.f.call('dispatch-notifications/send', dict(job_id=self.job_id, revision=preview['revision'], event=preview['event'], message_version=preview['message_version'], request_id='driver-request-00001'), employee)[0], 200)
        self.assertEqual(self.f.call('dispatch-notifications/presets', client=employee)[0], 403)
        self.assertEqual(self.f.call('dispatch-notifications/preview', dict(job_id=self.job_id,event='custom',custom_message='Not allowed'), employee)[0],400)

    def test_manual_other_messages_do_not_consume_automatic_milestones(self):
        self.enable();p=self.preset()
        self.assertEqual(self.reviewed_send(self.preview('preset:'+p['id']), key='preset-request-00001')[0], 200)
        server.dispatch_sms_process_one()
        for milestone in ('In Route / In Progress', 'Completed'):
            self.status(milestone);server.dispatch_sms_process_one()
        self.assertEqual(self.sender.send.call_count, 3)
        self.assertEqual(len([x for x in self.entries() if x['mode']=='automatic']), 2)
        self.assertEqual(self.reviewed_send(self.preview('completed'), key='preset-request-00001')[0], 409)

    def test_contact_note_added_once_without_rewriting_saved_templates(self):
        self.enable();saved=self.f.call('dispatch-notifications/settings')[1]['settings']
        for milestone in ('In Route / In Progress','Completed'):
            self.status(milestone)
            info=self.snapshot()
            self.assertTrue(info['message'].endswith(server.DISPATCH_SMS_CONTACT_NOTE))
            self.assertEqual(self.entries()[-1]['message'],info['message'])
            server.dispatch_sms_process_one()
            self.assertEqual(self.sender.send.call_args[0][0]['message'],info['message'])
        self.assertEqual(self.f.call('dispatch-notifications/settings')[1]['settings'],saved)
        text='Prewritten message.\n\n'+server.DISPATCH_SMS_CONTACT_NOTE
        p=self.preset(message=text);info=self.preview('preset:'+p['id'])
        self.assertEqual(info['message'],text)
        self.assertEqual(self.f.call('dispatch-notifications/presets')[1]['presets'][0]['message'],text)

    def test_previous_custom_history_retained_but_queued_custom_cannot_send(self):
        p=self.preset();info=self.preview('preset:'+p['id']);self.reviewed_send(info)
        with server.connect() as c:
            c.execute("UPDATE dispatch_sms_messages SET event='custom',message='Historical custom wording'")
        historical=self.entries();server.init();self.assertEqual(self.entries(),historical)
        self.assertTrue(server.dispatch_sms_process_one());self.sender.send.assert_not_called()
        self.assertEqual(self.entries()[0]['message'],'Historical custom wording')
        self.assertEqual(self.entries()[0]['status'],'failed')
        self.assertIn('Custom texting is unavailable',self.entries()[0]['detail'])
        # Older accepted records remain available for reports, without being resent.
        with server.connect() as c:c.execute("UPDATE dispatch_sms_messages SET status='accepted'")
        historical=self.entries();server.init();self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(self.entries(),historical)

    def test_older_queued_text_requires_review_of_contact_instructions(self):
        p=self.preset();info=self.preview('preset:'+p['id']);self.reviewed_send(info)
        with server.connect() as c:c.execute("UPDATE dispatch_sms_messages SET message='Previously reviewed wording'")
        server.dispatch_sms_process_one();self.sender.send.assert_not_called()
        self.assertEqual(self.entries()[0]['message'],'Previously reviewed wording')
        self.assertEqual(self.entries()[0]['status'],'failed')
        current=self.preview('preset:'+p['id'])
        self.assertEqual(self.reviewed_send(current,key='new-reviewed-request-01')[0],200)
        server.dispatch_sms_process_one();self.assertEqual(self.sender.send.call_count,1)
        self.assertTrue(self.sender.send.call_args[0][0]['message'].endswith(server.DISPATCH_SMS_CONTACT_NOTE))

    def test_preset_validation_and_customer_phone_recheck(self):
        p=self.preset()
        for fields in ({'name':''}, {'name':'x'*81}, {'message':'{unsupported}'}, {'message':''}):
            self.assertEqual(self.f.call('dispatch-notifications/presets', dict(p, action='edit', **fields))[0], 400)
        self.assertEqual(self.f.call('dispatch-notifications/presets', dict(p, action='add'))[0], 400)
        info=self.preview('preset:'+p['id'])
        self.assertEqual(self.reviewed_send(info)[0], 200)
        self.f.call('save', dict(self.job(), phone='2285550101'))
        server.dispatch_sms_process_one()
        self.assertEqual(self.entries()[0]['status'], 'failed')
        self.sender.send.assert_not_called()


if __name__ == '__main__':
    unittest.main()
