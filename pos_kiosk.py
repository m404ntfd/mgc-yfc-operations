"""Device-local POS exit protection. No timecard/reservation database access."""
import hashlib,hmac,json,os,re,secrets,threading,time
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler
from urllib.error import HTTPError
from desktop_connection import USER_AGENT

class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

class KioskStore:
 def __init__(self,path,clock=time.time):
  self.path=Path(path);self.clock=clock;self.lock=threading.RLock()
  if self.path.exists():
   try:self.data=json.loads(self.path.read_text(encoding='utf-8'))
   except Exception as e:raise ValueError('POS settings cannot be read. Restore the settings backup or contact an administrator; protection was not reset.') from e
   if not isinstance(self.data,dict):raise ValueError('Invalid POS settings. Protection was not reset.')
  else:self.data={}
  if 'minimize_locked' in self.data and type(self.data['minimize_locked']) is not bool:raise ValueError('Minimize lock settings are damaged. Contact an administrator; protection was not reset.')
  if 'passcode' in self.data:
   record=self.data['passcode']
   if not isinstance(record,dict) or record.get('rounds')!=600000 or not re.fullmatch('[0-9a-f]{32}',str(record.get('salt',''))) or not re.fullmatch('[0-9a-f]{64}',str(record.get('hash',''))):raise ValueError('Exit protection settings are damaged. Contact an administrator.')
  if not re.fullmatch('[0-9a-f]{32}',str(self.data.get('device',''))):
   if self.configured:raise ValueError('Device identifier is missing. Contact an administrator.')
   self.data['device']=secrets.token_hex(16);self.save()
 @property
 def configured(self):return 'passcode' in self.data
 def save(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  temp=self.path.with_suffix('.tmp')
  with temp.open('w',encoding='utf-8') as out:
   json.dump(self.data,out);out.flush();os.fsync(out.fileno())
  os.replace(temp,self.path)
 def set_passcode(self,code,confirmation):
  if not isinstance(code,str) or not re.fullmatch('[0-9]{6,12}',code):raise ValueError('Use 6 to 12 digits for the admin exit passcode.')
  if code!=confirmation:raise ValueError('The passcodes do not match.')
  with self.lock:
   salt=secrets.token_hex(16)
   record={'rounds':600000,'salt':salt,'hash':hashlib.pbkdf2_hmac('sha256',code.encode(),bytes.fromhex(salt),600000).hex()}
   before=dict(self.data)
   self.data.update(passcode=record,failures=0,blocked_until=0)
   try:self.save()
   except Exception:self.data=before;raise
 def verify(self,code):
  with self.lock:
   if not self.configured:return False
   now=self.clock();until=self.data.get('blocked_until',0)
   if now<until:raise ValueError('Too many incorrect attempts. Try again in '+str(max(1,int(until-now)))+' seconds.')
   record=self.data['passcode']
   valid=isinstance(code,str) and bool(re.fullmatch('[0-9]{6,12}',code))
   hashed=hashlib.pbkdf2_hmac('sha256',(code if valid else '').encode(),bytes.fromhex(record['salt']),record['rounds']).hex()
   ok=valid and hmac.compare_digest(hashed,record['hash'])
   if ok:self.data.update(failures=0,blocked_until=0)
   else:
    failures=self.data.get('failures',0)+1
    self.data.update(failures=failures if failures<5 else 0,blocked_until=now+60 if failures>=5 else 0)
   self.save()
   return ok

class KioskBridge:
 def __init__(self,store,address,redeem=None):
  from pos_updater import PosUpdater
  self._updates=PosUpdater(self)
  self._manual_update_lock=threading.Lock()
  self._manual_offer=None
  self._manual_installing=False
  self._store=store;self._address=address.rstrip('/');self._window=None;self._nonce=secrets.token_hex(32);self._exiting=False;self._exit_prompt_pending=False;self._lock=threading.RLock();self._redeem=redeem or self._redeem_remote
  self._connection_lock=self._lock
 def desk_check_update(self):
  from store_ops_updates import check_update
  from pos_updater import VERSION
  return check_update(self,VERSION,'pos')
 def desk_restart_update(self,target):
  from store_ops_updates import restart_update
  return restart_update(self,target,'pos')
 def _trusted(self):
  from urllib.parse import urlsplit
  url=self._window.get_current_url() if self._window else None
  if not url:return False
  p=urlsplit(url);base=urlsplit(self._address)
  return (p.scheme,p.netloc)==(base.scheme,base.netloc) and p.path in ('/pos','/pos/','/office','/office/','/')
 def _redeem_remote(self,token,path='kiosk-redeem'):
  req=Request(self._address+'/api/pos/'+path,data=json.dumps({'token':token,'device':self._store.data['device'],'nonce':self._nonce}).encode(),headers={'Content-Type':'application/json','X-Dispatch':'1','User-Agent':USER_AGENT})
  try:
   with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=15) as r:return json.loads(r.read(8192))
  except HTTPError as e:
   try:message=json.loads(e.read(8192)).get('error','Administrator approval failed.')
   except Exception:message='Administrator approval failed.'
   e.close()
   raise ValueError(message) from e
 def terminal_info(self):
  info=self.kiosk_info();return {**info,'app':'pos'}
 def connection_preferences(self,value=None):
  from connection_preferences import bridge_preferences
  return bridge_preferences(self,'pos',value)
 def desktop_reconnect(self,address,exit_code=''):
  from desktop_connection import reconnect_desktop
  with self._lock:return reconnect_desktop(self,'pos',address,exit_code)
 def focus_pin(self):
  """Give the foreground WebView keyboard focus after the sign-in page is ready."""
  try:
   if not self._trusted() or self._window.evaluate_js('Boolean(window.deskPinReady && window.deskPinReady())') is not True:return {'focused':False}
   from System import Action
   form=self._window.native
   def focus():
    # Do not activate DESK or steal keys from another application/dialog.
    if form.IsDisposed or not form.ContainsFocus:return
    control=form.browser.webview
    if control.CoreWebView2 is None:return
    control.Focus()
    control.CoreWebView2.ExecuteScriptAsync('window.focusDeskPin && window.focusDeskPin()')
   form.BeginInvoke(Action(focus))
   return {'focused':True}
  except Exception:return {'focused':False}
 def _focus_pin_ready(self,*_):
  self.focus_pin()
 def _loaded(self):
  if self._trusted():
   from desktop_exit import RECOVERY_EXIT_SCRIPT
   self._window.run_js(RECOVERY_EXIT_SCRIPT)
 def kiosk_info(self):
  if not self._trusted():return {'error':'Open the configured Operations server.'}
  from pos_updater import VERSION
  self._store=KioskStore(self._store.path)
  result=None
  try:result=json.loads((self._store.path.parent/'pos-update-result.json').read_text(encoding='utf-8'))
  except (OSError,ValueError):pass
  from computer_identity import computer_info
  return {'computer':computer_info(self._address),'device':self._store.data['device'],'nonce':self._nonce,'configured':self._store.configured,'version':VERSION,'updater':True,'update_result':result,'minimize_locked':self._store.data.get('minimize_locked',False),'fullscreen':getattr(getattr(self._window,'_desktop_layout',None),'fullscreen',False) is True}
 def set_minimize_lock(self,token):
  try:
   with self._lock:
    from urllib.parse import urlsplit
    def desk_page():return self._trusted() and urlsplit(self._window.get_current_url()).path in ('/pos','/pos/')
    if not desk_page():raise ValueError('Open DESK on this computer to change its minimize lock.')
    if not self._store.configured:raise ValueError('Complete admin exit-passcode setup first.')
    if not isinstance(token,str) or not re.fullmatch('[0-9a-f]{64}',token):raise ValueError('Minimize lock permission approval is required.')
    approval=self._redeem_remote(token,'window-lock-redeem')
    if (not isinstance(approval,dict) or approval.get('purpose')!='desk-minimize-lock' or approval.get('device')!=self._store.data['device'] or approval.get('nonce')!=self._nonce or type(approval.get('enabled')) is not bool):raise ValueError('Minimize lock approval does not match this computer.')
    if not desk_page():raise ValueError('The page changed. Reopen Minimize lock in DESK.')
    # Re-read before saving so an OFFICE passcode or connection change is retained.
    store=KioskStore(self._store.path)
    if store.data['device']!=approval['device']:raise ValueError('Computer registration changed. Reopen DESK.')
    layout=getattr(self._window,'_desktop_layout',None)
    if not layout or not layout.ready:raise ValueError('Update DESK to use Minimize lock.')
    previous=store.data.get('minimize_locked',False)
    try:
     layout.set_minimize_locked(approval['enabled'])
     store.data['minimize_locked']=approval['enabled'];store.save()
    except Exception:
     layout.set_minimize_locked(previous)
     raise
    self._store=store;self._nonce=secrets.token_hex(32)
    return {'ok':True,'minimize_locked':approval['enabled']}
  except Exception as e:return {'error':str(e)}
 def receipt_printers(self):
  from receipt_printer import printers
  return printers(self)
 def clover_connection_check(self,token):
  from clover_desktop import check_from_desk
  return check_from_desk(self,token)
 def shift_print(self,printer,shift):
  from receipt_printer import print_shift
  return print_shift(self,printer,shift)
 def receipt_print(self,printer,sale,automatic=False):
  from receipt_printer import print_receipt
  return print_receipt(self,printer,sale,automatic)
 def desktop_update_status(self):
  from desktop_updates import bridge_update_status
  from pos_updater import VERSION
  return bridge_update_status(self,'pos',VERSION)
 def update_status(self,ident=None):
  return self._updates.observe(ident)
 def retry_update(self,ident):
  return self._updates.observe(ident,retry=True)
 def install_update(self):
  try:return self._updates.install()
  except Exception as e:return {'error':str(e)}
 def configure_passcode(self,token,code,confirmation):
  try:
   with self._lock:
    if not self._trusted():raise ValueError('Open the configured Operations server.')
    if not isinstance(code,str) or not re.fullmatch('[0-9]{6,12}',code):raise ValueError('Use 6 to 12 digits.')
    if code!=confirmation:raise ValueError('The passcodes do not match.')
    if not isinstance(token,str) or not re.fullmatch('[0-9a-f]{64}',token):raise ValueError('Administrator approval is required.')
    approval=self._redeem(token)
    if approval.get('device')!=self._store.data['device'] or approval.get('nonce')!=self._nonce or approval.get('admin') is not True:raise ValueError('Administrator approval does not match this checkout computer.')
    self._store.set_passcode(code,confirmation);self._nonce=secrets.token_hex(32)
    return {'ok':True}
  except Exception as e:return {'error':str(e)}
 def request_exit(self,code):
  try:
   with self._lock:
    if not self._trusted():raise ValueError('Return to POS before exiting.')
    # OFFICE may have changed this computer's passcode since DESK opened.
    self._store=KioskStore(self._store.path)
    if self._store.configured and not self._store.verify(code):raise ValueError('Incorrect admin passcode.')
    if self._window.evaluate_js('window.posKioskCanLeave ? window.posKioskCanLeave() : false') is not True:raise ValueError('Finish or save your current work before exiting.')
    self._exiting=True;self._window.destroy();return {'ok':True}
  except Exception as e:return {'error':str(e)}
 def open_operations(self,tool):
  try:
   if not self._trusted() or not self._store.configured:raise ValueError('Complete admin passcode setup first.')
   targets={'clock':'#pos-time-clock','reservations':'#pos-reservations','paging':'#pos-paging','pos':'pos?kiosk=1','office':'office?kiosk=1','users':'office#retail-users','roles':'office#retail-roles','server':'#settings'}
   if isinstance(tool,str) and re.fullmatch(r'delivery:[1-9][0-9]{0,12}',tool):targets[tool]='#pos-delivery-'+tool.split(':')[1]
   if tool not in targets:raise ValueError('Unknown Operations function.')
   if self._window.evaluate_js('window.posKioskCanLeave ? window.posKioskCanLeave() : false') is not True:raise ValueError('Finish or save your current work first.')
   self._window.load_url(self._address+'/'+targets[tool]);return {'ok':True}
  except Exception as e:return {'error':str(e)}
 def _closing(self):
  if self._exiting:return True
  if self._window and not self._exit_prompt_pending:
   self._exit_prompt_pending=True
   def prompt():
    try:self._window.run_js('window.showPosKioskExit && window.showPosKioskExit()')
    except Exception:pass
    finally:self._exit_prompt_pending=False
   # FormClosing runs on the Windows UI thread. Veto immediately, then ask the
   # WebView to show Exit POS without blocking its own JavaScript completion.
   threading.Thread(target=prompt,daemon=True).start()
  return False
