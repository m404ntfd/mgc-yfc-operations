"""Full-screen POS launcher with device-local administrator exit protection."""
import json,os,sys
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

from pos_updater import VERSION
from desktop_connection import server_url, connect_before_open
from desktop_window import desktop_window

def pos_window(address,store,setup=False,hidden=False):
 from pos_kiosk import KioskBridge
 address=server_url(address)
 bridge=KioskBridge(store,address)
 window=desktop_window('CoastYouth Retail DESK',address+'/pos?kiosk=1'+('&setup=1' if setup else ''),js_api=bridge,hidden=hidden,confirm_close=False,fullscreen=True,minimize_locked=store.data.get('minimize_locked',False))
 bridge._window=window
 window._kiosk_bridge=bridge
 window.events.closing+=bridge._closing
 window.events.loaded+=bridge._focus_pin_ready
 window.events.loaded+=bridge._loaded
 window.events.shown+=bridge._focus_pin_ready
 return window

def open_pos(address,store,setup=False):
 import webview
 pos_window(address,store,setup=setup)
 webview.settings['OPEN_DEVTOOLS_IN_DEBUG']=False
 webview.start(gui='edgechromium',debug=False,private_mode=False,storage_path=str(store.path.parent/'webview'))

def main():
 if '--apply-pos-update' in sys.argv:
  from pos_updater import apply_update
  apply_update(sys.argv[sys.argv.index('--apply-pos-update')+1]);return
 if '--smoke-test' in sys.argv:
  # Ensure the connection-only bridge and its TLS adapter survive packaging.
  from clover_desktop import check_from_desk
  from clover_connection import device_address
  from pos_kiosk import KioskBridge
  assert callable(check_from_desk) and callable(KioskBridge.clover_connection_check)
  assert device_address('192.168.2.50')=='192.168.2.50'
  from desktop_update_security import update_ssl_context
  update_ssl_context()  # Fail packaging checks if the bundled trust roots are missing.
  assert server_url('localhost:8080')=='http://localhost:8080'
  assert server_url('https://store.example/')=='https://store.example'
  for bad in ['file:///C:/data','https://user:password@example.com','https://example.com/path']:
   try:server_url(bad)
   except ValueError:pass
   else:raise AssertionError('Unsafe URL accepted')
  root=tk.Tk();root.withdraw();root.destroy()
  # Exercise the packaged WebView2 runtime, not just the configuration dialog.
  import webview,tempfile,time
  failures=[]
  window=desktop_window('POS startup check',html='<html><body>POS startup check</body></html>',hidden=True,fullscreen=True)
  def check():
   try:
    if not window.events.loaded.wait(20):raise RuntimeError('WebView2 did not load')
    assert window.evaluate_js('1+1')==2
    assert window.fullscreen and window.frameless and not window.resizable
    assert window._desktop_layout.ready
   except Exception as e:failures.append(str(e))
   finally:window.destroy()
  try:webview.start(check,gui='edgechromium',private_mode=True)
  except Exception:raise SystemExit(1)
  raise SystemExit(1 if failures else 0)
 # One shell per Windows login prevents competing passcode/settings writes.
 import ctypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_bool,ctypes.c_wchar_p]
 kernel.CreateMutexW.restype=ctypes.c_void_p
 mutex=kernel.CreateMutexW(None,False,'Local\\MGCYFCPOS')
 if not mutex:raise OSError('Unable to protect the POS session.')
 if ctypes.get_last_error()==183:
  root=tk.Tk();root.withdraw();messagebox.showinfo('Point of Sale','Point of Sale is already running on this Windows login.');root.destroy();return
 settings=Path(os.environ.get('APPDATA',str(Path.home())))/'MGCYFCPOS'/'settings.json'
 from desktop_startup import startup_update
 if startup_update('pos',VERSION,settings):return
 from pos_kiosk import KioskStore
 try:store=KioskStore(settings)
 except ValueError as e:
  root=tk.Tk();root.withdraw();messagebox.showerror('POS protection needs attention',str(e));root.destroy();return
 address='http://localhost:8080'
 try:address=server_url(json.loads(settings.read_text())['server'])
 except (OSError,ValueError,KeyError):pass
 def authorize(candidate,parent):
  if not store.configured:return True
  from tkinter.simpledialog import askstring
  code=askstring('Administrator exit passcode','Enter the current exit passcode to change servers:',show='*',parent=parent)
  if code is None:return False
  if not store.verify(code):raise ValueError('Incorrect admin passcode.')
  return True
 def save(candidate):
  previous=dict(store.data);store.data['server']=candidate
  try:store.save()
  except Exception:store.data=previous;raise
 registration=[not store.data.get('server') or '--configure' in sys.argv]
 address=connect_before_open('pos',address,save,configure=registration[0],authorize=authorize,on_register=lambda:registration.__setitem__(0,True))
 if not address:return
 try:open_pos(address,store,setup=registration[0])
 except Exception as e:
  root=tk.Tk();root.withdraw();messagebox.showerror('Unable to open DESK',str(e),parent=root);root.destroy()

if __name__=='__main__':main()
