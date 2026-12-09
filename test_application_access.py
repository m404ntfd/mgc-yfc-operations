"""Clock-in enforcement uses isolated records and the real authenticated API."""
import json,unittest,urllib.request,urllib.error
import server
from test_update_coordination import CoordinatorFixture

class ApplicationAccessTests(unittest.TestCase):
 def setUp(self):
  self.f=CoordinatorFixture();self.employee=self.f.client('e')
  self.grants(use_pos=True,view_schedule=True)
 def tearDown(self):self.f.close()
 def grants(self,**grants):
  self.assertEqual(self.f.call('admin/permissions',dict(name='Employee',admin=False,grants=grants))[0],200)
 def call(self,path,data=None,app='ops',client=None):
  opener,key=client or self.employee
  headers={'X-Dispatch':'1','X-Dispatch-Connection':key,'Content-Type':'application/json'}
  if app is not None:headers['X-Dispatch-Application']=app
  request=urllib.request.Request(f'http://127.0.0.1:{self.f.port}/api/'+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
  try:
   with opener.open(request) as response:return response.status,json.load(response)
  except urllib.error.HTTPError as error:
   with error:return error.code,json.load(error)
 def login(self,app='ops',client=None):
  self.assertEqual(self.call('login',dict(name='Employee',password='testpassword'),app,client)[0],200)
 def test_password_clock_in_out_and_no_automatic_punches(self):
  self.login();session=self.call('session')[1]
  self.assertTrue(session['work_access']['clock_required'])
  for app,path in [('ops','state'),('pos','pos/overview')]:
   code,body=self.call(path,app=app);self.assertEqual(code,403);self.assertTrue(body['clock_required'])
  with server.connect() as c:self.assertEqual(c.execute('SELECT count(*) FROM work_periods').fetchone()[0],0)
  self.assertEqual(self.call('workforce/punch',{'action':'in'})[0],200)
  self.assertEqual(self.call('workforce/punch',{'action':'in'})[0],409)
  self.assertEqual(self.call('state')[0],200)
  self.assertEqual(self.call('pos/overview',app='pos')[0],200)
  self.assertEqual(self.call('workforce/punch',{'action':'start_break'})[0],200)
  self.assertTrue(self.call('account/work-access')[1]['on_break'])
  self.assertEqual(self.call('workforce/punch',{'action':'out'})[0],200)
  self.assertTrue(self.call('state')[1]['clock_required'])
  self.assertEqual(self.call('logout',{})[0],200)
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM work_periods').fetchone()[0],1)
   self.assertIsNotNone(c.execute('SELECT end FROM work_breaks').fetchone()[0])
 def test_pin_same_policy_and_dropping_header_does_not_bypass(self):
  self.f.call('admin/clock-pin',dict(name='Employee',pin='0123'))
  for endpoint,app in [('ops-pin-login','ops'),('pos-pin-login','pos')]:
   self.assertEqual(self.call(endpoint,{'pin':'0123'},app)[0],200)
   self.assertTrue(self.call('session',app=app)[1]['work_access']['clock_required'])
   self.assertTrue(self.call('pos/overview',app=None)[1]['clock_required'])
  self.assertEqual(self.call('state',app='office')[0],403)
  self.assertEqual(self.call('workforce/quick/login',{'pin':'0123'})[0],200)
  self.assertEqual(self.call('workforce/quick')[0],200)
 def test_independent_role_permissions_and_revocation(self):
  role=self.f.call('roles',dict(name='Off-clock OPS',grants={'use_pos':True,'use_ops_without_clocking_in':True,'view_schedule':True}))[1]['id']
  self.f.call('admin/user-role',dict(name='Employee',role_id=role));self.login()
  self.assertEqual(self.call('state')[0],200)
  self.assertTrue(self.call('pos/overview',app='pos')[1]['clock_required'])
  self.f.call('roles',dict(id=role,name='Off-clock DESK',grants={'use_pos':True,'use_pos_without_clocking_in':True,'view_schedule':True}))
  self.assertEqual(self.call('pos/overview',app='pos')[0],200)
  self.assertTrue(self.call('state')[1]['clock_required'])
  # A staff member cannot grant themself the bypass.
  self.assertEqual(self.call('admin/permissions',dict(name='Employee',admin=False,grants={'use_ops_without_clocking_in':True}),'pos')[0],403)
 def test_office_access_on_each_device_without_clocking_in(self):
  self.grants(manage_staff_schedule=True)
  for key in ('o','p'):
   client=self.f.client(key);self.login('office',client)
   access=self.call('session',app='office',client=client)[1]['work_access']
   self.assertTrue(access['allowed']);self.assertFalse(access['clocked_in'])
   self.assertEqual(self.call('workforce/team',app='office',client=client)[0],200)
   self.assertTrue(self.call('workforce/team',app='ops',client=client)[1]['clock_required'])
  with server.connect() as c:self.assertEqual(c.execute('SELECT count(*) FROM work_periods').fetchone()[0],0)
 def test_revoked_office_permission_still_allows_sign_out(self):
  self.grants(manage_staff_schedule=True);self.login('office')
  self.assertEqual(self.call('workforce/team',app='office')[0],200)
  self.grants(view_schedule=True)
  self.assertEqual(self.call('workforce/team',app='office')[0],403)
  self.assertEqual(self.call('logout',{},app='office')[0],200)
  self.assertIsNone(self.call('session',app='office')[1]['user'])
 def test_geofence_still_applies_and_clock_out_retains_sale(self):
  self.login('pos')
  self.assertEqual(self.f.call('workforce/site',dict(name='Test site',latitude=30.69,longitude=-88.04,radius=150))[0],200)
  site=self.f.call('workforce/sites')[1]['sites'][0]['id']
  self.assertEqual(self.f.call('workforce/assignment',dict(name='Employee',jobs=[],primary_job='',sites=[site],primary_site=site,require_location=True))[0],200)
  self.assertTrue(self.call('account/work-access',app='pos')[1]['require_location'])
  self.assertEqual(self.call('workforce/punch',{'action':'in'},'pos')[0],403)
  self.assertEqual(self.call('workforce/punch',{'action':'in','position':dict(latitude=31.0,longitude=-88.04,accuracy=10)},'pos')[0],403)
  self.f.call('workforce/assignment',dict(name='Employee',jobs=[],primary_job='',sites=[],primary_site=None,require_location=False))
  self.call('workforce/punch',{'action':'in'},'pos')
  self.assertEqual(self.f.call('pos/settings',dict(store='Sample store',tax_bps=700,confirmed=True,request='a'*32))[0],200)
  code,result=self.call('pos/new',{'request':'e'*32},'pos');self.assertEqual(code,200,result)
  with server.connect() as c:
   before=[tuple(r) for r in c.execute('SELECT * FROM pos_carts')]
   c.execute('UPDATE work_periods SET end=? WHERE end IS NULL',(int(server.time.time()),))
  self.assertTrue(self.call('pos/overview',app='pos')[1]['clock_required'])
  server.init()
  with server.connect() as c:self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM pos_carts')],before)

if __name__=='__main__':unittest.main()
