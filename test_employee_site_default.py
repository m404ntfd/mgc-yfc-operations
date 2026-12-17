"""Isolated primary-site checks. No live users or email delivery."""
import os,uuid
from urllib.parse import quote
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
import server

def run():
 f=CoordinatorFixture()
 try:
  def assignment(name):
   return f.call('workforce/assignment?name='+quote(name))[1]['assignment']
  before=assignment('Employee')
  driver=f.call('roles',dict(name='Driver',grants={'view_schedule':True}))[1]['id']
  alternate=f.call('roles',dict(name='Cashier',grants={'use_pos':True}))[1]['id']
  def roles():return f.call('roles')[1]['assignments']
  assert f.call('user',dict(name='BadRole',password='testpassword',role_id=999999))[0]==403
  assert 'BadRole' not in [r['name'] for r in f.call('admin/users')[1]['users']]
  assert f.call('admin/permissions',dict(name='Employee',grants={'manage_users':True}))[0]==200
  restricted=f.client('s')
  assert f.call('login',dict(name='Employee',password='testpassword'),restricted)[0]==200
  assert f.call('user',dict(name='Forbidden',password='testpassword',role_id=alternate),restricted)[0]==403
  for site in ['Another store','Thrift Mart']:
   assert f.call('workforce/site',dict(name=site,latitude=30.4,longitude=-88.8,radius=100,address='Sample address'))[0]==200
  sites={r['name']:r['id'] for r in f.call('workforce/sites')[1]['sites']}
  default,other=sites['Thrift Mart'],sites['Another store']
  assert f.call('user',dict(name='New',password='testpassword'))[0]==200
  assert roles()['New']==driver
  assert assignment('New')==dict(jobs=[],primary_job='',primary_site=default,sites=[default],require_location=False)
  assert f.call('user',dict(name='Invalid',password='testpassword',primary_site=999999))[0]==400
  assert 'Invalid' not in [r['name'] for r in f.call('admin/users')[1]['users']]
  for first,site in [('Alex',default),('Blair',other)]:
   data=dict(first=first,last='Sample',phone='2285550100',email='sample@example.test',employer=server.HR_EMPLOYERS[0],request=uuid.uuid4().hex)
   if site!=default:data.update(primary_site=str(site),role_id=str(alternate))
   status,result=f.call('hr/invite',data)
   assert status==200 and assignment(result['username'])['primary_site']==site
   name=result['username']
   assert name not in roles()
   with server.connect() as c:
    pending=c.execute('SELECT role_id FROM hr_pending_roles WHERE account=?',(server.work_assignment_target(c,name),)).fetchone()
    assert pending[0]==(driver if site==default else alternate)
   if site!=default:assert f.call('admin/user-role',dict(name=name,role_id=driver))[0]==200
   with server.connect() as c:server.apply_pending_employee_role(c,name)
   assert roles()[name]==driver
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   page=browser.new_page(viewport={'width':1500,'height':950})
   page.set_default_timeout(6500)
   base=f'http://127.0.0.1:{f.port}'
   page.goto(base+'/office')
   page.locator('#login [name=name]').fill('Admin')
   page.locator('#login [name=password]').fill('testpassword')
   page.locator('#login button').click()
   office_setting(page,'users').click()
   form=page.locator('#officeAddUser')
   picker=form.locator('[name=primary_site]')
   expect(picker).to_have_value(str(default))
   role=form.locator('[name=role_id]')
   expect(role).to_have_value(str(driver))
   role.select_option(str(alternate))
   picker.select_option(str(other))
   for field,value in [('name','Custom'),('password','testpassword'),('confirm','testpassword')]:
    form.locator('[name='+field+']').fill(value)
   form.locator('button').first.click()
   expect(picker).to_have_value(str(default))
   expect(role).to_have_value(str(driver))
   assert roles()['Custom']==alternate
   assert assignment('Custom')['sites']==[other]
   page.goto(base+'/hr')
   page.locator('[data-admin=invite]').click()
   expect(page.locator('#newEmployee [name=primary_site]')).to_have_value(str(default))
   expect(page.locator('#newEmployee [name=role_id]')).to_have_value(str(driver))
   browser.close()
  assert assignment('Employee')==before
  print('PASS role and primary site defaults, override, reset, invalid site, HR, existing staff')
 finally:f.close()

if __name__=='__main__':run()
