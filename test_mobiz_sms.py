"""Documented Mobiz contract tests. All provider HTTP is mocked; no paid sends."""
import json
import sqlite3
from contextlib import closing
import threading
import time
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch
import server
from test_update_coordination import CoordinatorFixture
from remote.restore import restore_backup,restore_self_test


class MobizTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture();self.addCleanup(self.f.close)
        self.http=Mock(return_value=(200,dict(access_token='test-token-only',token_type='Bearer',expires_in=3600)))
        self.mock=patch.object(server,'mobiz_http',self.http);self.mock.start();self.addCleanup(self.mock.stop)
        server.MOBIZ_TOKEN_CACHE.clear()
        self.credentials=dict(client_id='TEST_MOBIZ_CLIENT_ID',client_secret='TEST_MOBIZ_SECRET_NEVER_REAL')

    def setup_connection(self):
        revision=self.f.call('dispatch-notifications/settings')[1]['connection']['revision']
        code,result=self.f.call('dispatch-notifications/connection',dict(action='save-check',revision=revision,**self.credentials))
        self.assertEqual(code,200,result);return result

    def entry(self):
        return dict(id='sample-message',phone='+12285550100',message='Preview dispatch message')

    def sender(self):
        with server.connect() as c:return server.dispatch_sms_service(c)

    def test_credentials_check_uses_only_token_endpoint_and_keeps_secrets_private(self):
        result=self.setup_connection();self.assertTrue(result['ready'])
        self.http.assert_called_once_with(server.MOBIZ_AUTH_URL,dict(**self.credentials,audience='api-mobiz-smart',grant_type='client_credentials'))
        with server.connect() as c:
            row=c.execute('SELECT credentials FROM dispatch_mobiz_connection').fetchone()
            self.assertNotIn(self.credentials['client_secret'].encode(),row['credentials'])
            self.assertEqual(server.mobiz_credentials(c)['client_secret'],self.credentials['client_secret'])
        public=json.dumps(self.f.call('dispatch-notifications/settings')[1])
        self.assertNotIn(self.credentials['client_secret'],public);self.assertNotIn(self.credentials['client_id'],public)
        self.assertNotIn('test-token-only',public)
        self.assertFalse(self.f.call('dispatch-notifications/settings')[1]['settings']['on_way_enabled'])

    def test_direct_message_matches_contract_and_acceptance_needs_no_fake_reference(self):
        self.setup_connection();self.http.reset_mock();self.http.return_value=(202,dict(type='trigger',attributes={'description':'accepted'}))
        result=self.sender().send(self.entry());self.assertEqual(result,dict(accepted=True,reference=''))
        self.http.assert_called_once_with(server.MOBIZ_SEND_URL,{'data':{'type':'directMessages','attributes':{'phone':'+12285550100','message':'Preview dispatch message'}}},'test-token-only')

    def test_token_refresh_explicit_failures_and_ambiguous_send(self):
        self.setup_connection();sender=self.sender()
        for status,reason in [(401,'credentials'),(403,'permission'),(412,'credits'),(422,'invalid'),(429,'rate_limit')]:
            server.MOBIZ_TOKEN_CACHE.clear();self.http.side_effect=[(200,dict(access_token='renewed-test-token',token_type='Bearer',expires_in=3600)),(status,None)]
            self.assertEqual(sender.send(self.entry()),dict(accepted=False,reason=reason))
        server.MOBIZ_TOKEN_CACHE.clear();self.http.side_effect=[(200,dict(access_token='renewed-test-token',token_type='Bearer',expires_in=3600)),(503,None)]
        self.assertIsNone(sender.send(self.entry())['accepted'])
        self.http.side_effect=TimeoutError('private provider details')
        with self.assertRaises(TimeoutError):sender.send(self.entry())
        server.MOBIZ_TOKEN_CACHE.clear()
        self.assertEqual(sender.send(self.entry()),dict(accepted=False,reason='auth_network'))

    def test_bad_credentials_do_not_replace_existing_connection_or_echo_secrets(self):
        first=self.setup_connection();self.http.return_value=(401,{'error':self.credentials['client_secret']})
        code,result=self.f.call('dispatch-notifications/connection',dict(action='save-check',revision=first['revision'],client_id='another-test-id',client_secret='another-test-secret'))
        self.assertEqual(code,400);self.assertNotIn('TEST_MOBIZ',json.dumps(result))
        current=self.f.call('dispatch-notifications/settings')[1]['connection'];self.assertEqual(current['revision'],first['revision'])
        with server.connect() as c:self.assertEqual(server.mobiz_credentials(c)['client_id'],self.credentials['client_id'])

    def test_permission_revision_and_disconnect_disable_sending(self):
        employee=self.f.client('m');self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.assertEqual(self.f.call('dispatch-notifications/connection',dict(action='save-check',revision=0,**self.credentials),employee)[0],403)
        self.http.assert_not_called();connected=self.setup_connection();sender=self.sender()
        self.assertEqual(self.f.call('dispatch-notifications/connection',dict(action='disconnect',revision=0))[0],409)
        cfg=self.f.call('dispatch-notifications/settings')[1]['settings'];self.assertEqual(self.f.call('dispatch-notifications/settings',dict(cfg,scheduled_enabled=True,on_way_enabled=True,completed_enabled=True,canceled_enabled=True))[0],200)
        self.assertEqual(self.f.call('dispatch-notifications/connection',dict(action='disconnect',revision=connected['revision']))[0],200)
        self.assertIsNone(self.sender());self.assertFalse(self.f.call('dispatch-notifications/settings')[1]['settings']['on_way_enabled'])
        self.assertFalse(self.f.call('dispatch-notifications/settings')[1]['settings']['scheduled_enabled'])
        self.assertFalse(self.f.call('dispatch-notifications/settings')[1]['settings']['canceled_enabled'])
        self.assertEqual(sender.send(self.entry()),dict(accepted=False,reason='connection_changed'))
        self.assertEqual(self.http.call_count,1)

    def test_missing_key_does_not_generate_replacement_or_enable_sender(self):
        self.setup_connection();key=server.DATA/'dispatch-sms-encryption.key';original=key.read_bytes();key.unlink()
        self.assertIsNone(self.sender());self.assertFalse(key.exists())
        current=self.f.call('dispatch-notifications/settings')[1]['connection']
        self.assertTrue(current['configured']);self.assertFalse(current['ready']);self.assertIn('key is missing',current['message'])
        code,result=self.f.call('dispatch-notifications/connection',dict(action='save-check',revision=current['revision'],**self.credentials))
        self.assertEqual(code,503);self.assertFalse(key.exists());key.write_bytes(original)
        self.assertIsNotNone(self.sender())

    def test_credential_check_does_not_hold_shared_server_lock(self):
        acquired=[]
        def verify(*args,**kwargs):
            def other_thread():
                available=server.LOCK.acquire(timeout=1);acquired.append(available)
                if available:server.LOCK.release()
            thread=threading.Thread(target=other_thread);thread.start();thread.join(2)
            return 200,dict(access_token='test-token-only',token_type='Bearer',expires_in=3600)
        self.http.side_effect=verify;self.setup_connection();self.assertEqual(acquired,[True])

    def test_backup_includes_verified_encryption_key_and_old_jobs(self):
        self.setup_connection()
        folder=server.DATA/'test-backup'
        cfg=self.f.call('admin/backup-settings')[1]['config']
        cfg['folder']=str(folder);self.assertEqual(self.f.call('admin/backup-settings',cfg)[0],200)
        with server.connect() as c:before=[tuple(r) for r in c.execute('SELECT * FROM audit')]
        target=server.complete_backup()
        with zipfile.ZipFile(target) as archive:
            self.assertEqual(archive.read('dispatch-sms-encryption.key'),(server.DATA/'dispatch-sms-encryption.key').read_bytes())
            manifest=json.loads(archive.read('manifest.json'));self.assertTrue(manifest['dispatch_sms_key_sha256'])
        server.verify_backup_archive(target,manifest['database_sha256'])
        with server.connect() as c:self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM audit')],before)
        destination=server.DATA/'restored-test'
        restore_backup(target,destination)
        with closing(sqlite3.connect(destination/'schedule.db')) as c:
            packed=c.execute('SELECT credentials FROM dispatch_mobiz_connection').fetchone()[0]
            self.assertEqual(json.loads(server.Fernet((destination/'dispatch-sms-encryption.key').read_bytes()).decrypt(packed)),self.credentials)
            self.assertEqual(c.execute('SELECT * FROM audit').fetchall(),before)
        # Reject an incomplete or mismatched key before touching restored data.
        previous=(destination/'schedule.db').read_bytes()
        for variant in ('missing','wrong'):
            broken=server.DATA/('broken-'+variant+'.zip')
            with zipfile.ZipFile(target) as src,zipfile.ZipFile(broken,'w') as dst:
                for name in src.namelist():
                    if name=='dispatch-sms-encryption.key':
                        if variant=='wrong':dst.writestr(name,server.Fernet.generate_key())
                    elif name=='manifest.json':
                        altered=dict(manifest);altered.pop('dispatch_sms_key_sha256');dst.writestr(name,json.dumps(altered))
                    else:dst.writestr(name,src.read(name))
            with self.assertRaisesRegex(ValueError,'texting key'):restore_backup(broken,destination)
            self.assertEqual((destination/'schedule.db').read_bytes(),previous)
        key=server.DATA/'dispatch-sms-encryption.key';key.unlink()
        with self.assertRaisesRegex(server.Problem,'key is missing'):server.complete_backup()
        self.assertTrue(Path(target).exists())
        restore_self_test()  # Older backups without a texting account still restore.

    def test_only_expected_https_endpoints_and_no_redirects(self):
        self.mock.stop()
        try:
            with self.assertRaises(ValueError):server.mobiz_http('https://example.invalid',{})
            redirect=server.MobizNoRedirect()
            request=urllib.request.Request(server.MOBIZ_SEND_URL,headers={'Authorization':'Bearer test-only'})
            self.assertIsNone(redirect.redirect_request(request,None,302,'Found',{},'https://example.invalid'))
        finally:self.mock.start()


if __name__=='__main__':unittest.main()
