"""Exercise the release updater against synthetic operational data from the previous release."""
from pathlib import Path
import hashlib,json,os,sqlite3,subprocess,sys,urllib.request,tempfile

workspace=Path(__file__).resolve().parent
release_root=Path(os.environ.get('RETAIL_RELEASE_SOURCE',workspace))
target=Path(tempfile.mkdtemp(prefix='upgrade-integrity-'))
repository=Path(os.environ['RETAIL_BASE_SOURCE'])
baseline_version=(repository/'VERSION').read_text().strip()
target_version=(release_root/'VERSION').read_text().strip()
files=('server.py','updater.py','VERSION','README.txt','static/index.html','static/app.js','static/style.css')
for name in files:
    output=target/name;output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes((repository/name).read_bytes())
environment={**os.environ,'DISPATCH_DATA':str(target/'data'),'OneDrive':'','OneDriveConsumer':'','OneDriveCommercial':''}
subprocess.run([sys.executable,'-c','import server; server.init()'],cwd=target,env=environment,check=True)
database=target/'data/schedule.db'
with sqlite3.connect(database) as c:
    c.execute("INSERT INTO users VALUES('Existing employee','fixture-salt','fixture-hash',0)")
    c.execute("INSERT INTO receipt_profiles VALUES('Existing employee','stable-employee-id')")
    c.execute("INSERT INTO work_periods VALUES(11,'stable-employee-id',100,1000,'Office','Office')")
    c.execute("INSERT INTO work_periods VALUES(12,'stable-employee-id',1200,NULL,'Office',NULL)")
    c.execute('INSERT INTO work_breaks VALUES(21,11,200,300)')
    c.execute('INSERT INTO work_breaks VALUES(22,12,1300,NULL)')
    c.execute("INSERT INTO work_shifts(id,account,start,end,location,notes,revision,job) VALUES(31,'stable-employee-id',100,1000,'Office','Original shift notes',7,'Driver')")
    c.execute("INSERT INTO work_time_card_audit VALUES(41,11,'Existing employee','Manager','2026-11-01T10:30:00-06:00','Keep audit history','{}','{}')")
    c.execute('INSERT INTO work_assignments VALUES(?,?)',('stable-employee-id',json.dumps(dict(jobs=['Driver','Host'],sites=[],primary_job='Driver',primary_site=None,require_location=False))))
    c.execute('INSERT INTO landing_preferences(name,section,chosen_on) VALUES(?,?,?)',('Existing employee','receipts','2026-11-30'))
    c.execute('INSERT INTO receipt_categories VALUES(?)',('Original receipt category',))
    c.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)',('d'*32,1700000000,'Existing employee','Original receipt category','original-receipt.pdf','application/pdf',b'%PDF-1.4 original attachment','synthetic-source'))
    c.execute('INSERT INTO receipt_details VALUES(?,?,?)',('d'*32,1,0))
    c.execute('INSERT INTO receipt_ownership VALUES(?,?)',('d'*32,'stable-employee-id'))
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='receipt_amounts'").fetchone():
        c.execute('INSERT INTO receipt_amounts VALUES(?,?)',('d'*32,1070))
        allocation=json.dumps([dict(category='Original receipt category',amount_cents=1000,taxable=True,tax_cents=70,total_cents=1070)])
        for table in ('receipt_allocations','receipt_allocation_history'):
            c.execute('INSERT INTO '+table+' VALUES(?,?,?,?,?,?)',('d'*32,1,7000,allocation,'2026-12-01T10:30:00-06:00','Existing employee'))
    for request_id,status in ((51,'pending'),(52,'approved'),(53,'withdrawn')):
        c.execute('INSERT INTO work_requests VALUES(?,?,?,?,?,?,?,?,?,?)',(
            request_id,'stable-employee-id','time-off',json.dumps(dict(start='2026-12-03',end='2026-12-03',from_time='12:00',until_time='14:00')),
            'Original request note',status,'2026-12-03','2026-12-03',
            'Manager' if status=='approved' else None,'2026-11-30T10:00:00-06:00' if status=='approved' else None))
    for kind in ('Pickup','Delivery'):
        c.execute('INSERT INTO jobs VALUES(?,?,?)',(kind,8,json.dumps(dict(type=kind,start='2026-11-15T09:00',end='2026-11-15T10:00',customer='Fixture reservation',status='Scheduled',notes='Original reservation'))))
        c.execute('INSERT INTO photos VALUES(?,?,?)',(kind,0,b'original-fixture-attachment'))
    c.execute("INSERT INTO pos_products VALUES(?,?)",('fixture-product',json.dumps(dict(name='Fixture shirt',price=1200,category='Retail',taxable=True,active=True))))
    c.execute("INSERT INTO pos_carts VALUES(?,?,?,?,?,?)",('fixture-cart','stable-employee-id',3,'paid',json.dumps(dict(lines=[dict(product='fixture-product',quantity=1,price=1200)],total=1284)),1700000000))
    c.execute("INSERT INTO pos_sales VALUES(?,?,?,?)",(801,'fixture-cart','stable-employee-id',json.dumps(dict(total=1284,subtotal=1200,tax=84,tender=2000,change=716,lines=[dict(product='fixture-product',quantity=1,price=1200)]))))
    # Exercise recoverable checkout state as well as completed sales.
    partial=dict(id='fixture-payment',method='cash',amount=500,tender=500,change=0,cash_rounding=0)
    # Split payments and the payment ledger were introduced together in v0.86.0.
    supports_split=tuple(map(int,baseline_version.split('.'))) >= (0,86,0)
    open_carts=[('fixture-active',False,[]),('fixture-held',True,[])]
    if supports_split:
        open_carts.append(('fixture-split',False,[partial]))
    for cart_id,held,payments in open_carts:
        cart=dict(lines=[dict(product='fixture-product',quantity=1,price=1200)],subtotal=1200,tax=84,total=1284,held=held,payments=payments)
        c.execute("INSERT INTO pos_carts VALUES(?,?,?,?,?,?)",(cart_id,'stable-employee-id',2,'open',json.dumps(cart),1700000001))
    if supports_split:
        c.execute("INSERT INTO retail_checkout_payments VALUES(?,?,?,?)",(partial['id'],'fixture-split',None,json.dumps(partial)))
    c.execute("INSERT INTO pos_credit_accounts VALUES(?,?,?,?,?,?)",(901,'Fixture customer','customer',None,'fixture contact',1))
    c.execute("INSERT INTO pos_credit_ledger VALUES(?,?,?,?,?,?,?,?)",(902,901,2500,2500,'2026-11-01','Manager','Fixture credit',None))
    c.execute("INSERT INTO retail_terminals VALUES('fixture-terminal','Original checkout','aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',NULL,1,7,'Original PC')")
    c.execute("INSERT INTO retail_computers VALUES('bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb','Original PC','[]','Windows','Original registered name','pos',1,4,1000)")
    c.execute("INSERT INTO retail_computer_apps VALUES('pos','aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa','bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb','1.12.1','Connected',1000,'192.0.2.1')")
    c.execute("INSERT INTO comm_threads(id,kind,title) VALUES(451,'group','Original staff conversation')")
    c.execute("INSERT INTO comm_members VALUES(451,'stable-employee-id',501)")
    c.execute("INSERT INTO comm_members VALUES(451,'fixture-colleague',0)")
    c.execute("INSERT INTO comm_messages VALUES(501,451,'fixture-colleague','Fixture colleague',100,'Already hidden for one employee',NULL)")
    c.execute("INSERT INTO comm_messages VALUES(502,451,'stable-employee-id','Existing employee',110,'Retain original message and attachment','original.txt')")
    c.execute("INSERT INTO comm_files VALUES(502,?)",(b'Original staff attachment',))
    c.execute("INSERT INTO comm_saved VALUES('stable-employee-id',502)")
    c.execute("INSERT INTO comm_hidden_messages VALUES('stable-employee-id',501)")
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='comm_message_deletions'").fetchone():
        c.execute("INSERT INTO comm_message_deletions VALUES('stable-employee-id',501,115)")
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='retail_removed_terminals'").fetchone():
        c.execute("INSERT INTO retail_terminals VALUES('fixture-removed','Removed historical checkout','cccccccccccccccccccccccccccccccc',NULL,0,6,'Retired PC')")
        c.execute("INSERT INTO retail_removed_terminals VALUES('fixture-removed','2026-11-01T10:00:00-06:00','Existing employee',1)")
        c.execute("INSERT INTO audit VALUES('2026-11-01T10:00:00-06:00','Existing employee','Removed terminal Removed historical checkout','fixture-removed')")
c.close()
# Seed the prior release through its own helpers. No sender or HTTP service runs.
subprocess.run([sys.executable,'-c',"""
import server,json
with server.connect() as c:
 c.execute('INSERT INTO work_clock_pins VALUES(?,?)',('stable-employee-id',server.clock_pin_hash(c,'004299')))
 c.execute('INSERT INTO permission_roles VALUES(?,?,?)',(55,'Existing driver role',json.dumps({'text_contacts':True,'view_schedule':True,'use_pos':True})))
 c.execute('INSERT INTO user_roles VALUES(?,?)',('Existing employee',55))
 c.execute('INSERT INTO office_user_details VALUES(?,?,?)',('stable-employee-id',4,json.dumps({'phone':'2285550100','email':'fixture@example.test','city':'Original city'})))
 if hasattr(server,'mobiz_cipher'):
  encrypted=server.mobiz_cipher(c,create=True).encrypt(json.dumps({'client_id':'FIXTURE_ONLY_CLIENT','client_secret':'FIXTURE_ONLY_SECRET'}).encode())
  c.execute('INSERT INTO dispatch_mobiz_connection VALUES(1,3,?,1234)',(encrypted,))
  settings=dict(server.DISPATCH_SMS_DEFAULTS,scheduled_enabled=True,on_way_enabled=True,completed_enabled=True,scheduled_message='Original confirmation wording',on_way_message='Original on-way message',completed_message='Original thank-you message')
  c.execute('INSERT INTO dispatch_sms_settings VALUES(1,4,?)',(json.dumps(settings),))
  for ident,event,status in [('old-confirmation','scheduled','accepted'),('old-on-way','on_way','accepted'),('old-thank-you','completed','unknown')]:
   c.execute('INSERT INTO dispatch_sms_messages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(ident,'Pickup',event,'automatic','auto:Pickup:'+event,8,'+12285550100','Original sent wording',status,100,101,'Existing employee','','Original delivery detail'))
  c.execute('INSERT INTO dispatch_sms_confirmation_context VALUES(?,?,?)',('old-confirmation','2026-11-15T09:00','2026-11-15T10:00'))
"""],cwd=target,env=environment,check=True)
texting_key=target/'data/dispatch-sms-encryption.key'
original_texting_key=texting_key.read_bytes() if texting_key.exists() else None

def snapshot(path):
    with sqlite3.connect(path) as c:
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        result={name:c.execute('SELECT * FROM "'+name+'" ORDER BY rowid').fetchall() for name in tables}
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    c.close()
    return result
# Normalize the synthetic fixture with the old version before taking its baseline.
subprocess.run([sys.executable,'-c','import server; server.init()'],cwd=target,env=environment,check=True)
before=snapshot(database)
pending=target/'data/pending-update';pending.mkdir()
raw=(release_root/'dist/Store-Dispatch-Update.zip').read_bytes()
(pending/'release.zip').write_bytes(raw)
(pending/'manifest.json').write_text(json.dumps(dict(version=target_version,sha256=hashlib.sha256(raw).hexdigest())))
subprocess.run([sys.executable,'-c',"import updater; backup=updater.apply(); print(backup)"],cwd=target,env=environment,check=True)
assert snapshot(database)==before,'Updater changed database records before migration'
subprocess.run([sys.executable,'-c','import server; server.init()'],cwd=target,env=environment,check=True)
after=snapshot(database)
assert {name:after[name] for name in before}==before,'Migration changed existing operational data'
assert after['comm_conversation_deletions']==[], 'Upgrade must not delete or hide any existing conversations'
for name in ('receipt_amounts','receipt_allocations','receipt_allocation_history'):
    assert name in after and after[name]==before.get(name,[]),f'Upgrade inferred or replaced historical receipt information: {name}'
backup=Path(json.loads((target/'data/last-update.json').read_text())['backup'])
assert snapshot(backup/'schedule.db')==before,'Backup did not preserve original records'
if original_texting_key is not None:
    assert texting_key.read_bytes()==original_texting_key,'Upgrade changed the texting encryption key'
    assert (backup/'dispatch-sms-encryption.key').read_bytes()==original_texting_key,'Backup omitted the matching texting key'
    subprocess.run([sys.executable,'-c',"import server\nwith server.connect() as c:\n assert server.mobiz_credentials(c)['client_id']=='FIXTURE_ONLY_CLIENT'\n settings=server.dispatch_sms_settings(c)\n assert settings['on_way_enabled'] and settings['completed_enabled']"],cwd=target,env=environment,check=True)
assert (target/'VERSION').read_text().strip()==target_version
subprocess.run([sys.executable,'-c',"import server; server.init()\nwith server.connect() as c:\n assert server.work_hours(c,'stable-employee-id',(0,2000),1500)==(1200,900)\nprint('Timecard totals and open break retained')"],cwd=target,env=environment,check=True)
assert {name:snapshot(database)[name] for name in before}==before,'Repeated startup changed records'
subprocess.run([sys.executable,'-c',f"import updater,json; from pathlib import Path; updater.rollback_code(Path(json.loads((updater.DATA/'last-update.json').read_text())['backup'])); assert updater.current()=={baseline_version!r}"],cwd=target,env=environment,check=True)
subprocess.run([sys.executable,'-c','import server; server.init()'],cwd=target,env=environment,check=True)
assert {name:snapshot(database)[name] for name in before}==before,'Rollback changed original records'
if original_texting_key is not None:
    assert texting_key.read_bytes()==original_texting_key,'Rollback changed the texting encryption key'
print(f'PASS populated {baseline_version} to {target_version} preview upgrade, backup, repeated startup and rollback; all existing rows and attachments preserved.')
