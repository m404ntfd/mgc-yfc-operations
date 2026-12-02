"""CoastYouth Retail OFFICE desktop client; shares the Operations server."""
import json,os,sys,threading
from pathlib import Path
from desktop_connection import server_url, connect_before_open
from desktop_window import desktop_window
VERSION='1.22.0'

def save_connection(settings,address):
 from pos_kiosk import KioskStore
 url=server_url(address);store=KioskStore(settings);store.data['server']=url;store.save()
 return url

class OfficeBridge:
 def __init__(self,address=None):
  self._window=None;self._exiting=False;self._checking=False;self._address=address;self._kiosk=None;self._connection_lock=threading.Lock()
  self._manual_update_lock=threading.Lock();self._manual_offer=None;self._manual_installing=False
 def _trusted(self):
  from urllib.parse import urlsplit
  if not self._window:return False
  actual=urlsplit(self._window.get_current_url());expected=urlsplit(self._address)
  return (actual.scheme,actual.netloc)==(expected.scheme,expected.netloc) and actual.path in ('/office','/office/')
 def terminal_info(self):
  info=self.office_update_info();return {**info,'app':'office'}
 def connection_preferences(self,value=None):
  from connection_preferences import bridge_preferences
  return bridge_preferences(self,'office',value)
 def desktop_reconnect(self,address,exit_code=''):
  from desktop_connection import reconnect_desktop
  with self._connection_lock:return reconnect_desktop(self,'office',address)
 def office_update_info(self):
  from pos_kiosk import KioskStore
  from pos_updater import PosUpdater
  if not self._trusted():return {'error':'Open the configured OFFICE server.'}
  if not hasattr(self,'_updates'):
   self._store=KioskStore(Path(os.environ.get('APPDATA',str(Path.home())))/'CoastYouthRetailOffice'/'settings.json')
   self._updates=PosUpdater(self,app='office',current=VERSION)
  from computer_identity import computer_info
  return {'computer':computer_info(self._address),'device':self._store.data['device'],'version':self._updates.version,'updater':True}
 def receipt_printers(self):
  from receipt_printer import printers
  return printers(self)
 def shift_print(self,printer,shift):
  from receipt_printer import print_shift
  return print_shift(self,printer,shift)
 def receipt_print(self,printer,sale,automatic=False):
  from receipt_printer import print_receipt
  return print_receipt(self,printer,sale,automatic)
 def desktop_update_status(self):
  from desktop_updates import bridge_update_status
  return bridge_update_status(self,'office',VERSION)
 def office_update_status(self,ident=None):
  self.office_update_info();return self._updates.observe(ident)
 def office_install_update(self):
  try:return self._updates.install()
  except Exception as e:return {'error':str(e)}
 def office_check_update(self):
  from desktop_startup import check_release
  from desktop_update_security import update_error_message
  if not self._manual_update_lock.acquire(False):return {'error':'An OFFICE update check or download is already in progress.'}
  try:
   self._manual_offer=None
   if not self._trusted() or self._exiting:raise ValueError('Open the configured OFFICE server.')
   offer=check_release('office',VERSION)
   if not self._trusted() or self._exiting:raise ValueError('Open the configured OFFICE server and check again.')
   self._manual_offer=offer
   return {'available':bool(offer),'current':VERSION,'version':offer['version'] if offer else None}
  except Exception as e:return {'error':update_error_message(e)}
  finally:self._manual_update_lock.release()
 def office_restart_update(self,version):
  from desktop_startup import stage_installer,launch_installer
  from desktop_update_security import update_error_message
  if not self._manual_update_lock.acquire(False):return {'error':'An OFFICE update check or download is already in progress.'}
  connected=False;frozen=False;launched=False;closing=False;helper=None
  try:
   connected=self._connection_lock.acquire(False)
   if not connected:raise ValueError('Wait for the current connection or close operation to finish.')
   if not self._trusted() or self._exiting:raise ValueError('Open the configured OFFICE server.')
   offer=self._manual_offer
   if not offer or version!=offer['version']:raise ValueError('Check for an update again before selecting Update and Restart.')
   if not getattr(sys,'frozen',False):raise ValueError('Update and Restart requires the installed Windows OFFICE application.')
   self._manual_installing=True
   frozen=self._window.evaluate_js('window.officeUpdateFreeze?.() === true') is True
   if not frozen:raise ValueError('Save or finish your current work before updating OFFICE.')
   settings=Path(os.environ.get('APPDATA',str(Path.home())))/'CoastYouthRetailOffice'/'settings.json'
   path,digest=stage_installer(offer,settings)
   # Recheck after the download. A changed session or new pending work must
   # never be discarded, and the helper only accepts the version consented to.
   if not self._trusted() or self._window.evaluate_js('window.officeUpdateCanRestart?.() === true') is not True:
    raise ValueError('OFFICE cannot restart safely. Save your work and check for an update again.')
   helper=launch_installer(offer,settings,path,digest)
   self._exiting=True;closing=True;self._window.destroy();launched=True
   return {'ok':True}
  except Exception as e:
   if helper is not None:
    try:helper.terminate()
    except OSError:pass
   if closing:self._exiting=False
   return {'error':update_error_message(e)}
  finally:
   if not launched:
    self._manual_installing=False
    if frozen:
     try:self._window.evaluate_js('window.officeUpdateUnfreeze?.()')
     except Exception:pass
   if connected:self._connection_lock.release()
   self._manual_update_lock.release()
 def office_kiosk_info(self):
  # Only expose settings for DESK installed on this Windows login and server.
  from pos_kiosk import KioskStore,KioskBridge
  path=Path(os.environ.get('APPDATA',str(Path.home())))/'MGCYFCPOS'/'settings.json'
  if not self._address or not path.exists():return {'unavailable':True}
  try:
   store=KioskStore(path)
   if store.data.get('server','').rstrip('/')!=self._address.rstrip('/'):return {'unavailable':True}
   if self._kiosk is None:self._kiosk=KioskBridge(store,self._address)
   self._kiosk._store=store;self._kiosk._window=self._window
   return self._kiosk.kiosk_info()
  except Exception as e:return {'error':str(e)}
 def office_configure_passcode(self,token,code,confirmation):
  info=self.office_kiosk_info()
  if info.get('error') or info.get('unavailable'):return {'error':'Open OFFICE on the checkout computer connected to the same server.'}
  return self._kiosk.configure_passcode(token,code,confirmation)
 def office_close(self):
  locked=self._connection_lock.acquire(False)
  try:
   if not locked or self._manual_installing:return {'error':'Wait for the update or connection operation to finish.'}
   if self._window.evaluate_js('typeof unfinished === "function" && unfinished()'):
    self._window.run_js("posMessage('Save or clear unfinished entries before closing OFFICE.')");return {'error':'Unsaved work'}
   self._exiting=True;self._window.destroy();return {'ok':True}
  except Exception as e:return {'error':str(e)}
  finally:
   if locked:self._connection_lock.release()
   self._checking=False
 def _closing(self):
  if self._exiting:return True
  if not self._checking:
   self._checking=True;threading.Thread(target=self.office_close,daemon=True).start()
  return False

def office_window(address,storage,hidden=False,setup=False):
 import webview
 webview.settings['ALLOW_DOWNLOADS']=True
 bridge=OfficeBridge(server_url(address))
 window=desktop_window('CoastYouth Retail OFFICE',server_url(address)+'/office'+('?setup=1' if setup else ''),js_api=bridge,hidden=hidden)
 bridge._window=window;window.events.closing+=bridge._closing
 return window

def main():
 if '--apply-pos-update' in sys.argv:
  from pos_updater import apply_update
  apply_update(sys.argv[sys.argv.index('--apply-pos-update')+1]);return
 import webview
 if '--smoke-test' in sys.argv:
  from desktop_update_security import update_ssl_context
  update_ssl_context()
  errors=[];window=desktop_window('OFFICE startup check',html='<html><body>OFFICE</body></html>',hidden=True)
  def check():
   try:
    if not window.events.loaded.wait(20):raise RuntimeError('OFFICE did not load')
    assert window.evaluate_js('1+1')==2
    assert window._desktop_layout.ready and window.maximized and not window.resizable
   except Exception as e:errors.append(str(e))
   finally:window.destroy()
  webview.start(check,gui='edgechromium',private_mode=True)
  raise SystemExit(1 if errors else 0)
 from desktop_startup import startup_update,claim_instance
 if not claim_instance('office'):return
 directory=Path(os.environ.get('APPDATA',str(Path.home())))/'CoastYouthRetailOffice'
 if startup_update('office',VERSION,directory/'settings.json'):return
 settings=directory/'settings.json';address='http://localhost:8080'
 if settings.exists():
  try:address=server_url(json.loads(settings.read_text(encoding='utf-8'))['server'])
  except Exception:pass
 registration=[not settings.exists() or '--configure' in sys.argv]
 address=connect_before_open('office',address,lambda candidate:save_connection(settings,candidate),configure=registration[0],on_register=lambda:registration.__setitem__(0,True))
 if not address:return
 directory.mkdir(parents=True,exist_ok=True);office_window(address,directory,setup=registration[0])
 webview.settings['OPEN_DEVTOOLS_IN_DEBUG']=False
 webview.start(gui='edgechromium',debug=False,private_mode=False,storage_path=str(directory/'webview'))

if __name__=='__main__':main()
