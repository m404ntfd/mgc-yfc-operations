"""Protected role and account changes on an isolated OFFICE server."""
def run():
 from test_update_coordination import CoordinatorFixture
 from test_ui_helpers import office_setting
 from playwright.sync_api import sync_playwright
 import os
 f=CoordinatorFixture()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ['TEST_CHROMIUM'])
   page=browser.new_page(viewport={'width':1500,'height':950})
   page.set_default_timeout(5000)
   page.on('pageerror',lambda err: print(str(err)[:190]))
   page.goto(f'http://127.0.0.1:{f.port}/office')
   page.locator('#login [name=name]').fill('Admin')
   page.locator('#login [name=password]').fill('testpassword')
   page.locator('#login button').click()
   office_setting(page,'roles').click()
   page.locator('[data-office-role="-1"]').click()
   form=page.locator('#officeRoleForm')
   assert form.locator('[name=role_name]').is_disabled()
   assert form.locator('[data-office-grant]:enabled,[data-ops-page]:enabled').count()==0
   assert form.locator('[data-office-grant]:not(:checked),[data-ops-page]:not(:checked)').count()==0
   assert not form.locator('[data-ops-save]').is_visible()
   page.locator('[data-role-new]').click()
   assert form.locator('[name=role_name]').is_enabled()
   print('Protected role and editable custom role passed')
   page.locator('#officeBack').click()
   office_setting(page,'user-setup').click()
   page.locator('[data-office-employee=Employee]').click()
   page.locator('[data-employee-tab=access]').click()
   role=page.locator('#officeEmployeeRole')
   role.locator('select').select_option('-1')
   role.locator('[data-ops-save]').click()
   page.locator('[data-office-employee=Employee]').filter(has_text='Administrator').wait_for()
   assert f.call('roles')[1]['assignments']['Employee']==-1
   role.locator('select').select_option('')
   role.locator('[data-ops-save]').click()
   page.locator('[data-office-employee=Employee] span').filter(has_text='Employee').wait_for()
   assert 'Employee' not in f.call('roles')[1]['assignments']
   print('OFFICE grant and revoke passed')
   browser.close()
 finally:f.close()

if __name__=='__main__':run()
