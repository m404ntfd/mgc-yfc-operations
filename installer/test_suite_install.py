"""Exercise the real role-selection installer in isolated directories on Windows."""
import hashlib,os,subprocess,tempfile
from pathlib import Path
from release_policy import unsigned_release
from signing_bundle import is_pe, PE_SUFFIXES
root=Path(__file__).resolve().parents[1]
setup=root/'dist'/('CoastYouth-Retail-Computer-Setup-v'+(root/'VERSION').read_text().strip()+'.exe')
with tempfile.TemporaryDirectory(prefix='retail-suite-') as folder:
 base=Path(folder);server=base/'server';office=base/'office';desk=base/'desk';ops=base/'ops';appdata=base/'appdata';appdata.mkdir()
 sentinels=[]
 for path,body in [(server/'data/schedule.db',b'existing-timecards-and-reservations'),(server/'data/backup-settings.json',b'preserve-backup-settings'),(appdata/'MGCYFCPOS/settings.json',b'{"device":"existing-device","server":"http://existing-server","passcode":{"hash":"keep"}}'),(appdata/'CoastYouthRetailOffice/settings.json',b'{"device":"existing-office","server":"http://existing-server"}'),(appdata/'CoastYouthRetailStoreOps/settings.json',b'{"device":"existing-ops"}'),(appdata/'CoastYouthRetailStoreOps/connection.json',b'{"server":"http://existing-server"}')]:
  path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body);sentinels.append((path,hashlib.sha256(body).hexdigest()))
 env={**os.environ,'APPDATA':str(appdata)}
 for selection in ('orders','pos','office','server','custom'):
  args=[str(setup),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/TYPE='+selection,'/SERVERDIR='+str(server),'/OFFICEDIR='+str(office),'/POSDIR='+str(desk),'/OPSDIR='+str(ops)]
  if selection=='custom':args.append('/COMPONENTS=server,office,pos,ops,orders')
  result=subprocess.run(args,env=env,timeout=240)
  assert result.returncode in (0,3010),(selection,result.returncode)
  if selection in ('orders','custom'):
   assert (ops/'CoastYouth Retail STORE OPS.exe').is_file()
   assert (ops/'print-order-manager.ico').read_bytes()==(root/'assets/print-order-manager.ico').read_bytes()
  if selection=='orders':
   assert not any(list(directory.glob('*.exe')) for directory in (server,office,desk))
  for path,digest in sentinels:assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,(selection,path)
 for path in (server/'MGC YFC Operations Server.exe',office/'CoastYouth Retail OFFICE.exe',desk/'MGC YFC Point of Sale.exe',ops/'CoastYouth Retail STORE OPS.exe'):assert path.is_file(),path
 # Inspect the actual installed payload, including the generated uninstallers.
 # A signed outer installer alone is insufficient for Smart App Control.
 for directory in (server,office,desk,ops):
  if not unsigned_release():
   subprocess.run(['pwsh','-NoProfile','-NonInteractive','-File',str(root/'installer/signing/sign-files.ps1'),
                   '-Directory',str(directory),'-VerifyOnly'],check=True,timeout=240)
  else:
   native=[p for p in directory.rglob('*') if p.is_file() and p.suffix.lower() in PE_SUFFIXES]
   assert native,directory
   for payload in native:
    with payload.open('rb') as stream:assert is_pe(stream),payload
 for exe in (office/'CoastYouth Retail OFFICE.exe',desk/'MGC YFC Point of Sale.exe',ops/'CoastYouth Retail STORE OPS.exe'):
  assert subprocess.run([str(exe),'--smoke-test'],env=env,timeout=60).returncode==0
print('PASS Server/OFFICE/POS/Custom suite installation and repeat installation preserve server data and all three client settings')
