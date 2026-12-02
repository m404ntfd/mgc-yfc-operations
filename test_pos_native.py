"""Real hidden WebView2 integration; isolated server and local device settings."""
import os,tempfile,time,traceback
from pathlib import Path
import webview
from pos_kiosk import KioskStore
from pos_desktop import pos_window
from test_native_window_helpers import check_desktop_window,check_minimize_lock
from test_update_coordination import CoordinatorFixture

def run():
 import faulthandler
 faulthandler.dump_traceback_later(240,exit=True)
 f=CoordinatorFixture();tmp=tempfile.TemporaryDirectory();errors=[]
 os.environ['APPDATA']=tmp.name
 store=KioskStore(Path(tmp.name)/'settings.json');origin=f'http://127.0.0.1:{f.port}'
 store.data['minimize_locked']=True;store.save();store=KioskStore(store.path)
 w=pos_window(origin,store,hidden=True);bridge=w._kiosk_bridge
 w.events.loaded+=lambda:print('Native page loaded',flush=True)
 def wait(js):
  for _ in range(100):
   try:
    if w.events.loaded.is_set() and w.evaluate_js("document.readyState==='complete' && ("+js+")"):return
   except Exception:pass
   time.sleep(.1)
  print('Focus state:',w.evaluate_js("({ready:window.deskPinReady?.(),authHidden:document.getElementById('auth')?.hidden,passwordHidden:document.getElementById('login')?.hidden,active:document.activeElement?.tagName,name:document.activeElement?.name,dialogs:document.querySelectorAll('dialog[open]').length})"),flush=True)
  raise AssertionError('Timed out: '+js)
 def navigate(tool):
  # Startup registration can begin between a readiness read and the native
  # navigation request. Retry only that busy veto, without bypassing the guard.
  deadline=time.monotonic()+10
  while True:
   result=bridge.open_operations(tool)
   if result.get('ok'):return
   assert result.get('error')=='Finish or save your current work first.',result
   if time.monotonic()>=deadline:raise AssertionError(result)
   time.sleep(.1)
 def test():
  try:
   # Cold WebView2 initialization on hosted Windows can exceed the application's
   # own UI wait. Keep that separate without relaxing any functional assertion.
   assert w.events.loaded.wait(90), 'WebView2 did not initialize within 90 seconds'
   wait("window.pywebview && document.querySelector('#posExitButton') && !document.querySelector('#posExitButton').hidden")
   wait("window.deskPinReady && window.deskPinReady() && document.activeElement===document.querySelector('#deskPinForm [name=pin]')")
   assert bridge.focus_pin().get('focused')
   check_minimize_lock(w)
   w.evaluate_js("document.querySelector('#login [name=name]').value='Admin';document.querySelector('#login [name=password]').value='testpassword';document.querySelector('#login').requestSubmit()")
   wait("document.querySelector('#kioskSetupDialog').open")
   w.evaluate_js("document.querySelector('#kioskPasscodeForm [name=code]').value='123456';document.querySelector('#kioskPasscodeForm [name=confirm]').value='123456';document.querySelector('#kioskPasscodeForm').requestSubmit()")
   wait("document.body.dataset.kiosk==='ready'");assert KioskStore(store.path).verify('123456')
   wait("document.querySelector('#nativeTerminalForm')")
   w.evaluate_js("document.querySelector('#nativeTerminalForm').requestSubmit()")
   wait("document.querySelector('#nativeTerminalStatus').textContent.includes('Registered') && !document.querySelector('#nativeTerminalSetup').open")
   # Change the actual Windows control through the permission-protected UI.
   wait("!document.querySelector('#deskMinimizeLock').hidden")
   w.evaluate_js("document.querySelector('#deskMinimizeLock').click()")
   wait("document.querySelector('#deskMinimizeLockForm')")
   assert w.evaluate_js("document.querySelector('#deskMinimizeLockForm [name=enabled]').checked")
   w.evaluate_js("document.querySelector('#deskMinimizeLockForm [name=enabled]').checked=false;document.querySelector('#deskMinimizeLockForm').requestSubmit()")
   wait("!document.querySelector('#deskMinimizeLockForm') && !kioskBusy")
   assert not KioskStore(store.path).data['minimize_locked'];check_desktop_window(w)
   w.evaluate_js("document.querySelector('#deskMinimizeLock').click()")
   wait("document.querySelector('#deskMinimizeLockForm')")
   w.evaluate_js("document.querySelector('#deskMinimizeLockForm [name=enabled]').checked=true;document.querySelector('#deskMinimizeLockForm').requestSubmit()")
   wait("!document.querySelector('#deskMinimizeLockForm') && !kioskBusy")
   assert KioskStore(store.path).data['minimize_locked'];check_minimize_lock(w)
   # Native Close (X) must veto closing and show the same password form.
   w.destroy()
   wait("document.querySelector('#posExitDialog').open")
   w.evaluate_js("document.querySelector('#posExitForm [name=code]').value='000000';document.querySelector('#posExitForm').requestSubmit()")
   wait("document.querySelector('#posExitError').textContent.includes('Incorrect')")
   assert not bridge._exiting
   w.evaluate_js("document.querySelector('#posExitCancel').click()")
   for tool,target in [('clock','#workforce'),('reservations','#schedule'),('paging','#paging')]:
    wait('window.posKioskCanLeave && window.posKioskCanLeave()');print('Opening',tool,flush=True);navigate(tool)
    wait("document.querySelector('#returnNativePos') && document.querySelector('"+target+"') && !document.querySelector('"+target+"').hidden")
    wait('window.posKioskCanLeave && window.posKioskCanLeave()');print('Returning to POS',flush=True);navigate('pos')
    wait("location.pathname==='/pos' && document.body.dataset.kiosk==='ready' && !document.querySelector('#posRoot').hidden")
   wait('window.posKioskCanLeave && window.posKioskCanLeave()');navigate('office')
   wait("document.querySelector('#officeHub') && !document.querySelector('#officeHub').hidden && document.body.dataset.kiosk==='ready'")
   assert bridge._trusted();assert bridge._closing() is False
   wait("document.querySelector('#posExitDialog').open");w.evaluate_js("document.querySelector('#posExitCancel').click()")
   w.evaluate_js("document.querySelector('#posAdmin').open=true;document.querySelector('#changeKioskPasscode').click();document.querySelector('#kioskPasscodeForm [name=code]').value='987654';document.querySelector('#kioskPasscodeForm [name=confirm]').value='987654';document.querySelector('#kioskPasscodeForm').requestSubmit()")
   wait("!document.querySelector('#kioskSetupDialog').open && !kioskBusy")
   assert not KioskStore(store.path).verify('123456');assert KioskStore(store.path).verify('987654')
   wait('window.posKioskCanLeave && window.posKioskCanLeave()');navigate('pos')
   # load_url returns before navigation finishes; the previous OFFICE document
   # also contains POS form elements and may still report kiosk readiness.
   wait("location.pathname==='/pos' && document.body.dataset.kiosk==='ready' && !document.querySelector('#posRoot').hidden")
   wait('window.posKioskCanLeave && window.posKioskCanLeave()')
   # Use a current, visible editor instead of the retired hidden manual-item
   # form. Verify the dirty entry itself, not transient startup busy state.
   w.evaluate_js("document.querySelector('#deskMinimizeLock').click()")
   wait("document.querySelector('#deskMinimizeLockForm')?.closest('dialog').open")
   w.evaluate_js("document.querySelector('#deskMinimizeLockForm [name=enabled]').click()")
   wait("changedForms.has(document.querySelector('#deskMinimizeLockForm')) && unfinished() && !window.posKioskCanLeave()")
   denied=bridge.request_exit('987654')
   assert denied.get('error')=='Finish or save your current work before exiting.',denied
   assert not bridge._exiting
   w.evaluate_js("document.querySelector('#deskMinimizeLockCancel').click()")
   wait("!document.querySelector('#deskMinimizeLockForm') && !unfinished()")
   assert KioskStore(store.path).data['minimize_locked']
   assert bridge.request_exit('987654').get('ok')
  except Exception:
   errors.append(traceback.format_exc());print(errors[-1],flush=True);bridge._exiting=True;w.destroy()
 try:
  webview.start(test,gui='edgechromium',debug=False,private_mode=True,storage_path=str(Path(tmp.name)/'webview'))
  if errors:raise AssertionError(errors[0])
  print('PASS DESK saved minimize lock at launch, permission-protected toggle, native Close password, minimize/restore and unfinished-work exit guard')
 finally:
  f.close()
  # WebView2 subprocesses can retain cache handles briefly after the window closes.
  for _ in range(30):
   try:tmp.cleanup();break
   except PermissionError:time.sleep(.2)

if __name__=='__main__':run()
