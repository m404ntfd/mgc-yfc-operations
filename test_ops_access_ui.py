"""Exercise PIN-first sign-in and native OFFICE policy with isolated records."""
import os,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
import server

def run():
 f=CoordinatorFixture();out=Path('output/preview/ops-access');out.mkdir(parents=True,exist_ok=True)
 server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
 try:
  assert f.call('admin/clock-pin',dict(name='Employee',pin='0123'))[0]==200
  assert f.call('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=0))[0]==200
  role=f.call('roles',dict(name='Employee pages',grants={},ops_pages=['workforce']))[1]['id']
  assert f.call('admin/user-role',dict(name='Employee',role_id=role))[0]==200
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));page=browser.new_page(viewport={'width':1440,'height':1000},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   url=f'http://127.0.0.1:{f.port}'
   page.goto(url);expect(page.locator('#opsPinLogin')).to_be_visible();expect(page.locator('#login')).to_be_hidden()
   page.screenshot(path=str(out/'pin-sign-in.png'))
   page.locator('#opsLoginSwitch').click();expect(page.locator('#login')).to_be_visible();page.locator('#opsLoginSwitch').click()
   for key in '0123':page.locator('.opsPinKeys').get_by_role('button',name=key,exact=True).click()
   page.locator('#opsPinLogin [type=submit]').click();page.locator('[data-work-access-in]').click();expect(page.locator('#workforce')).to_be_visible();expect(page.locator('#sectionChooser')).to_be_hidden()
   expect(page.locator('#workforceSection')).to_have_text('Time & Schedule')
   expect(page.locator('#currentSection')).to_have_text('Time & Schedule')
   expect(page.locator('#dispatchSection')).to_be_hidden();expect(page.locator('#receiptsSection')).to_be_hidden();expect(page.locator('#commsSection')).to_be_hidden();expect(page.locator('#chooseStartSection')).to_be_hidden()
   page.evaluate("storeSection('dispatch')");expect(page.locator('#workforce')).to_be_visible();expect(page.locator('#app')).to_be_hidden()
   page.goto(url+'/#settings');expect(page.locator('#workforce')).to_be_visible();expect(page.locator('#settings')).to_be_hidden()
   page.locator('#opsBottomSignOut').click();expect(page.locator('#opsPinLogin')).to_be_visible();expect(page.locator('#opsSignOutFooter')).to_be_hidden()
   # Username/password fallback and bottom sign-out on every ordinary page.
   page.locator('#opsLoginSwitch').click();page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button.primary').click()
   expect(page.locator('#sectionChooser')).to_be_visible();page.locator('[name=section][value=dispatch]').check();page.locator('#sectionChooserForm button[type=submit],#sectionChooserForm button:not([type])').click()
   expect(page.locator('#sectionChooser')).to_be_hidden()
   for section in ['dispatch','paging','receipts','print','workforce','comms','settings']:
    page.evaluate('(s)=>storeSection(s)',section);expect(page.locator('body')).to_have_attribute('data-section',section);expect(page.locator('#opsBottomSignOut')).to_be_visible()
   page.evaluate("()=>{const f=document.createElement('form');f.id='opsTestDraft';f.innerHTML='<input name=note>';document.body.append(f);}")
   page.locator('#opsTestDraft input').fill('Unsaved test draft');page.once('dialog',lambda dialog:dialog.dismiss());page.locator('#opsBottomSignOut').click();expect(page.locator('#opsTestDraft input')).to_have_value('Unsaved test draft');expect(page.locator('#opsSignOutFooter')).to_be_visible()
   page.once('dialog',lambda dialog:dialog.accept())
   page.locator('#opsBottomSignOut').click();expect(page.locator('#opsPinLogin')).to_be_visible()
   # Mobile PIN view and genuine locked-out access: a role with no pages.
   page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   assert f.call('roles',dict(id=role,name='Employee pages',grants={},ops_pages=[]))[0]==200
   for key in '0123':page.locator('.opsPinKeys').get_by_role('button',name=key,exact=True).click()
   page.locator('#opsPinLogin [type=submit]').click();expect(page.locator('#opsNoPages')).to_be_visible();expect(page.locator('#opsBottomSignOut')).to_be_visible();page.locator('#opsBottomSignOut').click();expect(page.locator('#opsPinLogin')).to_be_visible()
   page.screenshot(path=str(out/'pin-mobile.png'))
   # Configure page availability and the employee default in native OFFICE.
   page.set_viewport_size({'width':1440,'height':1000});page.goto(url+'/office');page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   office_setting(page,'roles').click();page.locator(f'[data-office-role="{role}"]').click();expect(page.locator('[data-ops-page=workforce]')).not_to_be_checked();page.locator('[data-ops-page=workforce]').check();page.locator('#officeRoleForm [data-ops-save]').click();expect(page.locator('#officeRoleForm [data-ops-status]')).to_contain_text('Role saved')
   page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'");page.screenshot(path=str(out/'office-page-access.png'))
   page.locator('#officeBack').click();office_setting(page,'user-setup').click();page.locator('[data-office-employee=Employee]').click();expect(page.locator('#officeEmployeeIdentity')).to_be_visible();page.locator('[data-employee-tab=startup]').click();form=page.locator('#officeEmployeeStart');expect(form).to_be_visible();expect(form.locator('[name=section]')).to_have_value('workforce');expect(form.locator('[name=allow_choice]')).not_to_be_checked()
   form.locator('[name=allow_choice]').check();form.locator('[data-ops-discard]').click();expect(form.locator('[name=allow_choice]')).not_to_be_checked()
   form.locator('[name=allow_choice]').check();form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_contain_text('starting page saved');assert f.call('admin/ops-start?name=Employee')[1]['allow_choice']
   page.screenshot(path=str(out/'office-starting-page.png'))
   page.set_viewport_size({'width':390,'height':844});assert form.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
   assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS PIN/password login, page guards, all-page sign-out, empty-role fallback, native OFFICE editors and mobile layouts')

if __name__=='__main__':run()
