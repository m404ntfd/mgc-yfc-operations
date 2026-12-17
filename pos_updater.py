"""Verified POS installer staging and safe, out-of-process application replacement."""
import hashlib,json,os,re,shutil,subprocess,sys,threading,time
from pathlib import Path
from urllib.request import Request,urlopen
from desktop_connection import USER_AGENT
from desktop_update_security import update_ssl_context
VERSION='1.29.0'
REPO='m404ntfd/mgc-yfc-operations'
def version(value):
 if not isinstance(value,str) or not re.fullmatch(r'\d+\.\d+\.\d+',value):raise ValueError('Invalid POS version.')
 return tuple(map(int,value.split('.')))
def fetch(url,limit=1000000):
 with urlopen(Request(url,headers={'User-Agent':USER_AGENT}),timeout=30,context=update_ssl_context()) as response:data=response.read(limit+1)
 if len(data)>limit:raise ValueError('POS download exceeds its size limit.')
 return data
def verified_installer(expected,app='pos'):
 release=json.loads(fetch('https://api.github.com/repos/'+REPO+'/releases/latest'))
 if release.get('draft') or release.get('prerelease'):raise ValueError('Stable POS release required.')
 name={'office':'CoastYouth-Retail-OFFICE-Setup-v','pos':'MGC-YFC-POS-Setup-v','ops':'CoastYouth-Retail-STORE-OPS-Setup-v','remote':'MGC-YFC-Operations-Setup-v'}[app]+expected+'.exe'
 asset=next((a for a in release.get('assets',[]) if a.get('name')==name),None)
 if not asset:raise ValueError('The POS release changed. Ask an administrator to check again.')
 digest=asset.get('digest','');url=asset.get('browser_download_url','')
 if not re.fullmatch(r'sha256:[a-f0-9]{64}',digest) or not url.startswith('https://github.com/'+REPO+'/releases/download/'):raise ValueError('Verified POS download information is missing.')
 raw=fetch(url,(200 if app=='remote' else 100)*1024*1024)
 if 'sha256:'+hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('POS download checksum mismatch. Nothing was installed.')
 return raw,digest[7:]
class PosUpdater:
 def __init__(self,bridge,app='pos',current=None):
  self.app=app;self.version=current or VERSION
  self.bridge=bridge;self.job=None;self.deadline=0;self.state='idle';self.error='';self.path=None;self.digest=None;self.lock=threading.RLock()
 def ticket(self,ident):
  if not isinstance(ident,str) or not re.fullmatch('[0-9a-f]{64}',ident):raise ValueError('Invalid update request.')
  return json.loads(fetch(self.bridge._address+'/api/'+self.app+'-update/ticket?id='+ident))
 def observe(self,ident,retry=False):
  return {'state':'idle','version':self.version,'restart_required':True}

 def install(self):
  raise ValueError('Restart this application to install an available update. Remote and automatic desktop updates are disabled.')

def executable_replaceable(exe):
 """Probe replacement access without renaming, deleting or writing the program."""
 import ctypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p]
 kernel.CreateFileW.restype=ctypes.c_void_p;kernel.CloseHandle.argtypes=[ctypes.c_void_p]
 # DELETE access, shared read/write/delete, OPEN_EXISTING. A mapped EXE image
 # rejects this until its last process (including a one-file launcher) exits.
 handle=kernel.CreateFileW(str(exe),0x10000,7,None,3,0x80,None)
 if handle==ctypes.c_void_p(-1).value:
  error=ctypes.get_last_error()
  if error in (2,3):return True
  if error in (5,32,33):return False
  raise OSError(error,'Windows could not check whether the application is ready to update.')
 kernel.CloseHandle(handle);return True

def wait_for_executable(exe,timeout=60):
 deadline=time.monotonic()+timeout
 while not executable_replaceable(exe):
  if time.monotonic()>=deadline:
   raise ValueError('Windows is still using the application file or has denied replacement. Close all windows of this application and try again. If it remains locked, save your work and restart Windows. No installation was started; settings were retained.')
  time.sleep(.5)

def installer_failure(code,log):
 try:detail=Path(log).read_text(encoding='utf-8-sig',errors='replace').lower()[-24000:]
 except OSError:detail=''
 if 'existing file appears to be in use' in detail or 'deletefile failed' in detail:
  return 'Windows could not replace the application file because it was in use or access was denied. Close all windows of this application and try again; restart Windows if the file remains locked. Settings backup was retained.'
 return 'Installer did not finish (code '+str(code)+'). Open the installer log for the cause. Settings backup was retained.'

def apply_update(manifest_path):
 """Runs from a copied helper, after the original POS process releases its files."""
 import ctypes
 manifest=Path(manifest_path);meta=json.loads(manifest.read_text(encoding='utf-8'));exe=Path(meta['exe']);installer=Path(meta['installer']);settings=Path(meta['settings']);result=settings.parent/'pos-update-result.json'
 kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_bool,ctypes.c_uint32];kernel.OpenProcess.restype=ctypes.c_void_p;kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];kernel.CloseHandle.argtypes=[ctypes.c_void_p]
 outcome={'version':meta['version'],'ok':False,'installer_log':str(manifest.parent/'installer.log')}
 try:
  handle=kernel.OpenProcess(0x100000,False,int(meta['pid']))
  if handle:
   try:
    if kernel.WaitForSingleObject(handle,90000)!=0:raise ValueError('The application did not close safely; installation canceled.')
   finally:kernel.CloseHandle(handle)
  if hashlib.sha256(installer.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Installer checksum mismatch.')
  if settings.exists():shutil.copy2(settings,manifest.parent/'settings-backup.json')
  wait_for_executable(exe)
  command=[str(installer),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/RESTARTEXITCODE=3010','/NOCLOSEAPPLICATIONS','/NORESTARTAPPLICATIONS','/DIR='+str(exe.parent),'/LOG='+str(manifest.parent/'installer.log')]
  if meta.get('install_type') is not None:
   if meta['install_type']!='remote' or (exe.parent/'server.py').exists():raise ValueError('Use the server Updates tab for a combined server installation.')
   command.append('/TYPE=remote')
  done=subprocess.run(command,timeout=300,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if done.returncode==3010:raise ValueError('Windows needs a restart to finish the update. Save work in all applications before restarting Windows. Settings were retained.')
  if done.returncode!=0:raise ValueError(installer_failure(done.returncode,manifest.parent/'installer.log'))
  outcome['ok']=True
 except Exception as e:outcome['error']=str(e)
 result.write_text(json.dumps(outcome),encoding='utf-8')
 args=[str(exe)]
 if meta.get('print_orders') is True:args.append('--print-orders')
 if exe.exists():subprocess.Popen(args,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
