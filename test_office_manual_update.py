"""Local OFFICE update consent, work guards and verified installer handoff."""
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import desktop_startup as startup
from office_desktop import OfficeBridge, VERSION


class OfficeUpdateTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.env=patch.dict(os.environ,APPDATA=self.tmp.name);self.env.start();self.addCleanup(self.env.stop)
  self.settings=Path(self.tmp.name)/'CoastYouthRetailOffice/settings.json';self.settings.parent.mkdir()
  self.settings.write_bytes(b'{"device":"original-device","server":"https://store.test"}')
  self.db=Path(self.tmp.name)/'schedule.db';self.db.write_bytes(b'existing sales timecards reservations reports')
  self.bridge=OfficeBridge('https://store.test');self.window=Mock();self.bridge._window=self.window
  self.window.get_current_url.return_value='https://store.test/office'
  self.window.evaluate_js.return_value=True
  self.offer={'app':'office','current':VERSION,'version':'99.0.0','name':'OFFICE test installer'}
  self.check=patch.object(startup,'check_release',return_value=self.offer).start();self.addCleanup(patch.stopall)
  self.stage=patch.object(startup,'stage_installer',return_value=(Path(self.tmp.name)/'installer.exe','a'*64)).start()
  self.launch=patch.object(startup,'launch_installer',return_value=Mock()).start()
  patch('office_desktop.sys.frozen',True,create=True).start()

 def offered(self):
  self.assertEqual(self.bridge.office_check_update()['version'],'99.0.0')

 def unchanged(self):
  self.assertEqual(self.settings.read_bytes(),b'{"device":"original-device","server":"https://store.test"}')
  self.assertEqual(self.db.read_bytes(),b'existing sales timecards reservations reports')

 def test_checks_are_fresh_and_errors_clear_previous_offer(self):
  self.offered();self.offered();self.assertEqual(self.check.call_count,2)
  self.check.return_value=None
  self.assertEqual(self.bridge.office_check_update(),{'available':False,'current':VERSION,'version':None})
  self.check.return_value=self.offer;self.offered();self.check.side_effect=OSError('Offline')
  self.assertIn('Offline',self.bridge.office_check_update()['error'])
  self.assertIn('Check for an update again',self.bridge.office_restart_update('99.0.0')['error'])
  self.stage.assert_not_called();self.launch.assert_not_called();self.unchanged()

 def test_trusted_origin_version_and_installed_app_required(self):
  self.window.get_current_url.return_value='https://other.test/office'
  self.assertIn('error',self.bridge.office_check_update());self.check.assert_not_called()
  self.window.get_current_url.return_value='https://store.test/office';self.offered()
  self.assertIn('error',self.bridge.office_restart_update('98.0.0'))
  with patch('office_desktop.sys.frozen',False):
   self.assertIn('installed Windows',self.bridge.office_restart_update('99.0.0')['error'])
  self.window.get_current_url.return_value='https://store.test/pos'
  self.assertIn('error',self.bridge.office_restart_update('99.0.0'))
  self.stage.assert_not_called();self.launch.assert_not_called();self.unchanged()

 def test_unsaved_work_prevents_download_or_close(self):
  self.offered();self.window.evaluate_js.return_value=False
  self.assertIn('Save or finish',self.bridge.office_restart_update('99.0.0')['error'])
  self.stage.assert_not_called();self.launch.assert_not_called();self.window.destroy.assert_not_called()
  self.assertFalse(self.bridge._manual_installing);self.unchanged()

 def test_download_failure_restores_window_and_can_retry(self):
  self.offered();self.stage.side_effect=ValueError('Installer checksum mismatch. Nothing was installed.')
  self.assertIn('checksum',self.bridge.office_restart_update('99.0.0')['error'])
  self.window.evaluate_js.assert_any_call('window.officeUpdateUnfreeze?.()')
  self.launch.assert_not_called();self.window.destroy.assert_not_called()
  self.assertFalse(self.bridge._manual_installing);self.stage.side_effect=None
  self.assertEqual(self.bridge.office_restart_update('99.0.0'),{'ok':True});self.unchanged()

 def test_session_or_work_changes_during_download_abort_handoff(self):
  self.offered();self.window.evaluate_js.side_effect=[True,False,None]
  self.assertIn('cannot restart safely',self.bridge.office_restart_update('99.0.0')['error'])
  self.launch.assert_not_called();self.window.destroy.assert_not_called();self.unchanged()

 def test_only_one_download_and_close_waits_for_handoff(self):
  self.offered();started=threading.Event();release=threading.Event();results=[]
  def stage(*args):
   started.set();self.assertTrue(release.wait(10));return Path(self.tmp.name)/'installer.exe','a'*64
  self.stage.side_effect=stage
  worker=threading.Thread(target=lambda:results.append(self.bridge.office_restart_update('99.0.0')))
  worker.start()
  try:
   self.assertTrue(started.wait(5))
   self.assertIn('already in progress',self.bridge.office_check_update()['error'])
   self.assertIn('already in progress',self.bridge.office_restart_update('99.0.0')['error'])
   self.assertIn('Wait for the update',self.bridge.office_close()['error'])
   self.launch.assert_not_called();self.window.destroy.assert_not_called()
  finally:release.set();worker.join(10)
  self.assertEqual(results,[{'ok':True}]);self.stage.assert_called_once_with(self.offer,self.settings)
  self.launch.assert_called_once();self.window.destroy.assert_called_once()
  self.assertTrue(self.bridge._exiting);self.unchanged()

 def test_failure_to_close_cancels_the_waiting_helper(self):
  self.offered();self.window.destroy.side_effect=OSError('Close failed')
  self.assertIn('Close failed',self.bridge.office_restart_update('99.0.0')['error'])
  self.launch.return_value.terminate.assert_called_once()
  self.assertFalse(self.bridge._exiting);self.assertFalse(self.bridge._manual_installing);self.unchanged()


if __name__=='__main__':unittest.main()
