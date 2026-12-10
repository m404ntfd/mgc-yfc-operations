"""Isolated survey links, privacy, preservation and email tests. No real sends."""
import json
import smtplib
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import Mock, patch
import server
from test_update_coordination import CoordinatorFixture


ANSWERS = dict(overall='5', booking='4', arrival='yes', courtesy='5', care='na',
               recommend='10', comments='Kind team. <script>not markup</script>', followup='yes')


class AppointmentSurveyTests(unittest.TestCase):
    def setUp(self):
        self.f = CoordinatorFixture()
        self.addCleanup(self.f.close)
        server.SURVEY_LIMITS.clear()
        self.sender = Mock()
        self.sender.send.return_value = dict(accepted=True, reference='sample-reference')
        for name,value in [('dispatch_sms_service',self.sender),('customer_ready',True)]:
            p=patch.object(server,name,return_value=value);p.start();self.addCleanup(p.stop)
        self.f.call('vehicle',dict(name='Sample truck'))
        self.job_data=dict(type='Pickup',customer='Sample Customer',address='123 Example Lane\nGulfport, MS 39507',
            phone='228-555-0100',items='Sample items',vehicle='Sample truck',start='2099-06-01T09:00',end='2099-06-01T10:00',
            staffNames=['Employee','Second'],staff='Employee, Second',notes='Keep this existing note',status='Scheduled')
        self.assertEqual(self.f.call('save',self.job_data)[0],200)
        self.job_id=self.job()['id']
        with server.connect() as c:
            c.execute('INSERT INTO reservation_contacts VALUES(?,?,0,0,1)',(self.job_id,'customer@example.test'))
            email=dict(server.CUSTOMER_DEFAULTS['email'],sender='sender@example.test')
            c.execute('INSERT INTO customer_settings VALUES(?,?,?)',('email',1,json.dumps(email)))
        config=self.f.call('dispatch-notifications/settings')[1]['settings']
        self.assertEqual(self.f.call('dispatch-notifications/settings',dict(config,completed_enabled=True))[0],200)

    def job(self):
        return self.f.call('state')[1]['jobs'][0]

    def status(self,status):
        job=self.job()
        return self.f.call('status',dict(id=self.job_id,revision=job['revision'],status=status))

    def enable(self):
        settings=self.f.call('customer-surveys/settings')[1]['settings']
        code,result=self.f.call('customer-surveys/settings',dict(settings,enabled=True))
        self.assertEqual(code,200,result)

    def invite(self):
        self.enable();self.assertEqual(self.status('Completed')[0],200)
        with server.connect() as c:
            return dict(c.execute('SELECT * FROM appointment_surveys').fetchone())

    def public(self,action,data,origin=server.SURVEY_ORIGIN,method='POST'):
        req=urllib.request.Request(f'http://127.0.0.1:{self.f.port}/api/customer-survey/'+action,
            data=json.dumps(data).encode() if method=='POST' else None,method=method,
            headers={'Content-Type':'application/json','Origin':origin})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status,json.load(r) if r.status!=204 else {},dict(r.headers)
        except urllib.error.HTTPError as e:
            with e:return e.code,json.load(e),dict(e.headers)

    def test_disabled_install_is_inert_and_existing_data_is_preserved(self):
        settings=self.f.call('customer-surveys/settings')[1]['settings']
        self.assertFalse(settings['enabled'])
        self.assertEqual(self.status('Completed')[0],200)
        with server.connect() as c:
            jobs=[tuple(r) for r in c.execute('SELECT * FROM jobs')]
            contacts=[tuple(r) for r in c.execute('SELECT * FROM reservation_contacts')]
            messages=[tuple(r) for r in c.execute('SELECT * FROM dispatch_sms_messages')]
            self.assertEqual(c.execute('SELECT count(*) FROM appointment_surveys').fetchone()[0],0)
        server.init();server.init()
        with server.connect() as c:
            self.assertEqual(jobs,[tuple(r) for r in c.execute('SELECT * FROM jobs')])
            self.assertEqual(contacts,[tuple(r) for r in c.execute('SELECT * FROM reservation_contacts')])
            self.assertEqual(messages,[tuple(r) for r in c.execute('SELECT * FROM dispatch_sms_messages')])
            self.assertEqual(c.execute('SELECT count(*) FROM appointment_survey_mail').fetchone()[0],0)

    def test_unique_link_snapshot_privacy_and_one_auto_text(self):
        invite=self.invite();token=invite['token']
        self.assertRegex(token,r'^[A-Za-z0-9_-]{22}$')
        with server.connect() as c:
            message=c.execute('SELECT message FROM dispatch_sms_messages').fetchone()[0]
            self.assertIn(server.SURVEY_LINK_BASE+token,message)
            self.assertTrue(message.endswith(server.SURVEY_CONTACT_NOTE))
            self.assertNotIn(self.job_id,message)
            self.assertNotIn('Example Lane',message)
            snapshot=json.loads(invite['snapshot'])
            self.assertEqual(snapshot['email'],'customer@example.test')
            self.assertEqual(snapshot['drivers'],['Employee','Second'])
        self.assertTrue(server.dispatch_sms_process_one())
        self.assertEqual(self.sender.send.call_count,1)
        self.assertEqual(self.status('Scheduled')[0],200)
        self.assertEqual(self.status('Completed')[0],200)
        self.assertFalse(server.dispatch_sms_process_one())
        self.assertEqual(self.sender.send.call_count,1)
        current=self.job();self.assertEqual(self.f.call('save',dict(current,customer='Changed later',staffNames=['Admin'],notes='Later edit'))[0],200)
        code,info,headers=self.public('info',dict(token=token))
        self.assertEqual(code,200);self.assertEqual(info,dict(service='coastyouth-customer-survey',type='Pickup',submitted=False))
        self.assertEqual(headers['Access-Control-Allow-Origin'],server.SURVEY_ORIGIN)
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT snapshot FROM appointment_surveys').fetchone()[0],invite['snapshot'])
            self.assertEqual(c.execute('SELECT count(*) FROM appointment_surveys').fetchone()[0],1)

    def test_submit_is_idempotent_and_cannot_replace_appointment_or_recipients(self):
        invite=self.invite();payload=dict(token=invite['token'],answers=ANSWERS,job_id='another-job',recipient='attacker@example.test',drivers=['Wrong driver'])
        self.assertEqual(self.public('submit',payload)[:2],(200,dict(ok=True,already_received=False)))
        self.assertEqual(self.public('submit',payload)[:2],(200,dict(ok=True,already_received=True)))
        self.assertEqual(self.public('submit',dict(payload,answers=dict(ANSWERS,overall='1')))[0],409)
        with server.connect() as c:
            rows=list(c.execute('SELECT * FROM appointment_survey_mail'))
            self.assertEqual({r['recipient'] for r in rows},set(server.SURVEY_RECIPIENTS));self.assertEqual(len(rows),2)
            row=dict(c.execute('SELECT * FROM appointment_surveys').fetchone())
            self.assertEqual(row['job_id'],self.job_id)
            content=server.survey_email(row)
            for value in ('Sample Customer','123 Example Lane','228-555-0100','customer@example.test','Employee, Second'):
                self.assertIn(value,content['text'].split('COMPLETED SURVEY')[0])
            self.assertIn('Kind team.',content['text']);self.assertIn('&lt;script&gt;',content['html'])
            self.assertNotIn('<script>',content['html'])
            self.assertLess(content['html'].index('Customer &amp; appointment'),content['html'].index('Completed survey'))
        self.assertTrue(self.public('info',dict(token=invite['token']))[1]['submitted'])

    def test_public_validation_expiry_origin_and_staff_authorization(self):
        invite=self.invite();token=invite['token']
        self.assertEqual(self.public('info',dict(token=token),origin='https://unrelated.example')[0],403)
        self.assertEqual(self.public('info',dict(token='x'*22))[0],404)
        self.assertEqual(self.public('info',{},method='OPTIONS')[0],204)
        for answers in ({},dict(ANSWERS,recommend='11'),dict(ANSWERS,comments='x'*1501),dict(ANSWERS,email='invalid')):
            self.assertEqual(self.public('submit',dict(token=token,answers=answers))[0],400)
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM appointment_survey_mail').fetchone()[0],0)
            c.execute('UPDATE appointment_surveys SET expires=?',(time.time()-1,))
        self.assertEqual(self.public('submit',dict(token=token,answers=ANSWERS))[0],404)
        employee=self.f.client('s');self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.assertEqual(self.f.call('customer-surveys/settings',client=employee)[0],403)
        self.assertEqual(self.f.call('customer-surveys/retry',dict(id=1,confirm=True),employee)[0],403)

    def test_each_recipient_has_independent_delivery_and_explicit_retry(self):
        invite=self.invite();self.public('submit',dict(token=invite['token'],answers=ANSWERS))
        with patch.object(server,'survey_smtp',side_effect=[None,smtplib.SMTPRecipientsRefused({'director@example.test':(550,b'No')} )]) as send:
            self.assertTrue(server.survey_delivery_tick());self.assertTrue(server.survey_delivery_tick());self.assertFalse(server.survey_delivery_tick())
            self.assertEqual(send.call_count,2)
        data=self.f.call('customer-surveys/settings')[1]
        rows={r['recipient']:r for r in data['deliveries']}
        self.assertEqual(rows[server.SURVEY_RECIPIENTS[0]]['status'],'sent')
        failed=rows[server.SURVEY_RECIPIENTS[1]];self.assertEqual(failed['status'],'failed')
        retry={key:failed[key] for key in ('id','status','updated')}
        self.assertEqual(self.f.call('customer-surveys/retry',retry)[0],409)
        self.assertEqual(self.f.call('customer-surveys/retry',dict(retry,confirm=True))[0],200)
        self.assertEqual(self.f.call('customer-surveys/retry',dict(retry,confirm=True))[0],409)
        with patch.object(server,'survey_smtp') as send:
            self.assertTrue(server.survey_delivery_tick());self.assertFalse(server.survey_delivery_tick())
            self.assertEqual(send.call_count,1);self.assertEqual(send.call_args.args[1],server.SURVEY_RECIPIENTS[1])

    def test_request_limits_and_multipart_email(self):
        invite=self.invite();payload=dict(token=invite['token'],answers=ANSWERS)
        self.assertEqual(self.public('submit',dict(payload,padding='x'*12000))[0],400)
        for _ in range(30):
            self.assertEqual(self.public('info',dict(token=invite['token']))[0],200)
        self.assertEqual(self.public('submit',payload)[0],429)
        server.SURVEY_LIMITS.clear()
        self.assertEqual(self.public('submit',payload)[0],200)
        with server.connect() as c:
            row=dict(c.execute('SELECT * FROM appointment_surveys').fetchone())
            settings=server.customer_settings(c,'email')
        with patch.object(server.smtplib,'SMTP') as factory, patch.object(server,'customer_password',return_value='fixture-only-password'):
            server.survey_smtp(settings,server.SURVEY_RECIPIENTS[0],server.survey_email(row),'<fixture-only@example.test>')
            smtp=factory.return_value.__enter__.return_value
            smtp.starttls.assert_called_once()
            message=smtp.send_message.call_args.args[0]
            self.assertEqual(str(message['To']),server.SURVEY_RECIPIENTS[0])
            self.assertEqual([part.get_content_type() for part in message.iter_parts()],['text/plain','text/html'])
            for part in message.iter_parts():
                self.assertIn('Sample Customer',part.get_content())
                self.assertIn('Employee, Second',part.get_content())
                self.assertIn('Kind team.',part.get_content())

    def test_inflight_delivery_keeps_the_original_senders_credential(self):
        invite=self.invite();self.public('submit',dict(token=invite['token'],answers=ANSWERS))
        smtp=Mock()
        def connected():
            # Another administrator changes the connection after the delivery
            # has been claimed but before the SMTP handshake completes.
            with server.connect() as c:
                settings=server.customer_settings(c,'email');settings['sender']='new-sender@example.test'
                c.execute("UPDATE customer_settings SET body=? WHERE kind='email'",(json.dumps(settings),))
            server.os.environ['COASTYOUTH_GMAIL_APP_PASSWORD']='new-fixture-only'
            return smtp
        with patch.dict(server.os.environ,{'COASTYOUTH_GMAIL_APP_PASSWORD':'original-fixture-only'}),patch.object(server.smtplib,'SMTP') as factory:
            factory.return_value.__enter__.side_effect=connected
            self.assertTrue(server.survey_delivery_tick())
            smtp.login.assert_called_once_with('sender@example.test','original-fixture-only')
            sent=smtp.send_message.call_args.args[0]
            self.assertIn('sender@example.test',sent['From'])
            self.assertEqual(sent['To'],server.SURVEY_RECIPIENTS[0])

    def test_lost_mail_response_never_retries_automatically_and_missing_fields_are_explicit(self):
        with server.connect() as c:c.execute('DELETE FROM reservation_contacts WHERE job=?',(self.job_id,))
        current=self.job();self.f.call('save',dict(current,staffNames=[],staff=''))
        invite=self.invite();self.public('submit',dict(token=invite['token'],answers=ANSWERS))
        with patch.object(server,'survey_smtp',side_effect=TimeoutError) as send:
            self.assertTrue(server.survey_delivery_tick());self.assertTrue(server.survey_delivery_tick());self.assertFalse(server.survey_delivery_tick())
            self.assertEqual(send.call_count,2)
        with server.connect() as c:
            content=server.survey_email(dict(c.execute('SELECT * FROM appointment_surveys').fetchone()))
            self.assertIn('Email: Not recorded',content['text']);self.assertIn('Assigned driver(s): No drivers recorded',content['text'])
            self.assertEqual({r[0] for r in c.execute('SELECT status FROM appointment_survey_mail')},{'uncertain'})


if __name__=='__main__':unittest.main()
