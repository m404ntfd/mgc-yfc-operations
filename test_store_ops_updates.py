"""Current-device updates never restart against an older server or discard work."""
import os, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch
import desktop_startup as startup
import store_ops_updates as updates
from store_ops_desktop import CloseGuard, VERSION

class StoreOpsUpdateTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  patch.dict(os.environ,APPDATA=self.tmp.name).start();self.addCleanup(patch.stopall)
  self.records=Path(self.tmp.name)/'schedule.db';self.records.write_bytes(b'existing sales reservations timecards')
  self.window=Mock();self.window.get_current_url.return_value='https://store.test/'
  self.window.evaluate_js.return_value=True
  self.bridge=CloseGuard(self.window,'https://store.test')
  self.offer=dict(app='ops',current=VERSION,version='99.0.0',minimum_server='0.71.0',name='STORE OPS')
  self.check=patch.object(startup,'check_release',return_value=self.offer).start()
  self.server=patch.object(updates,'server_version',return_value='0.71.0').start()
  self.stage=patch.object(startup,'stage_installer',return_value=(Path(self.tmp.name)/'installer.exe','a'*64)).start()
  self.launch=patch.object(startup,'launch_installer',return_value=Mock()).start()
  patch.object(updates.sys,'frozen',True,create=True).start()
 def tearDown(self):self.assertEqual(self.records.read_bytes(),b'existing sales reservations timecards')
 def test_older_server_blocks_installer_and_explains_required_version(self):
  self.server.return_value='0.70.0';result=self.bridge.ops_check_update()
  self.assertTrue(result['blocked']);self.assertEqual(result['minimum_server'],'0.71.0')
  self.assertIn('error',self.bridge.ops_restart_update('99.0.0'));self.stage.assert_not_called();self.window.destroy.assert_not_called()
 def test_trusted_authenticated_session_required(self):
  self.window.evaluate_js.return_value=False
  self.assertIn('error',self.bridge.ops_check_update());self.check.assert_not_called()
  self.window.evaluate_js.return_value=True;self.window.get_current_url.return_value='https://other.test/'
  self.assertIn('error',self.bridge.ops_check_update());self.check.assert_not_called()
 def test_unsaved_work_blocks_download(self):
  self.bridge.ops_check_update()
  self.window.evaluate_js.side_effect=lambda script:False if 'opsUpdateFreeze' in script else True
  self.assertIn('Save or finish',self.bridge.ops_restart_update('99.0.0')['error']);self.stage.assert_not_called()
 def test_download_failure_keeps_app_open_and_restores_controls(self):
  self.bridge.ops_check_update();self.stage.side_effect=ValueError('Checksum mismatch')
  self.assertIn('Checksum',self.bridge.ops_restart_update('99.0.0')['error'])
  self.window.destroy.assert_not_called();self.launch.assert_not_called();self.assertFalse(self.bridge._manual_installing)
  self.window.evaluate_js.assert_any_call('window.opsUpdateUnfreeze?.()')
 def test_server_or_session_change_during_download_aborts(self):
  self.bridge.ops_check_update();self.server.side_effect=['0.71.0','0.70.0']
  self.assertIn('cannot restart safely',self.bridge.ops_restart_update('99.0.0')['error']);self.launch.assert_not_called()
 def test_success_only_installs_ops_then_restarts(self):
  self.bridge.ops_check_update();self.assertEqual(self.bridge.ops_restart_update('99.0.0'),{'ok':True})
  self.check.assert_called_once_with('ops',VERSION);self.assertEqual(self.stage.call_args.args[0]['app'],'ops')
  self.assertEqual(self.stage.call_args.args[1],Path(self.tmp.name)/'CoastYouthRetailStoreOps/settings.json')
  self.window.destroy.assert_called_once();self.assertTrue(self.bridge._exiting)
 def test_concurrent_update_is_rejected(self):
  with self.bridge._manual_update_lock:
   self.assertIn('already in progress',self.bridge.ops_check_update()['error'])
   self.assertIn('already in progress',self.bridge.ops_restart_update('99.0.0')['error'])
 def test_installed_app_also_warns_if_server_is_older(self):
  self.check.return_value=None;self.server.return_value='0.70.0'
  self.assertTrue(self.bridge.ops_check_update()['blocked']);self.launch.assert_not_called()

class StoreOpsExitTests(unittest.TestCase):
 def setUp(self):
  self.window=Mock();self.window.get_current_url.return_value='https://store.test/'
  self.bridge=CloseGuard(self.window,'https://store.test')
 def test_only_a_confirmed_clean_page_can_exit(self):
  for result in (True,None,0,'false'):
   self.window.evaluate_js.return_value=result
   self.assertIn('error',self.bridge.ops_request_exit())
   self.assertFalse(self.bridge.exiting);self.window.destroy.assert_not_called()
  self.window.evaluate_js.return_value=False
  self.assertEqual(self.bridge.ops_request_exit(),{'ok':True})
  self.assertTrue(self.bridge.exiting);self.window.destroy.assert_called_once()
 def test_untrusted_pages_and_updates_cannot_bypass_exit_guard(self):
  self.window.evaluate_js.return_value=False
  for page in ('https://other.test/','https://store.test/another-page'):
   self.window.get_current_url.return_value=page
   self.assertIn('error',self.bridge.ops_request_exit())
  self.window.get_current_url.return_value='https://store.test/'
  self.bridge._manual_installing=True
  self.assertIn('error',self.bridge.ops_request_exit())
  self.window.evaluate_js.assert_not_called();self.window.destroy.assert_not_called()
 def test_failed_work_check_keeps_app_open(self):
  self.window.evaluate_js.side_effect=RuntimeError('WebView unavailable')
  self.assertIn('Unable to check',self.bridge.ops_request_exit()['error'])
  self.assertFalse(self.bridge.exiting);self.window.destroy.assert_not_called()

if __name__=='__main__':unittest.main()
