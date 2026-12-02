import os
"""Hidden native OFFICE client against isolated shared server data."""
import tempfile,time,traceback
from pathlib import Path
from unittest.mock import Mock,patch
import webview
from office_desktop import office_window
import desktop_startup
from test_native_window_helpers import check_desktop_window, native_state, wait_native_state
from test_update_coordination import CoordinatorFixture

def run():
 import faulthandler
 faulthandler.dump_traceback_later(240,exit=True)
 f=CoordinatorFixture();tmp=tempfile.TemporaryDirectory();errors=[];os.environ['APPDATA']=tmp.name;w=office_window(f'http://127.0.0.1:{f.port}',Path(tmp.name),hidden=True)
 def wait(js):
  for _ in range(150):
   try:
    if w.events.loaded.is_set() and w.evaluate_js("document.readyState==='complete' && ("+js+")"):return
   except Exception:pass
   time.sleep(.1)
  raise AssertionError('Timed out: '+js)
 def test():
  try:
   assert w.events.loaded.wait(90), 'WebView2 did not initialize within 90 seconds'
   wait("document.querySelector('#login') && typeof officeAction==='function'")
   check_desktop_window(w)
   w.minimize();wait_native_state(w,'Minimized')
   w.evaluate_js("document.querySelector('#login [name=name]').value='Admin';document.querySelector('#login [name=password]').value='wrong-test-password';document.querySelector('#login').requestSubmit()")
   wait("document.querySelector('#authError').textContent.length>0")
   assert native_state(w)['state']=='Minimized', 'Failed sign-in must not undo Minimize'
   w.evaluate_js("document.querySelector('#login [name=name]').value='Admin';document.querySelector('#login [name=password]').value='testpassword';document.querySelector('#login').requestSubmit()")
   wait("document.querySelector('#officeTiles [data-office-category=staff]') && document.querySelector('#officeTiles [data-office-category=accounts]')")
   assert native_state(w)['state']=='Minimized', 'Successful sign-in must not undo Minimize'
   w.restore();wait_native_state(w,'Maximized')
   wait("document.querySelector('#nativeTerminalForm')")
   w.evaluate_js("document.querySelector('#nativeTerminalForm').requestSubmit()")
   wait("document.querySelector('#nativeTerminalStatus').textContent.includes('Registered') && !document.querySelector('#nativeTerminalSetup').open")
   w.restore()
   w.evaluate_js('boot()');time.sleep(.3)
   assert native_state(w)['state']=='Maximized', 'Refresh must keep OFFICE at desktop size'
   w.evaluate_js("document.querySelector('#signOut').click()")
   wait("!document.querySelector('#auth').hidden")
   w.evaluate_js("document.querySelector('#login [name=name]').value='Admin';document.querySelector('#login [name=password]').value='testpassword';document.querySelector('#login').requestSubmit()")
   wait("user && document.querySelector('#auth').hidden && document.querySelector('#officeTiles [data-office-category=staff]')")
   assert native_state(w)['state']=='Maximized', 'A new sign-in keeps the same desktop-sized window'
   w.evaluate_js("officeAction('users')")
   wait("document.querySelector('#officeUserRows').textContent.includes('Employee')")
   w.evaluate_js("let field=document.querySelector('#officeAddUser [name=name]');field.value='Unsaved sample';field.dispatchEvent(new Event('input',{bubbles:true}))")
   assert w.evaluate_js('unfinished()')
   w.destroy();time.sleep(.3)
   wait("document.querySelector('#posStatus').textContent.includes('before closing OFFICE')")
   w.evaluate_js("document.querySelector('#officeAddUser').reset()")
   wait('!unfinished()')
   # Exercise the real WebView bridge, but never download or launch an installer.
   offer={'app':'office','current':'1.22.0','version':'99.0.0','name':'OFFICE test update'}
   with patch.object(desktop_startup,'check_release',return_value=offer),patch.object(desktop_startup,'stage_installer',side_effect=OSError('Test download interrupted')) as stage,patch.object(desktop_startup,'launch_installer',return_value=Mock()) as launch,patch('office_desktop.sys.frozen',True,create=True):
    w.evaluate_js("document.querySelector('#nativeTerminalStatus').click()")
    wait("document.querySelector('#nativeTerminalSetup').open")
    w.evaluate_js("document.querySelector('#nativeOfficeCheckUpdate').click()")
    wait("!document.querySelector('#nativeOfficeRestartUpdate').hidden")
    w.evaluate_js("document.querySelector('#nativeOfficeRestartUpdate').click()")
    wait("document.querySelector('#nativeOfficeUpdateStatus').textContent.includes('Test download interrupted')")
    assert w.evaluate_js('!document.body.inert && !posUpdateInstalling'), 'Failed download must unlock OFFICE'
    launch.assert_not_called()
    stage.side_effect=None;stage.return_value=(Path(tmp.name)/'unused-installer.exe','a'*64)
    w.evaluate_js("document.querySelector('#nativeOfficeRestartUpdate').click()")
    assert w.events.closed.wait(15),'Consented OFFICE update must close the native window'
    launch.assert_called_once();assert launch.call_args.args[0]==offer
  except Exception:
   errors.append(traceback.format_exc());print(errors[-1],flush=True)
   try:w.evaluate_js('changedForms.clear();posPending=null;writeCount=0;posBusy=false');w.destroy()
   except Exception:pass
 try:
  webview.start(test,gui='edgechromium',debug=False,private_mode=True,storage_path=str(Path(tmp.name)/'webview'))
  if errors:raise AssertionError(errors[0])
  print('PASS OFFICE desktop size, minimize, shared users, unsaved-work close guard, native update failure recovery and consented restart handoff')
 finally:
  f.close()
  for _ in range(30):
   try:tmp.cleanup();break
   except PermissionError:time.sleep(.2)
if __name__=='__main__':run()
