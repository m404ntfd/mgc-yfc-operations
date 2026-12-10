"""Appointment email tests use isolated data and mocked SMTP, never customer mail."""
import json
import sqlite3
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

import server
from test_update_coordination import CoordinatorFixture


class AppointmentEmailTests(unittest.TestCase):
    def setUp(self):
        self.f = CoordinatorFixture()
        self.addCleanup(self.f.close)
        for context in (patch.dict(server.os.environ, {'COASTYOUTH_GMAIL_APP_PASSWORD': 'fixture-only'}),
                        patch.object(server, 'customer_smtp')):
            value = context.start()
            self.addCleanup(context.stop)
            if isinstance(value, Mock): self.smtp = value
        self.assertEqual(self.f.call('vehicle', {'name': 'Test truck'})[0], 200)
        self.data = dict(type='Pickup', customer='Test Customer', phone='2285550100',
                         email='customer@example.test', address='123 Synthetic Street',
                         items='Test items', vehicle='Test truck', staff='Employee',
                         staffNames=['Employee'], start='2099-06-01T09:00', end='2099-06-01T10:00',
                         status='Scheduled', notes='PRIVATE INTERNAL NOTES')
        self.configure(enabled=True, sender='sender@example.test')

    def configure(self, **changes):
        settings = self.f.call('pos/customer-settings')[1]['email']
        code, result = self.f.call('pos/customer-settings-save',
                                   dict(settings, **changes, kind='email', request=uuid.uuid4().hex))
        self.assertEqual(code, 200, result)

    def create(self, **changes):
        before = {r['id'] for r in self.f.call('state')[1]['jobs']}
        code, result = self.f.call('save', dict(self.data, **changes))
        self.assertEqual(code, 200, result)
        self.ident = next(r['id'] for r in self.f.call('state')[1]['jobs'] if r['id'] not in before)
        return self.job()

    def job(self):
        state = self.f.call('state')[1]
        return next(j for j in state['jobs']+state['requests'] if j['id'] == self.ident)

    def status(self, status, **more):
        code, result = self.f.call('status', dict(id=self.ident, revision=self.job()['revision'], status=status, **more))
        self.assertEqual(code, 200, result)

    def rows(self, table='customer_delivery'):
        with server.connect() as c:
            return [dict(r) for r in c.execute('SELECT * FROM '+table)]

    def send(self):
        for _ in range(10): server.customer_delivery_tick()

    def test_all_statuses_send_once_with_appointment_details_and_matching_survey(self):
        with server.connect() as c:
            c.execute('INSERT INTO appointment_survey_settings VALUES(1,1,?)',
                      (json.dumps(dict(server.SURVEY_DEFAULTS, enabled=True)),))
        self.create()
        for status in ('Scheduled','In Route / In Progress','Completed','Canceled'):
            self.status(status, **({'cancellation_reason':'customer'} if status=='Canceled' else {}))
            self.send()
            self.assertEqual(self.f.call('save', self.job())[0], 200)
            self.send()
        self.assertEqual(self.smtp.call_count, 4)
        self.assertEqual({r['kind'] for r in self.rows()}, {'appointment_'+e for e in server.CUSTOMER_STATUS_EMAILS})
        for call in self.smtp.call_args_list:
            self.assertEqual(call.args[2], 'customer@example.test')
            for detail in ('Test Customer','123 Synthetic Street','06/01/2099','9:00 AM'):
                self.assertIn(detail, call.args[4])
            self.assertNotIn('PRIVATE INTERNAL', call.args[4])
        invitation = self.rows('appointment_surveys')[0]
        self.assertIn(server.SURVEY_LINK_BASE+invitation['token'], self.smtp.call_args_list[2].args[4])
        self.assertEqual(json.loads(invitation['snapshot'])['email'], 'customer@example.test')
        with server.connect() as c:
            text = server.survey_thank_you(c, self.ident, dict(self.data, status='Completed'))
            self.assertIn(invitation['token'], text)
        for status in ('Scheduled','In Route / In Progress','Completed','Canceled'):
            self.status(status, cancellation_reason='store')
            self.send()
        self.assertEqual(self.smtp.call_count, 4)
        server.init()
        self.send()
        self.assertEqual(self.smtp.call_count, 4)

    def test_on_way_email_is_independent_of_sms_failure_and_landline(self):
        self.create(phone='2285550101')
        self.send()
        settings=self.f.call('dispatch-notifications/settings')[1]['settings']
        with patch.object(server,'dispatch_sms_service') as transport:
            transport.return_value.send.side_effect=RuntimeError('Synthetic SMS failure')
            code,result=self.f.call('dispatch-notifications/settings', dict(settings,on_way_enabled=True))
            self.assertEqual(code,200,result)
            self.status('In Route / In Progress')
            server.dispatch_sms_process_one()
        self.send()
        self.assertEqual(self.smtp.call_count,2)
        self.assertIn('on the way',self.smtp.call_args.args[4])
        self.assertEqual(self.rows()[-1]['status'],'sent')

    def test_cancel_reason_rolls_back_and_uses_the_first_reason(self):
        self.create(); self.send()
        before={table:self.rows(table) for table in ('jobs','audit','customer_delivery','reservation_status_emails')}
        code,result=self.f.call('status',dict(id=self.ident,revision=self.job()['revision'],status='Canceled'))
        self.assertEqual(code,409,result)
        for table,rows in before.items():self.assertEqual(self.rows(table),rows)
        self.assertEqual(self.f.call('save',dict(self.job(),status='Canceled',cancellation_reason='store'))[0],200)
        self.send()
        self.assertIn('we are sorry',self.smtp.call_args.args[4])
        self.status('Scheduled'); self.status('Canceled',cancellation_reason='customer'); self.send()
        self.assertEqual(self.smtp.call_count,2)

    def test_missing_email_and_disabled_status_do_not_replay(self):
        self.create(email=''); self.send()
        self.assertEqual(self.rows()[0]['status'],'skipped')
        self.smtp.assert_not_called()
        self.assertEqual(self.f.call('save',dict(self.job(),email='later@example.test'))[0],200)
        self.configure(on_way_enabled=False)
        self.status('In Route / In Progress'); self.send()
        self.configure(on_way_enabled=True)
        self.status('Scheduled'); self.status('In Route / In Progress'); self.send()
        self.smtp.assert_not_called()
        self.assertEqual(len(self.rows()),1)

    def test_invalid_explicit_email_is_rejected_before_saving(self):
        code,_=self.f.call('save',dict(self.data,email='two@example.test,other@example.test'))
        self.assertEqual(code,400)
        self.assertEqual(self.rows('jobs'),[])

    def test_website_request_approval_uses_existing_email_and_preserves_notes(self):
        notes='Website reference: 12345678-abcd\nEmail: online@example.test\nPickup type: Donation\nKeep original notes'
        job=dict(self.data,status='Requested',request=True,requestedBy='Employee',notes=notes,end='',vehicle='')
        job.pop('email')
        self.ident='website-fixture'
        with server.connect() as c:c.execute('INSERT INTO jobs VALUES(?,?,?)',(self.ident,1,json.dumps(job)))
        self.assertEqual(self.job()['email'],'online@example.test')
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.f.call('save',dict(self.job(),status='Scheduled',vehicle='Test truck',end=self.data['end']))[0],200)
        self.send()
        self.assertEqual(self.smtp.call_args.args[2],'online@example.test')
        self.assertEqual(self.job()['notes'],notes)
        self.assertEqual(self.f.call('save',self.job())[0],200);self.send()
        self.smtp.assert_called_once()

    def test_old_clients_preserve_email_and_explicit_clear_stops_pending_mail(self):
        self.create()
        self.assertEqual(self.f.call('pos/reservation-contact',dict(job=self.ident,revision=0,email='contact@example.test',confirmations=True,reminders=True,request=uuid.uuid4().hex))[0],200)
        self.assertEqual(self.f.call('save',dict(self.job(),email='new@example.test'))[0],200)
        old_payload=self.job();old_payload.pop('email');old_payload['notes']='Edited notes'
        self.assertEqual(self.f.call('save',old_payload)[0],200)
        self.assertEqual(self.job()['email'],'new@example.test')
        contact=self.rows('reservation_contacts')[0]
        self.assertEqual(contact['email'],'new@example.test');self.assertEqual(contact['revision'],2)
        self.assertEqual(self.f.call('save',dict(self.job(),email=''))[0],200)
        self.send();self.smtp.assert_not_called()
        self.assertFalse(any(r['status']=='pending' for r in self.rows()))

    def test_queue_cancels_if_details_or_status_changed(self):
        self.create()
        self.assertEqual(self.f.call('save',dict(self.job(),address='Changed address'))[0],200)
        self.send();self.smtp.assert_not_called()
        self.assertEqual(self.rows()[0]['status'],'canceled')
        self.status('In Route / In Progress');self.status('Scheduled');self.send()
        self.smtp.assert_not_called()
        self.assertEqual(len(self.rows()),2)

    def test_stale_dispatch_editor_cannot_overwrite_an_office_email_change(self):
        self.create();stale=self.job()
        code,result=self.f.call('pos/reservation-contact',dict(job=self.ident,revision=0,email='new-contact@example.test',confirmations=False,reminders=False,request=uuid.uuid4().hex))
        self.assertEqual(code,200,result)
        code,result=self.f.call('save',dict(stale,notes='Stale editor'))
        self.assertEqual(code,409,result)
        self.assertEqual(self.job()['email'],'new-contact@example.test')
        self.assertEqual(self.job()['notes'],self.data['notes'])
        self.assertEqual(self.f.call('save',dict(self.job(),email='confirmed@example.test'))[0],200)
        self.assertEqual(self.job()['email'],'confirmed@example.test')

    def test_timeout_never_auto_retries_and_requires_current_message_for_manual_retry(self):
        self.create()
        self.smtp.side_effect=TimeoutError('Synthetic timeout')
        self.send();self.smtp.assert_called_once()
        row=self.rows()[0];self.assertEqual(row['status'],'uncertain')
        self.assertEqual(self.f.call('pos/delivery-retry',dict(id=row['id'],checked_sent=False,request=uuid.uuid4().hex))[0],400)
        self.assertEqual(self.f.call('pos/delivery-retry',dict(id=row['id'],checked_sent=True,request=uuid.uuid4().hex))[0],200)
        self.send();self.assertEqual(self.smtp.call_count,2)
        self.status('In Route / In Progress')
        self.assertEqual(self.f.call('pos/delivery-retry',dict(id=row['id'],checked_sent=True,request=uuid.uuid4().hex))[0],409)

    def test_concurrent_updates_queue_only_one_email(self):
        self.create();self.send()
        data=dict(id=self.ident,revision=self.job()['revision'],status='In Route / In Progress')
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.f.call('status',data),range(2)))
        self.assertEqual(sorted(code for code,_ in results),[200,409])
        self.send();self.assertEqual(self.smtp.call_count,2)

    def test_upgrade_preserves_records_and_does_not_replay_existing_milestones(self):
        self.create();self.send();self.status('In Route / In Progress');self.send()
        self.status('Completed');self.send()
        self.status('Scheduled')
        with server.connect() as c:
            c.execute('INSERT INTO photos VALUES(?,?,?)',(self.ident,0,b'original-attachment'))
            tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name<>'reservation_status_emails'")]
            before={t:[tuple(r) for r in c.execute('SELECT * FROM "'+t+'"')] for t in tables}
            c.execute('DROP TABLE reservation_status_emails')
            server.customer_init(c)
            for table,rows in before.items():self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM "'+table+'"')],rows,table)
        # Current status and historical delivery records both suppress replays.
        self.status('In Route / In Progress');self.send()
        self.status('Completed');self.send()
        self.assertEqual(self.smtp.call_count,3)

    def test_previews_settings_compatibility_permissions_and_no_email_side_effects(self):
        self.configure(on_way_enabled=False)
        settings=self.f.call('pos/customer-settings')[1]
        self.assertIn('on_way',settings['appointment_previews'])
        self.assertIn('as you requested',settings['appointment_previews']['canceled']['text'])
        self.assertIn('we are sorry',settings['appointment_previews']['canceled_store']['text'])
        old={key:value for key,value in settings['email'].items() if not key.endswith('_enabled')}
        code,result=self.f.call('pos/customer-settings-save',dict(old,kind='email',request=uuid.uuid4().hex))
        self.assertEqual(code,200,result)
        self.assertFalse(result['settings']['on_way_enabled'])
        employee=self.f.client('e');self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.assertEqual(self.f.call('pos/customer-settings',client=employee)[0],403)
        self.assertEqual(self.rows('appointment_surveys'),[])
        self.assertEqual(self.rows(),[])
        self.smtp.assert_not_called()

    def test_interrupted_migration_does_not_leave_an_unseeded_marker_table(self):
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        self.addCleanup(c.close)
        with self.assertRaises(sqlite3.OperationalError):server.customer_init(c)
        self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='reservation_status_emails'").fetchone())
        c.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY,revision INTEGER,body TEXT)')
        c.execute('INSERT INTO jobs VALUES(?,?,?)',('existing',3,json.dumps(dict(self.data,status='Completed'))))
        server.customer_init(c)
        self.assertEqual({r['event'] for r in c.execute('SELECT * FROM reservation_status_emails')},{'scheduled','on_way','completed'})
        self.assertEqual(c.execute('SELECT revision FROM jobs').fetchone()[0],3)


if __name__=='__main__':unittest.main()
