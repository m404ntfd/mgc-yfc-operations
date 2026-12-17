"""Isolated tests for protected Administrator role and transitions."""
from test_update_coordination import CoordinatorFixture
import server,unittest
class Builtin(unittest.TestCase):
 def test_admin(self):
  f=CoordinatorFixture();self.addCleanup(f.close)
  call=f.call
  catalog=call('roles')[1]
  admin=next(r for r in catalog['roles'] if r.get('builtin'))
  self.assertEqual(admin['name'],'Administrator')
  self.assertEqual(set(admin['grants']),set(server.PERMISSIONS))
  self.assertTrue(all(admin['grants'].values()))
  self.assertEqual(set(admin['ops_pages']),set(server.OPS_PAGES))
  self.assertEqual(catalog['assignments']['Admin'],admin['id'])
  for change in [dict(name='Changed',id=admin['id'],grants={}),dict(name='Administrator',grants={}),dict(name='ADMIN',grants={})]:
   self.assertEqual(call('roles',change)[0],403)
  self.assertEqual(call('admin/user-role',dict(name='Admin',role_id=None))[0],403)
  driver=call('roles',dict(name='Driver',grants={ }))[1]['id']
  self.assertEqual(call('admin/permissions',dict(name='Second',grants=dict(manage_users=True,manage_roles=True,reset_passwords=True,use_ops_without_clocking_in=True)))[0],200)
  other=f.client('y')
  person=f.client('z')
  def login(client,name):
   self.assertEqual(call('login',dict(name=name,password='testpassword'),client)[0],200)
  login(other,'Second');login(person,'Employee')
  role=dict(name='Employee',role_id=admin['id'])
  self.assertEqual(call('admin/user-role',role,other)[0],403)
  self.assertEqual(call('user',dict(name='Escalated',password='testpassword',role_id='-1'),other)[0],403)
  self.assertEqual(call('admin/user-role',role)[0],200)
  self.assertFalse(call('session',client=person)[1].get('user'))
  login(person,'Employee')
  employee=call('session',client=person)[1]['user']
  self.assertTrue(employee['admin'] and all(employee['grants'].values()))
  self.assertEqual(call('workforce/time-card-audit',client=person)[0],200)
  self.assertEqual(call('admin/user-role',dict(role,role_id=None),other)[0],403)
  self.assertEqual(call('admin/user-role',dict(role,role_id=None),person)[0],403)
  self.assertEqual(call('admin/password',dict(name='Employee',password='testpassword',confirm='testpassword'),other)[0],403)
  self.assertEqual(call('admin/user-role',dict(role,role_id=driver))[0],200)
  self.assertFalse(call('session',client=person)[1].get('user'))
  login(person,'Employee')
  self.assertFalse(call('session',client=person)[1]['user']['admin'])
  self.assertEqual(call('user',dict(name='Super',password='testpassword',role_id='-1'))[0],200)
  self.assertEqual(call('user',dict(name='Regular',password='testpassword'))[0],200)
  self.assertEqual(call('roles')[1]['assignments']['Regular'],driver)
  login(person,'Super')
  self.assertTrue(call('session',client=person)[1]['user']['admin'])

 def test_pending_admin(self):
  f=CoordinatorFixture();self.addCleanup(f.close)
  with server.connect() as c:
   account=server.work_assignment_target(c,'Employee')
   c.execute('INSERT INTO hr_pending_roles VALUES(?,?)',(account,server.ADMIN_ROLE_ID))
   with self.assertRaises(server.Problem):
    server.apply_pending_employee_role(c,'Employee',dict(name='Second',admin=False))
   self.assertFalse(c.execute("SELECT admin FROM users WHERE name='Employee'").fetchone()[0])
   server.apply_pending_employee_role(c,'Employee',dict(name='Admin',admin=True))
   self.assertTrue(c.execute("SELECT admin FROM users WHERE name='Employee'").fetchone()[0])
  self.assertEqual(f.call('admin/remove-user',dict(name='Employee'))[0],403)
  self.assertEqual(f.call('admin/employee-archive',dict(name='Employee',account=account,action='archive'))[0],403)
