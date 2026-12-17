from test_ui_helpers import seed_legacy_test_pin
"""Isolated STORE OPS login, role page choices and employee starting-page policy."""
import unittest
from unittest.mock import patch
import server
from test_update_coordination import CoordinatorFixture

class OpsAccessTests(unittest.TestCase):
 def setUp(self):self.f=CoordinatorFixture()
 def tearDown(self):self.f.close()
 def ok(self,path,data=None,client=None):
  code,result=self.f.call(path,data,client);self.assertEqual(code,200,(path,result));return result
 def test_pin_login_uses_existing_pin_and_permissions(self):
  f=self.f;self.ok('admin/clock-pin',dict(name='Employee',pin='0123'))
  client=f.client('p');self.assertEqual(f.call('ops-pin-login',{'pin':'1111'},client)[0],403)
  self.ok('ops-pin-login',{'pin':'0123'},client)
  session=self.ok('session',client=client);self.assertEqual(session['user']['name'],'Employee');self.assertFalse(session['user']['admin'])
  self.assertEqual(f.call('admin/ops-start',dict(name='Second',section='print',allow_choice=False,revision=0),client)[0],403)
  with server.connect() as c:
   self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE actor='Employee' AND action='Signed in to STORE OPS using PIN'").fetchone()[0],1)
  self.ok('logout',{},client);self.assertIsNone(self.ok('session',client=client)['user'])
  seed_legacy_test_pin('Employee','123456');self.assertEqual(f.call('ops-pin-login',{'pin':'123456'},client)[0],403)
  for value in ['123','12345','1234567',1234,'１２３４']:
   self.assertEqual(f.call('ops-pin-login',{'pin':value},f.client('q'))[0],400)
  with server.connect() as c:c.execute("INSERT OR REPLACE INTO account_lockouts(name,failures,locked_at) VALUES('Employee',5,123)")
  self.assertEqual(f.call('staff-pin-setup',dict(action='verify_old',pin='123456'),f.client('r'))[0],403)
  with patch.object(server,'UPDATE_FLOW',{'phase':'waiting'}):
   self.assertEqual(f.call('ops-pin-login',{'pin':'0123'},f.client('s'))[0],423)

 def test_role_pages_starting_page_and_safe_fallback(self):
  f=self.f;employee=f.client('e');self.ok('login',dict(name='Employee',password='testpassword'),employee)
  self.ok('workforce/punch',{'action':'in'},employee)
  legacy=self.ok('account/landing',client=employee);self.assertTrue(legacy['allow_choice']);self.assertIn('dispatch',[o['id'] for o in legacy['options']])
  role=self.ok('roles',dict(name='Dispatch team',grants={'view_schedule':True},ops_pages=['dispatch','workforce','print']))['id']
  self.ok('admin/user-role',dict(name='Employee',role_id=role))
  self.assertEqual([o['id'] for o in self.ok('account/landing',client=employee)['options']],['dispatch','print','workforce'])
  self.assertEqual(f.call('account/landing',{'section':'receipts'},employee)[0],403)
  data=self.ok('admin/ops-start?name=Employee');self.assertEqual(data['revision'],0)
  self.ok('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=0))
  self.assertEqual(self.ok('account/landing',client=employee)['section'],'workforce')
  self.assertEqual(f.call('account/landing',{'section':'print'},employee)[0],403)
  self.assertEqual(f.call('admin/ops-start',dict(name='Employee',section='print',allow_choice=True,revision=0))[0],409)
  self.ok('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=True,revision=1))
  self.ok('account/landing',dict(section='print'),employee);self.assertEqual(self.ok('account/landing',client=employee)['section'],'print')
  with server.connect() as c:c.execute("UPDATE landing_preferences SET chosen_on='2000-01-01' WHERE name='Employee'")
  self.assertEqual(self.ok('account/landing',client=employee)['section'],'workforce')
  # Existing clients that save only action grants must retain the separate page choices.
  self.ok('roles',dict(id=role,name='Dispatch team',grants={'view_schedule':True}))
  self.assertEqual(self.ok('roles')['roles'][0]['ops_pages'],['dispatch','workforce','print'])
  self.ok('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=2))
  self.ok('roles',dict(id=role,name='Dispatch team',grants={'view_schedule':True},ops_pages=['dispatch']))
  self.assertEqual(self.ok('account/landing',client=employee)['section'],'dispatch')
  self.ok('roles',dict(id=role,name='Dispatch team',grants={},ops_pages=[]))
  self.assertEqual(self.ok('account/landing',client=employee)['options'],[])
  self.assertIsNone(self.ok('account/landing',client=employee)['section'])
  self.assertEqual({option['id'] for option in self.ok('account/landing')['options']},set(server.OPS_PAGES))
  self.assertEqual(f.call('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=3))[0],403)

 def test_delegation_rename_and_restart(self):
  f=self.f
  role=self.ok('roles',dict(name='Limited manager',grants={'manage_roles':True,'manage_users':True},ops_pages=['workforce']))['id']
  self.ok('admin/user-role',dict(name='Employee',role_id=role));limited=f.client('l');self.ok('login',dict(name='Employee',password='testpassword'),limited)
  self.ok('workforce/punch',{'action':'in'},limited)
  self.assertEqual(f.call('roles',dict(name='Escalation',grants={},ops_pages=['dispatch']),limited)[0],403)
  self.ok('roles',dict(name='Allowed',grants={},ops_pages=['workforce']),limited)
  self.assertEqual(f.call('admin/ops-start?name=Admin',client=limited)[0],403)
  for pages in [['unknown'],['print','print'],'print',[1]]:
   self.assertEqual(f.call('roles',dict(name='Invalid',grants={},ops_pages=pages))[0],400)
  self.assertEqual(f.call('admin/ops-start',dict(name='Employee',section='',allow_choice=False,revision=0))[0],400)
  self.ok('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=0))
  with server.connect() as c:profile=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
  self.ok('admin/rename-user',dict(name='Employee',new_name='Renamed'))
  server.init()
  data=self.ok('admin/ops-start?name=Renamed');self.assertEqual(data['section'],'workforce');self.assertFalse(data['allow_choice'])
  with server.connect() as c:self.assertEqual(c.execute('SELECT account FROM ops_start_settings').fetchone()[0],profile)

 def test_additive_upgrade_preserves_records(self):
  with server.connect() as c:
   account=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
   c.execute('INSERT INTO work_periods VALUES(11,?,100,NULL,?,NULL)',(account,'Test site'))
   c.execute('INSERT INTO work_breaks VALUES(21,11,120,NULL)')
   c.execute('INSERT INTO jobs VALUES(?,?,?)',('existing-request',7,'{"customer":"Test reservation","status":"Scheduled"}'))
   c.execute('INSERT INTO photos VALUES(?,?,?)',('existing-request',0,b'fixture attachment'))
   c.execute('INSERT INTO audit VALUES(?,?,?,?)',('2026-12-01T09:00:00','Employee','Existing action','existing-request'))
   tables=['users','receipt_profiles','work_periods','work_breaks','jobs','photos','audit']
   before={table:[tuple(r) for r in c.execute('SELECT * FROM '+table+' ORDER BY rowid')] for table in tables}
   c.execute('DROP TABLE ops_role_pages');c.execute('DROP TABLE ops_start_settings')
  server.init();server.init()
  with server.connect() as c:
   after={table:[tuple(r) for r in c.execute('SELECT * FROM '+table+' ORDER BY rowid')] for table in tables}
  self.assertEqual(before,after)

if __name__=='__main__':unittest.main()
