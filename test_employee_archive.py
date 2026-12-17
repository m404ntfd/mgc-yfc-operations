"""Isolated OFFICE archive, restore and access checks."""
import os,time
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
import server

def run():
 f=CoordinatorFixture()
 try:
  server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
  client=f.client('b')
  login=dict(name='Employee',password='testpassword')
  assert f.call('login',login,client)[0]==200
  route='admin/employee-archive'
  people={u['name']:u['account'] for u in f.call('admin/users')[1]['users']}
  account=people['Employee']
  data=dict(name='Employee',account=account,action='archive')
  assert f.call(route,data,client)[0]==403
  assert f.call(route,dict(data,name='Admin',account=people['Admin']))[0]==403
  assert f.call('admin/clock-pin',dict(name='Employee',pin='2386'))[0]==200
  with server.connect() as c:
   c.execute("INSERT INTO work_periods VALUES(91,?,100,NULL,'Sample store',NULL)",(account,))
  assert f.call(route,data)[0]==409
  with server.connect() as c:c.execute('UPDATE work_periods SET end=200 WHERE id=91')
  def snapshot():
   with server.connect() as c:return [[tuple(row) for row in c.execute('SELECT * FROM '+table)] for table in ('users','receipt_profiles','work_periods','work_clock_pins','user_grants','jobs','pos_sales')]
  before=snapshot()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   page=browser.new_page(viewport={'width':1366,'height':768})
   page.set_default_timeout(5500)
   page.on('dialog',lambda d:d.accept())
   page.on('pageerror',lambda e:print(e))
   page.goto(f'http://127.0.0.1:{f.port}/office')
   page.locator('#login [name=name]').fill('Admin')
   page.locator('#login [name=password]').fill('testpassword')
   page.locator('#login button').click()
   office_setting(page,'user-setup').click()
   expect(page.locator('#officeEmployeeIdentity')).to_be_visible()
   action=page.locator('[data-archive-action]')
   action.click()
   expect(page.locator('[data-employee-status]')).to_contain_text('Employee archived.')
   assert f.call('admin/archived-employees')[1]['users'][0]['account']==account
   assert f.call('login',login,client)[0]!=200
   assert f.call('workforce/quick/login',dict(pin='2386'),client)[0]!=200
   assert before==snapshot()
   page.locator('[data-archive-directory]').click()
   expect(action).to_have_text('Restore employee')
   action.click()
   expect(page.locator('[data-employee-name]')).to_have_text('No archived employees')
   assert before==snapshot()
   assert f.call('login',login,client)[0]==200
   assert f.call('workforce/quick/login',dict(pin='2386'),client)[0]==200
   browser.close()
  print('PASS archive and restore')
 finally:f.close()

if __name__=='__main__':run()
