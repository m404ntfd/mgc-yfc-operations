"""Native OFFICE roles: isolated accounts, unchanged access on load, safe saves."""
import os,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
from test_theme_contrast import AUDIT
import server

def run():
 f=CoordinatorFixture();out=Path('output/preview/native-office-security');out.mkdir(parents=True,exist_ok=True)
 server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
 try:
  role=f.call('roles',{'name':'Dispatch driver','grants':{'view_schedule':True,'text_contacts':True,'use_pos':True}})[1]['id']
  assert f.call('admin/user-role',{'name':'Employee','role_id':role})[0]==200
  before=f.call('roles')[1]
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   def login():
    page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   login();office_setting(page,'roles').click();form=page.locator('#officeRoleForm');expect(form).to_be_visible();expect(page.locator('#officeSecurityFrame')).to_have_count(0)
   page.locator(f'[data-office-role="{role}"]').click();expect(form.locator('[data-role-assigned]')).to_contain_text('1 assigned user')
   page.locator('#officePermissionGroup').select_option('Thrift Mart Dispatch');page.locator('#officePermissionSearch').fill('text');assert not page.evaluate('unfinished()')
   assert f.call('roles')[1]==before,'Opening and filtering roles changed saved access'
   form.locator('[data-office-grant=text_contacts]').uncheck();page.locator('#officeBack').click();expect(form).to_be_visible();page.locator('[data-role-new]').click();expect(page.locator('[data-role-list-status]')).to_contain_text('Save or discard')
   form.locator('[data-ops-discard]').click();expect(form.locator('[data-office-grant=text_contacts]')).to_be_checked();assert not page.evaluate('unfinished()')
   form.locator('[data-office-grant=text_contacts]').uncheck();form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_contain_text('Role saved')
   saved=next(r for r in f.call('roles')[1]['roles'] if r['id']==role);assert saved['grants']['use_pos'] and saved['grants']['view_schedule'] and not saved['grants']['text_contacts']
   assert f.call('roles')[1]['assignments']==before['assignments']
   page.locator('[data-role-clear]').click();page.locator('#officePermissionGroup').select_option('Thrift Mart Dispatch')
   audit=AUDIT.replace("document.querySelectorAll('button,", "document.querySelectorAll('#officeOpsSettings :is(button,").replace("span,time,a,th,td')", "span,time,a,th,td)')")
   for theme in ['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+c for c in ['blue','teal','violet','rose','graphite']]:
    for mode in ['light','dark']:
     page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode]);issues=page.evaluate(audit);assert not issues,(theme,mode,issues)
   page.set_viewport_size({'width':1920,'height':2200});page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'");page.locator('#officeOpsSettings').screenshot(path=str(out/'office-roles-classic-gray.png'))
   page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'");page.locator('#officeOpsSettings').screenshot(path=str(out/'office-roles-dark.png'))
   page.set_viewport_size({'width':390,'height':844});form.scroll_into_view_if_needed();assert form.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1');page.screenshot(path=str(out/'office-roles-mobile.png'))
   page.locator('[data-role-new]').click();page.locator('#officePermissionGroup').select_option('Receipts & Accounting');form.locator('[name=role_name]').fill('Receipt volunteers');form.locator('[data-office-grant=submit_receipts]').check();form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_contain_text('Role saved')
   new=next(r for r in f.call('roles')[1]['roles'] if r['name']=='Receipt volunteers');assert new['grants']['submit_receipts'] and sum(new['grants'].values())==1
   assert f.call('roles')[1]['assignments']==before['assignments']
   page.locator('#officeBack').click();expect(page.locator('#officeOpsSettings')).to_have_count(0)
   # Delayed loads cannot revive the role editor after navigating away.
   held=[];page.route('**/api/roles',lambda route:held.append(route));office_setting(page,'roles').click();page.wait_for_timeout(100);page.locator('#officeBack').click();assert held;held[0].fulfill(json=before);page.unroute('**/api/roles');page.wait_for_timeout(100);expect(page.locator('#officeOpsSettings')).to_have_count(0)
   # Limited role managers retain locked permissions when editing an existing role.
   assert f.call('admin/user-role',{'name':'Employee','role_id':None})[0]==200
   assert f.call('admin/permissions',{'name':'Employee','grants':{'manage_roles':True,'submit_receipts':True}})[0]==200
   page.context.clear_cookies();page.set_viewport_size({'width':1440,'height':1000});page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill('Employee');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   office_setting(page,'roles').click();page.locator(f'[data-office-role="{role}"]').click();expect(form.locator('[data-office-grant=use_pos]')).to_be_disabled();expect(form.locator('[data-office-grant=use_pos]')).to_be_checked();expect(form.locator('[data-office-grant=install_updates]')).to_be_disabled()
   form.locator('[name=role_name]').fill('Dispatch driver — renamed');form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_contain_text('Role saved');saved=next(r for r in f.call('roles')[1]['roles'] if r['id']==role);assert saved['grants']['use_pos'] and saved['grants']['view_schedule'] and not saved['grants']['install_updates']
   assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS native roles, saved access preservation, save/discard guards, filters, 20 themes/modes, mobile and stale-load cleanup')

if __name__=='__main__':run()
