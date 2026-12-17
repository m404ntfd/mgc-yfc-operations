import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import desktop_startup
from pos_kiosk import KioskBridge
from store_ops_desktop import OrderDisplay


class LoginUpdateTests(unittest.TestCase):
    def test_installer_modes(self):
        root=Path(__file__).parent
        suite=(root/'installer/suite.iss').read_text(encoding='utf8')
        child=(root/'installer/store_ops.iss').read_text(encoding='utf8')
        self.assertIn('Name: "orders"; Description: "Print Shop Order Manager (order station)"',suite)
        self.assertIn('Types: orders',suite)
        self.assertIn("if WizardIsComponentSelected('orders') then Params := Params + ' /SHOWORDERS=1'",suite)
        self.assertIn("if WizardIsComponentSelected('ops') then Params := Params + ' /SHOWOPS=1'",suite)
        self.assertEqual(suite.count("WizardIsComponentSelected('ops') or WizardIsComponentSelected('orders')"),2)
        self.assertEqual(suite.count("RunInstaller('CoastYouth Retail STORE OPS'"),1)
        self.assertIn("or not ShowOrders",child)
        self.assertEqual(child.count('Parameters: "--print-orders"; IconFilename:'),2)
        self.assertEqual(child.count('Check: ShowOrders'),2)
        self.assertEqual(child.count('Check: ShowOps'),3)
        self.assertTrue((root/'assets/print-order-manager.ico').is_file())

    def test_manager_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            exe=folder/'station.exe'
            exe.write_bytes(b'test')
            package=folder/'test-package.exe'
            package.write_bytes(b'test')
            with patch.object(desktop_startup.sys,'executable',str(exe)),patch.object(desktop_startup.sys,'frozen',True,create=True),patch.object(desktop_startup.sys,'argv',[str(exe),'--print-orders']),patch.object(desktop_startup.subprocess,'Popen'):
                desktop_startup.launch_installer(dict(app='ops',version='1.2.3'),folder/'settings.json',package,hashlib.sha256(b'test').hexdigest())
                self.assertTrue(json.loads((folder/'install.json').read_text())['print_orders'])

    def test_login_update_protects_active_work(self):
        for kind in ('orders','desk'):
            origin='https://store.test'
            bridge=OrderDisplay(origin) if kind=='orders' else KioskBridge(Mock(path=Path('test-settings.json')),origin)
            window=bridge._window=Mock()
            window.get_current_url.return_value=origin+('/print-order-manager' if kind=='orders' else '/pos')
            window.evaluate_js.return_value=True
            offer=dict(app='ops' if kind=='orders' else 'pos',version='99.0.0',minimum_server='0.71.0')
            with patch.object(desktop_startup,'check_release',return_value=offer),patch('store_ops_updates.server_version',return_value='1.0.0'),patch.object(desktop_startup.sys,'frozen',True,create=True),patch.object(desktop_startup,'stage_installer',return_value=('test','digest')) as stage,patch.object(desktop_startup,'launch_installer') as launch:
                self.assertTrue(getattr(bridge,kind+'_check_update')()['available'])
                restart=getattr(bridge,kind+'_restart_update')
                window.evaluate_js.side_effect=lambda script:'Freeze' not in script
                self.assertIn('error',restart(offer['version']))
                stage.assert_not_called()
                window.evaluate_js.side_effect=lambda script:'CanRestart' not in script
                self.assertIn('error',restart(offer['version']))
                launch.assert_not_called()
                window.destroy.assert_not_called()
                window.evaluate_js.side_effect=None
                self.assertTrue(restart(offer['version'])['ok'])
                launch.assert_called_once()
