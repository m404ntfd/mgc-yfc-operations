"""Cancellation saves and SMS use isolated records and a fake transport only."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch
import server
from test_update_coordination import CoordinatorFixture


class CancellationTests(unittest.TestCase):
    def setUp(self):
        self.f = CoordinatorFixture()
        self.addCleanup(self.f.close)
        self.sender = Mock()
        self.sender.send.return_value = {'accepted': True, 'reference': 'synthetic-cancel'}
        self.provider = patch.object(server, 'dispatch_sms_service', return_value=self.sender)
        self.provider.start()
        self.addCleanup(self.provider.stop)
        self.f.call('vehicle', {'name': 'Test truck'})
        self.data = dict(type='Pickup', customer='Test Customer', phone='2285550100',
                         address='Synthetic address', items='Test items', vehicle='Test truck',
                         start='2099-06-01T09:07', end='2099-06-01T10:53',
                         staff='Employee', staffNames=['Employee'], notes='Preserve this', status='Scheduled')
        self.assertEqual(self.f.call('save', self.data)[0], 200)
        self.ident = self.f.call('state')[1]['jobs'][0]['id']
        self.configure(canceled_enabled=True)

    def configure(self, **changes):
        settings = self.f.call('dispatch-notifications/settings')[1]['settings']
        settings.update(changes)
        code, value = self.f.call('dispatch-notifications/settings', settings)
        self.assertEqual(code, 200, value)
        return value['settings']

    def job(self):
        state = self.f.call('state')[1]
        return next(job for job in state['jobs']+state.get('requests',[]) if job['id'] == self.ident)

    def rows(self, table):
        with server.connect() as c:
            return [dict(row) for row in c.execute('SELECT * FROM '+table)]

    def status(self, value='Canceled', reason=None):
        data = dict(id=self.ident, revision=self.job()['revision'], status=value)
        if reason is not None:
            data['cancellation_reason'] = reason
        return self.f.call('status', data)

    def test_reason_prompt_is_transactional_and_both_paths_require_it(self):
        before = {table: self.rows(table) for table in ('jobs','audit','photos','dispatch_sms_messages','dispatch_sms_first_canceled')}
        for reason in (None, 'invalid', []):
            code, result = self.status(reason=reason)
            self.assertEqual(code, 409, result)
            self.assertTrue(result['cancellation_reason_required'])
            self.assertEqual([option['label'] for option in result['cancellation_options']],
                             ['Customer Requested Cancel', 'Canceled by Store'])
            self.assertNotEqual(*[option['message'] for option in result['cancellation_options']])
        self.assertEqual(self.f.call('save', dict(self.job(), status='Canceled'))[0], 409)
        for table, rows in before.items():
            self.assertEqual(self.rows(table), rows, table)
        self.sender.send.assert_not_called()
        code, result = self.f.call('save', dict(self.job(), status='Canceled', cancellation_reason='customer'))
        self.assertEqual(code, 200, result)
        row = self.rows('dispatch_sms_messages')[0]
        self.assertEqual((row['event'], row['mode'], row['status']), ('canceled','automatic','queued'))
        self.assertIn('as you requested', row['message'])
        self.assertIn('pickup', row['message'])
        self.assertEqual(self.rows('dispatch_sms_first_canceled')[0]['reason'], 'customer')
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertEqual(self.sender.send.call_count, 1)
        self.assertEqual(self.rows('dispatch_sms_messages')[0]['status'], 'accepted')
        for field in ('start','end','staffNames','notes','address','items'):
            self.assertEqual(self.job()[field], self.data[field])

    def test_shared_once_only_limit_survives_toggle_restart_and_other_reason(self):
        self.assertEqual(self.status(reason='store')[0], 200)
        self.assertIn('we are sorry', self.rows('dispatch_sms_messages')[0]['message'])
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertEqual(self.f.call('save', dict(self.job(), notes='Intentional edit', cancellation_reason='customer'))[0], 200)
        for status in ('Scheduled','Canceled','Scheduled','Canceled'):
            self.assertEqual(self.status(status, 'customer')[0], 200)
        server.init()
        self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(len(self.rows('dispatch_sms_messages')), 1)
        self.assertEqual(self.rows('dispatch_sms_first_canceled')[0]['reason'], 'store')
        self.assertEqual(self.sender.send.call_count, 1)

    def test_concurrent_cancel_has_one_winner_and_one_message(self):
        data = dict(id=self.ident, revision=self.job()['revision'], status='Canceled')
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda reason:self.f.call('status',dict(data,cancellation_reason=reason)), ('customer','store')))
        self.assertEqual(sorted(code for code,_ in results), [200,409])
        self.assertEqual(len(self.rows('dispatch_sms_messages')), 1)
        self.assertEqual(len(self.rows('dispatch_sms_first_canceled')), 1)

    def test_disabled_first_cancellation_is_consumed_without_later_retroactive_text(self):
        self.configure(canceled_enabled=False)
        self.assertEqual(self.status(reason='customer')[0], 200)
        self.configure(canceled_enabled=True)
        self.assertEqual(self.status('Scheduled')[0], 200)
        self.assertEqual(self.status(reason='store')[0], 200)
        self.assertEqual(self.rows('dispatch_sms_messages'), [])
        self.sender.send.assert_not_called()

    def test_failed_unknown_and_changed_status_are_not_automatically_retried(self):
        self.sender.send.side_effect = TimeoutError('Simulated uncertain send')
        self.assertEqual(self.status(reason='store')[0], 200)
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertEqual(self.rows('dispatch_sms_messages')[0]['status'], 'unknown')
        self.status('Scheduled'); self.status(reason='customer')
        self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(self.sender.send.call_count, 1)
        # An explicit resend remains possible, with normal duplicate warnings.
        code, info = self.f.call('dispatch-notifications/preview',dict(job_id=self.ident,event='canceled'))
        self.assertEqual(code,200,info)
        data = dict(job_id=self.ident,event='canceled',revision=info['revision'],message_version=info['message_version'],request_id='manual-cancel-test-001')
        self.assertEqual(self.f.call('dispatch-notifications/send',data)[0],409)
        data.update(resend=True,confirm_id=info['confirm_id'])
        self.assertEqual(self.f.call('dispatch-notifications/send',data)[0],200)
        self.status('Scheduled')
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertEqual(self.rows('dispatch_sms_messages')[-1]['status'],'failed')
        self.assertEqual(self.sender.send.call_count,1)

    def test_invalid_phone_consumes_attempt_and_service_off_does_not_send(self):
        self.assertEqual(self.f.call('save',dict(self.job(),phone='not a number',status='Canceled',cancellation_reason='customer'))[0],200)
        self.assertEqual(self.rows('dispatch_sms_messages')[0]['status'],'failed')
        self.assertEqual(self.f.call('save',dict(self.job(),phone='2285550100'))[0],200)
        self.status('Scheduled');self.status(reason='store')
        self.assertFalse(server.dispatch_sms_process_one())
        self.sender.send.assert_not_called()

    def test_upgrade_marks_old_cancellations_without_rewriting_records(self):
        with server.connect() as c:
            body = dict(self.data,status='Canceled')
            c.execute('UPDATE jobs SET body=? WHERE id=?',(json.dumps(body),self.ident))
            c.execute('INSERT INTO photos VALUES(?,?,?)',(self.ident,0,b'synthetic attachment'))
            c.execute('DROP TABLE dispatch_sms_first_canceled')
        before = {table:self.rows(table) for table in ('jobs','photos','audit')}
        server.init();server.init()
        for table,rows in before.items():self.assertEqual(self.rows(table),rows,table)
        self.assertEqual(self.rows('dispatch_sms_first_canceled')[0]['reason'],'legacy')
        self.assertEqual(self.status()[0],200)
        self.status('Scheduled');self.status(reason='customer')
        self.assertEqual(self.rows('dispatch_sms_messages'),[])

    def test_templates_preserved_by_older_office_and_explicit_setting_respected(self):
        settings = self.configure(canceled_customer_message='Requested by {customer}: {type} on {date} at {time} canceled.',
                                  canceled_store_message='Store cancellation for {customer}: {type}.')
        old = {key:value for key,value in settings.items() if not key.startswith('canceled_')}
        code,value=self.f.call('dispatch-notifications/settings',old)
        self.assertEqual(code,200,value)
        for key in ('canceled_enabled','canceled_customer_message','canceled_store_message'):
            self.assertEqual(value['settings'][key],settings[key])
        with server.connect() as c:
            saved = dict(old,on_way_enabled=True)
            c.execute('UPDATE dispatch_sms_settings SET body=?',(json.dumps(saved),))
            self.assertTrue(server.dispatch_sms_settings(c)['canceled_enabled'])
        self.configure(canceled_enabled=False)
        self.assertFalse(self.f.call('dispatch-notifications/settings')[1]['settings']['canceled_enabled'])

    def test_request_cancellation_and_new_canceled_delivery(self):
        # Pending requests may not have confirmed dates or assigned staff.
        with server.connect() as c:
            body=dict(self.data,status='Requested',request=True,requestedBy='Admin',start='',end='')
            c.execute('UPDATE jobs SET body=? WHERE id=?',(json.dumps(body),self.ident))
        self.assertEqual(self.status()[0],409)
        self.assertEqual(self.status(reason='customer')[0],200)
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertTrue(self.job()['request'])
        data=dict(self.data,type='Delivery',status='Canceled',cancellation_reason='store')
        self.assertEqual(self.f.call('save',data)[0],200)
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertIn('delivery',self.rows('dispatch_sms_messages')[-1]['message'])
        self.assertEqual(self.sender.send.call_count,2)

    def test_permission_checks_precede_prompt_and_cannot_be_bypassed_by_reason(self):
        employee=self.f.client('restricted')
        self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.assertEqual(self.f.call('workforce/punch',dict(action='in'),employee)[0],200)
        grants={key:key in ('view_schedule','create_appointments','edit_appointments','update_status') for key in server.PERMISSIONS}
        self.assertEqual(self.f.call('admin/permissions',dict(name='Employee',grants=grants,can_create=True,see_requests=False))[0],200)
        before=self.job()
        for reason in (None,'store'):
            code,result=self.f.call('status',dict(id=self.ident,revision=before['revision'],status='Canceled',cancellation_reason=reason),employee)
            self.assertEqual(code,403,result)
            self.assertNotIn('cancellation_options',result)
            self.assertEqual(self.f.call('save',dict(before,status='Canceled',cancellation_reason=reason),employee)[0],403)
            self.assertEqual(self.f.call('save',dict(self.data,status='Canceled',cancellation_reason=reason),employee)[0],403)
        self.assertEqual(self.job(),before)
        self.assertEqual(self.rows('dispatch_sms_messages'),[])
        self.assertEqual(self.rows('dispatch_sms_first_canceled'),[])


if __name__ == '__main__':
    unittest.main()
