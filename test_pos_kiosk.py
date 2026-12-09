from test_ui_helpers import clock_in_test_user
import hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import server
from pos_kiosk import KioskStore,KioskBridge
from test_update_coordination import CoordinatorFixture

class StoreTests(unittest.TestCase):
 def test_minimize_lock_persistence_binding_and_failed_save(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'settings.json';s=KioskStore(path);s.data.update(server='http://localhost:8080',custom={'printer':'Sample printer'});s.set_passcode('123456','123456')
   before=dict(s.data);b=KioskBridge(s,'http://localhost:8080');w=Mock();b._window=w;w.get_current_url.return_value='http://localhost:8080/pos?kiosk=1'
   layout=w._desktop_layout;layout.ready=True
   def approval(enabled=True):return dict(purpose='desk-minimize-lock',device=s.data['device'],nonce=b._nonce,enabled=enabled)
   b._redeem_remote=Mock(return_value=approval())
   self.assertTrue(b.set_minimize_lock('a'*64)['minimize_locked']);layout.set_minimize_locked.assert_called_with(True)
   saved=KioskStore(path);self.assertTrue(saved.data.pop('minimize_locked'));self.assertEqual(saved.data,before)
   # A save failure restores the previous live window state and preserves disk.
   b._redeem_remote.return_value=approval(False);old=path.read_bytes();layout.reset_mock()
   with patch.object(KioskStore,'save',side_effect=OSError('disk unavailable')):self.assertIn('error',b.set_minimize_lock('a'*64))
   self.assertEqual(path.read_bytes(),old);self.assertEqual([call.args[0] for call in layout.set_minimize_locked.call_args_list],[False,True])
   layout.reset_mock()
   for update in ({'purpose':'passcode'},{'device':'c'*32},{'nonce':'d'*64},{'enabled':'false'}):
    b._redeem_remote.return_value=dict(approval(False),**update);self.assertIn('error',b.set_minimize_lock('a'*64))
   layout.set_minimize_locked.assert_not_called();self.assertEqual(path.read_bytes(),old)
   b._redeem_remote.return_value=approval(False);self.assertFalse(b.set_minimize_lock('a'*64)['minimize_locked']);self.assertFalse(KioskStore(path).data['minimize_locked'])
   self.assertEqual(KioskStore(path).data['passcode'],before['passcode'])
   saved=KioskStore(path);saved.data['minimize_locked']='false';saved.save()
   with self.assertRaises(ValueError):KioskStore(path)

 def test_minimize_lock_cannot_be_changed_by_another_page(self):
  with tempfile.TemporaryDirectory() as tmp:
   s=KioskStore(Path(tmp)/'settings.json');s.set_passcode('123456','123456');b=KioskBridge(s,'http://localhost:8080');b._window=Mock();b._redeem_remote=Mock()
   for page in ('https://other.example/pos','http://localhost:8080/office','http://localhost:8080/'):
    b._window.get_current_url.return_value=page;self.assertIn('error',b.set_minimize_lock('a'*64))
   b._redeem_remote.assert_not_called()
   b._window.get_current_url.side_effect=['http://localhost:8080/pos','http://localhost:8080/pos','https://other.example/pos']
   b._redeem_remote.return_value=dict(purpose='desk-minimize-lock',device=s.data['device'],nonce=b._nonce,enabled=True)
   self.assertIn('error',b.set_minimize_lock('a'*64));b._window._desktop_layout.set_minimize_locked.assert_not_called()

 def test_pin_focus_only_on_foreground_trusted_sign_in(self):
  import sys,types
  with tempfile.TemporaryDirectory() as tmp,patch.dict(sys.modules,{'System':types.SimpleNamespace(Action=lambda callback:callback)}):
   b=KioskBridge(KioskStore(Path(tmp)/'settings.json'),'http://localhost:8080');w=Mock();b._window=w
   w.get_current_url.return_value='http://localhost:8080/pos?kiosk=1';w.evaluate_js.return_value=True
   form=w.native;form.IsDisposed=False;form.ContainsFocus=True;form.BeginInvoke.side_effect=lambda callback:callback()
   self.assertTrue(b.focus_pin()['focused']);form.browser.webview.Focus.assert_called_once()
   form.browser.webview.CoreWebView2.ExecuteScriptAsync.assert_called_once()
   form.browser.webview.Focus.reset_mock();form.ContainsFocus=False;b.focus_pin();form.browser.webview.Focus.assert_not_called()
   form.ContainsFocus=True;w.evaluate_js.return_value=False;self.assertFalse(b.focus_pin()['focused']);form.browser.webview.Focus.assert_not_called()
   w.evaluate_js.return_value=True;w.get_current_url.return_value='https://other.example/pos';self.assertFalse(b.focus_pin()['focused']);form.browser.webview.Focus.assert_not_called()

 def test_storage_lockout_and_change(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'settings.json';path.write_text(json.dumps({'server':'http://localhost:8080'}))
   now=[100];s=KioskStore(path,lambda:now[0]);s.set_passcode('123456','123456')
   self.assertNotIn('123456',path.read_text());self.assertEqual(s.data['server'],'http://localhost:8080')
   for _ in range(5):self.assertFalse(s.verify('654321'))
   s=KioskStore(path,lambda:now[0])
   with self.assertRaises(ValueError):s.verify('123456')
   now[0]=161;self.assertTrue(s.verify('123456'))
   with self.assertRaises(ValueError):s.set_passcode('111111','222222')
   s.set_passcode('987654','987654');self.assertFalse(s.verify('123456'));self.assertTrue(s.verify('987654'))
   path.write_text('{broken')
   with self.assertRaises(ValueError):KioskStore(path)

 def test_native_boundary_and_work_guard(self):
  with tempfile.TemporaryDirectory() as tmp:
   s=KioskStore(Path(tmp)/'settings.json');b=KioskBridge(s,'http://localhost:8080');w=Mock();b._window=w
   w.get_current_url.return_value='http://localhost:8080/pos?kiosk=1';w.evaluate_js.return_value=True
   self.assertFalse(b._closing());w.destroy.assert_not_called()
   b._redeem=lambda token:dict(admin=True,device=s.data['device'],nonce=b._nonce)
   self.assertTrue(b.configure_passcode('a'*64,'123456','123456')['ok'])
   self.assertIn('error',b.request_exit('000000'));w.destroy.assert_not_called()
   w.evaluate_js.return_value=False;self.assertIn('error',b.request_exit('123456'));w.destroy.assert_not_called()
   w.evaluate_js.return_value=True;self.assertTrue(b.open_operations('pos')['ok']);w.load_url.assert_called_with('http://localhost:8080/pos?kiosk=1')
   self.assertTrue(b.open_operations('delivery:123')['ok']);w.load_url.assert_called_with('http://localhost:8080/#pos-delivery-123')
   for invalid in ('delivery:0','delivery:123/elsewhere','delivery:https://example.com'):
    self.assertIn('error',b.open_operations(invalid))
   w.evaluate_js.return_value=False;self.assertIn('error',b.open_operations('delivery:123'));w.evaluate_js.return_value=True
   w.get_current_url.return_value='https://other.example/pos';self.assertIn('error',b.request_exit('123456'))
   self.assertIn('error',b.configure_passcode('a'*64,'111111','111111'))
   w.get_current_url.return_value='http://localhost:8080/';self.assertTrue(b.request_exit('123456')['ok']);w.destroy.assert_called_once();self.assertTrue(b._closing())

class OfficeDeviceTests(unittest.TestCase):
 def test_office_passcode_change_is_seen_by_running_desk(self):
  from office_desktop import OfficeBridge
  with tempfile.TemporaryDirectory() as tmp,patch.dict('os.environ',{'APPDATA':tmp}):
   path=Path(tmp)/'MGCYFCPOS'/'settings.json'
   store=KioskStore(path);store.data['server']='http://localhost:8080';store.set_passcode('123456','123456')
   desk=KioskBridge(store,'http://localhost:8080');desk._window=Mock();desk._window.get_current_url.return_value='http://localhost:8080/pos';desk._window.evaluate_js.return_value=True
   office=OfficeBridge('http://localhost:8080');office._window=Mock();office._window.get_current_url.return_value='http://localhost:8080/office'
   info=office.office_kiosk_info();self.assertTrue(info['configured'])
   office._kiosk._redeem=lambda token:dict(admin=True,device=info['device'],nonce=info['nonce'])
   self.assertTrue(office.office_configure_passcode('a'*64,'987654','987654')['ok'])
   self.assertIn('error',desk.request_exit('123456'));desk._window.destroy.assert_not_called()
   self.assertTrue(desk.request_exit('987654')['ok'])
   other=OfficeBridge('http://other.example');self.assertTrue(other.office_kiosk_info()['unavailable'])

class ApprovalTests(unittest.TestCase):
 def setUp(self):self.f=CoordinatorFixture();server.POS_KIOSK_APPROVALS.clear();server.POS_WINDOW_LOCK_APPROVALS.clear()
 def tearDown(self):self.f.close();server.POS_KIOSK_APPROVALS.clear();server.POS_WINDOW_LOCK_APPROVALS.clear()
 def test_minimize_lock_admin_delegation_binding_and_no_passcode_privilege(self):
  clock_in_test_user(self.f.call,'Employee')
  f=self.f;body=dict(device='a'*32,nonce='b'*64,enabled=True);employee=f.client('b');anonymous=f.client('c')
  f.call('login',dict(name='Employee',password='testpassword'),employee)
  self.assertEqual(f.call('pos/window-lock-approval',body,anonymous)[0],401)
  self.assertEqual(f.call('pos/window-lock-approval',body,employee)[0],403)
  self.assertIn('manage_pos_window',f.call('roles')[1]['groups']['Point of Sale'])
  f.call('admin/permissions',dict(name='Employee',grants={'use_pos':True,'manage_pos':True},can_create=False,see_requests=False))
  self.assertEqual(f.call('pos/window-lock-approval',body,employee)[0],403)
  f.call('admin/permissions',dict(name='Employee',grants={'use_pos':True,'manage_pos_window':True},can_create=False,see_requests=False))
  token=f.call('pos/window-lock-approval',body,employee)[1]['token'];request=dict(body,token=token)
  self.assertEqual(f.call('pos/kiosk-redeem',request,anonymous)[0],403)
  self.assertEqual(f.call('pos/window-lock-redeem',dict(request,nonce='c'*64),anonymous)[0],403)
  self.assertEqual(f.call('pos/window-lock-redeem',dict(request,device='c'*32),anonymous)[0],403)
  code,result=f.call('pos/window-lock-redeem',dict(request,enabled=False),anonymous)
  self.assertEqual(code,200);self.assertTrue(result['enabled']);self.assertEqual(result['purpose'],'desk-minimize-lock');self.assertNotIn('admin',result)
  self.assertEqual(f.call('pos/window-lock-redeem',request,anonymous)[0],403)
  self.assertEqual(f.call('pos/kiosk-approval',body,employee)[0],403)
  self.assertEqual(f.call('pos/window-lock-approval',dict(body,enabled='false'))[0],400)
  token=f.call('pos/window-lock-approval',dict(body,enabled=False))[1]['token']
  self.assertFalse(f.call('pos/window-lock-redeem',dict(body,token=token),anonymous)[1]['enabled'])
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM pos_sales').fetchone()[0],0)
   self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action LIKE 'Authorized DESK minimize lock%'").fetchone()[0],2)

 def test_minimize_lock_approvals_recheck_roles_expiry_and_signout(self):
  clock_in_test_user(self.f.call,'Employee')
  f=self.f;body=dict(device='a'*32,nonce='b'*64,enabled=True);employee=f.client('b');anonymous=f.client('c')
  f.call('login',dict(name='Employee',password='testpassword'),employee)
  with server.connect() as c:
   role=c.execute('INSERT INTO permission_roles(name,body) VALUES(?,?)',('Window manager',json.dumps({'manage_pos_window':True}))).lastrowid
   c.execute('INSERT INTO user_roles(name,role_id) VALUES(?,?)',('Employee',role))
  token=f.call('pos/window-lock-approval',body,employee)[1]['token']
  with server.connect() as c:c.execute('UPDATE permission_roles SET body=? WHERE id=?',('{}',role))
  self.assertEqual(f.call('pos/window-lock-redeem',dict(body,token=token),anonymous)[0],403)
  token=f.call('pos/window-lock-approval',body)[1]['token'];server.POS_WINDOW_LOCK_APPROVALS[hashlib.sha256(token.encode()).hexdigest()]['expires']=0
  self.assertEqual(f.call('pos/window-lock-redeem',dict(body,token=token),anonymous)[0],403)
  token=f.call('pos/window-lock-approval',body)[1]['token'];f.call('logout',{})
  self.assertEqual(f.call('pos/window-lock-redeem',dict(body,token=token),anonymous)[0],403)
 def test_admin_only_bound_one_use_expiry_and_revocation(self):
  f=self.f;body=dict(device='a'*32,nonce='b'*64)
  employee=f.client('b');f.call('login',dict(name='Employee',password='testpassword'),employee)
  f.call('admin/permissions',dict(name='Employee',grants={'manage_pos':True,'use_pos':True},can_create=False,see_requests=False))
  self.assertEqual(f.call('pos/kiosk-approval',body,employee)[0],403)
  anonymous=f.client('c');self.assertEqual(f.call('pos/kiosk-approval',body,anonymous)[0],401)
  token=f.call('pos/kiosk-approval',body)[1]['token'];request=dict(body,token=token)
  self.assertEqual(f.call('pos/kiosk-redeem',dict(request,nonce='c'*64),anonymous)[0],403)
  self.assertEqual(f.call('pos/kiosk-redeem',request,anonymous)[0],200)
  self.assertEqual(f.call('pos/kiosk-redeem',request,anonymous)[0],403)
  token=f.call('pos/kiosk-approval',body)[1]['token'];server.POS_KIOSK_APPROVALS[hashlib.sha256(token.encode()).hexdigest()]['expires']=0
  self.assertEqual(f.call('pos/kiosk-redeem',dict(body,token=token),anonymous)[0],403)
  token=f.call('pos/kiosk-approval',body)[1]['token']
  with server.connect() as c:c.execute("UPDATE users SET admin=0 WHERE name='Admin'")
  self.assertEqual(f.call('pos/kiosk-redeem',dict(body,token=token),anonymous)[0],403)

if __name__=='__main__':unittest.main()
