from test_ui_helpers import seed_legacy_test_pin
import unittest,json,datetime as dt,time,uuid
from unittest.mock import patch
from test_update_coordination import CoordinatorFixture
import server

class ExpansionTests(unittest.TestCase):
 def setUp(self):self.f=CoordinatorFixture()
 def tearDown(self):self.f.close()
 def post(self,path,**data):
  code,r=self.f.call(path,dict(request=uuid.uuid4().hex,**data));self.assertEqual(code,200,r);return r
 def query(self,kind):
  today=dt.date.today();return 'retail-reports?kind='+kind+'&start='+str(today)+'T00:00:00&end='+str(today+dt.timedelta(days=1))+'T00:00:00'
 def test_reports_totals_readonly_and_permissions(self):
  self.post('pos/settings',store='CoastYouth Retail',tax_bps=700,confirmed=True)
  self.post('pos/product',name='Shirt',category='Apparel',price=1200,taxable=True)
  cart=self.post('pos/new')['cart'];cart=self.post('pos/add',cart=cart['id'],revision=cart['revision'],name='Shirt',category='Apparel',price=1200,quantity=2,taxable=True)['cart']
  sale=self.post('pos/cash',cart=cart['id'],revision=cart['revision'],tender=3000)['sale']
  with server.connect() as c:
   tables=['jobs','work_periods','work_breaks','pos_sales','pos_products','users'];before={t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in tables}
  for kind in ('dashboard','sales','transactions','cash','drawer','employee-time','products','modifiers','products-hour','seven-day','pricing','hierarchy','tax-assignment','tax-audit','accounts','adjustments','journal','tabs','reservations','labor','time-entries','schedule'):
   code,data=self.f.call(self.query(kind));self.assertEqual(code,200,(kind,data))
   if kind=='dashboard':self.assertEqual(data['net'],2400);self.assertEqual(data['gross'],2400);self.assertEqual(data['items']['Shirt'],2400)
  with server.connect() as c:self.assertEqual(before,{t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in tables})
  other=self.f.client('report-restricted');self.f.call('login',dict(name='Employee',password='testpassword'),other)
  self.assertEqual(self.f.call(self.query('dashboard'),client=other)[0],403)
  self.assertEqual(self.f.call(self.query('labor'),client=other)[0],403)
 def test_pin_logout_and_lockout(self):
  self.post('admin/clock-pin',name='Employee',pin='6543');other=self.f.client('pin')
  self.assertEqual(self.f.call('pos-pin-login',{'pin':'6543'},other)[0],200)
  self.assertEqual(self.f.call('session',client=other)[1]['user']['name'],'Employee')
  self.f.call('logout',{},other);self.assertIsNone(self.f.call('session',client=other)[1]['user'])
  for _ in range(8):self.assertEqual(self.f.call('pos-pin-login',{'pin':'1111'},other)[0],403)
  self.assertEqual(self.f.call('pos-pin-login',{'pin':'6543'},other)[0],429)
 def test_four_digit_pin_shared_login_and_existing_six_digit_pin(self):
  seed_legacy_test_pin('Second','004299')
  with server.connect() as c:
   legacy=tuple(c.execute('SELECT * FROM work_clock_pins').fetchone())
   account=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
   c.execute('INSERT INTO work_periods VALUES(?,?,?,?,?,?)',(91,account,100,None,'Store',None))
   c.execute('INSERT INTO work_breaks VALUES(?,?,?,?)',(92,91,110,None))
   tables=['work_periods','work_breaks','jobs','pos_sales','receipt_profiles']
   before={t:[tuple(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY rowid')] for t in tables}
  self.post('admin/clock-pin',name='Employee',pin='0042')
  for path in ['pos-pin-login','workforce/quick/login']:
   self.assertEqual(self.f.call(path,{'pin':'004299'},self.f.client('old'))[0],403)
  for pin,name in [('0042','Employee')]:
   client=self.f.client(name)
   self.assertEqual(self.f.call('pos-pin-login',{'pin':pin},client)[0],200)
   self.assertEqual(self.f.call('session',client=client)[1]['user']['name'],name)
   self.assertEqual(self.f.call('workforce/quick/login',{'pin':pin},client)[0],200)
   self.assertEqual(self.f.call('workforce/quick',client=client)[0],200)
  self.assertEqual(self.f.call('admin/clock-pin',dict(name='Second',pin='0042'))[0],409)
  with server.connect() as c:
   self.assertEqual(tuple(c.execute('SELECT * FROM work_clock_pins WHERE account=?',(legacy[0],)).fetchone()),legacy)
   self.assertEqual(before,{t:[tuple(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY rowid')] for t in tables})
 def test_four_digit_pin_validation_permissions_and_lockout(self):
  self.post('admin/clock-pin',name='Employee',pin='0042');client=self.f.client('short-pin')
  self.assertEqual(self.f.call('admin/clock-pin',dict(name='Employee',pin='004299'))[0],400)
  for invalid in ['042','00421','0042991','04ab',' 0042','0042 ','１２３４',42,None]:
   self.assertEqual(self.f.call('admin/clock-pin',dict(name='Employee',pin=invalid))[0],400)
   self.assertEqual(self.f.call('pos-pin-login',dict(pin=invalid),client)[0],400)
  self.assertEqual(self.f.call('pos-pin-login',dict(pin='0042'),client)[0],200)
  self.assertEqual(self.f.call('admin/clock-pin',dict(name='Second',pin='1234'),client)[0],403)
  self.f.call('logout',{},client)
  for index in range(8):
   path='pos-pin-login' if index%2 else 'workforce/quick/login'
   self.assertEqual(self.f.call(path,dict(pin='1111'),client)[0],403)
  self.assertEqual(self.f.call('pos-pin-login',dict(pin='0042'),client)[0],429)
  self.assertEqual(self.f.call('workforce/quick/login',dict(pin='0042'),client)[0],429)
 def test_idle_list_and_shared_profile(self):
  other=self.f.client('idle');self.f.call('login',dict(name='Employee',password='testpassword'),other)
  for s in server.SESSIONS.values():
   if s['name']=='Employee':
    for c in s['connections'].values():c['last_active']=time.time()-901
  data=self.f.call('admin/update-connections')[1];self.assertFalse(any(r['name']=='Employee' for r in data['connections']))
  r=self.post('admin/office-user-details',name='Employee',revision=0,email='sample@example.test',city='Mobile')
  self.assertEqual(r['city'],'Mobile');self.assertEqual(self.f.call('admin/office-user-details?name=Employee')[1]['city'],'Mobile')
  self.assertEqual(self.f.call('admin/office-user-details',dict(name='Employee',revision=0))[0],409)
 def test_office_update_separate_and_force_restricted(self):
  for path in ('start','cancel','check','settings'):
   self.assertEqual(self.f.call('office-update/'+path,dict(target='all',mode='force'))[0],409)
  self.assertIsNone(self.f.call('office-update/state')[1]['campaign'])
  self.assertIsNone(self.f.call('pos-update/state')[1]['campaign'])

if __name__=='__main__':unittest.main()
