"""Encrypted outgoing Gmail setup; all SMTP and customer delivery are mocked."""
import json
import smtplib
import sqlite3
import threading
import unittest
import zipfile
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import server
from remote.restore import restore_backup
from test_update_coordination import CoordinatorFixture


class CustomerEmailConnectionTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture();self.addCleanup(self.f.close)
        self.real_verify=server.customer_email_verify
        mock=patch.object(server,'customer_email_verify');self.verify=mock.start();self.addCleanup(mock.stop)
        self.secret='abcdefghijklmnop'

    def payload(self,**changes):
        with server.connect() as c:current=server.customer_email_public(c)
        current.update(sender='sender@example.test',sender_name='Thrift Mart',app_password=self.secret)
        current.update(changes);return current

    def save(self,data=None,client=None):
        return self.f.call('customer-surveys/email-connection',data or self.payload(),client)

    def test_verified_connection_is_encrypted_and_does_not_enable_or_send(self):
        with server.connect() as c:before=server.customer_settings(c,'email')
        code,result=self.save();self.assertEqual(code,200,result)
        self.verify.assert_called_once_with('sender@example.test',self.secret)
        self.assertTrue(result['ready']);self.assertTrue(result['verified_at'])
        self.assertNotIn(self.secret,json.dumps(result))
        with server.connect() as c:
            self.assertEqual(server.customer_password(c),self.secret)
            packed=c.execute('SELECT credentials FROM customer_email_connection').fetchone()[0]
            self.assertNotIn(self.secret.encode(),packed)
            after=server.customer_settings(c,'email')
            for key in ('enabled','confirmation_subject','confirmation_body','reminder_hours'):
                self.assertEqual(before[key],after[key],key)
            self.assertFalse(server.survey_settings(c)['enabled'])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM customer_delivery').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM appointment_survey_mail').fetchone()[0],0)
            self.assertNotIn(self.secret,str([tuple(r) for r in c.execute('SELECT * FROM audit')]))
        self.assertNotIn(self.secret,json.dumps(self.f.call('customer-surveys/settings')[1]))
        self.assertEqual(self.save(self.payload(app_password=''))[0],200)
        with server.connect() as c:
            settings=server.customer_settings(c,'email');settings['sender']='changed@example.test'
            c.execute("UPDATE customer_settings SET body=? WHERE kind='email'",(json.dumps(settings),))
            self.assertFalse(server.customer_ready(c))

    def test_invalid_or_failed_check_preserves_previous_settings(self):
        for secret in ('normal password','1234','a'*17):
            self.assertEqual(self.save(self.payload(app_password=secret))[0],400)
        self.verify.assert_not_called()
        self.assertEqual(self.save()[0],200)
        with server.connect() as c:before=tuple(c.execute('SELECT * FROM customer_email_connection').fetchone())
        self.verify.side_effect=smtplib.SMTPAuthenticationError(535,b'fixture')
        self.assertEqual(self.save(self.payload(app_password='ponmlkjihgfedcba'))[0],400)
        with server.connect() as c:self.assertEqual(before,tuple(c.execute('SELECT * FROM customer_email_connection').fetchone()))
        employee=self.f.client('e');self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.assertEqual(self.save(client=employee)[0],403)
        self.assertEqual(self.save(self.payload(revision=-1))[0],409)

    def test_network_check_releases_lock_and_rechecks_revision(self):
        def verify(*args):
            acquired=[]
            def check_lock():
                locked=server.LOCK.acquire(timeout=.5);acquired.append(locked)
                if locked:server.LOCK.release()
            thread=threading.Thread(target=check_lock);thread.start();thread.join(1)
            self.assertEqual(acquired,[True])
            with server.connect() as c:
                c.execute('INSERT INTO customer_settings VALUES(?,?,?)',('email',1,json.dumps(dict(server.CUSTOMER_DEFAULTS['email'],sender='concurrent@example.test'))))
        self.verify.side_effect=verify
        self.assertEqual(self.save()[0],409)
        with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM customer_email_connection').fetchone()[0],0)

    def test_backup_and_restore_keep_key_and_reject_incomplete_archives(self):
        self.assertEqual(self.save()[0],200)
        cfg=self.f.call('admin/backup-settings')[1]['config'];cfg['folder']=str(server.DATA/'backups')
        self.assertEqual(self.f.call('admin/backup-settings',cfg)[0],200)
        archive=server.complete_backup();destination=server.DATA/'restore-test'
        restore_backup(archive,destination)
        with closing(sqlite3.connect(destination/'schedule.db')) as c:
            encrypted=c.execute('SELECT credentials FROM customer_email_connection').fetchone()[0]
        clear=server.Fernet((destination/'customer-email-encryption.key').read_bytes()).decrypt(encrypted)
        self.assertEqual(json.loads(clear)['app_password'],self.secret)
        before=(destination/'schedule.db').read_bytes()
        for variant in ('missing','wrong'):
            broken=server.DATA/(variant+'.zip')
            with zipfile.ZipFile(archive) as source,zipfile.ZipFile(broken,'w') as target:
                for name in source.namelist():
                    if name=='customer-email-encryption.key':
                        if variant=='wrong':target.writestr(name,server.Fernet.generate_key())
                    elif name=='manifest.json':
                        manifest=json.loads(source.read(name));manifest.pop('customer_email_key_sha256',None)
                        target.writestr(name,json.dumps(manifest))
                    else:target.writestr(name,source.read(name))
            with self.assertRaisesRegex(ValueError,'email key'):restore_backup(broken,destination)
            self.assertEqual(before,(destination/'schedule.db').read_bytes())
        (server.DATA/'customer-email-encryption.key').unlink()
        with self.assertRaisesRegex(server.Problem,'key is missing'):server.complete_backup()
        self.assertTrue(Path(archive).exists())

    def test_smtp_check_uses_verified_tls_and_never_sends_mail(self):
        with patch.object(server.smtplib,'SMTP') as factory:
            self.real_verify('sender@example.test',self.secret)
            smtp=factory.return_value.__enter__.return_value
            smtp.starttls.assert_called_once();smtp.login.assert_called_once_with('sender@example.test',self.secret)
            smtp.send_message.assert_not_called();smtp.sendmail.assert_not_called()


if __name__=='__main__':unittest.main()
