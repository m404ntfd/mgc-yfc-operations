"""Native OFFICE settings use isolated data, existing permissions and coordinated updates."""
import json,os,time
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
from test_theme_contrast import AUDIT
import server

def run():
 f=CoordinatorFixture();out=Path('output/preview/native-ops-settings');out.mkdir(parents=True,exist_ok=True)
 server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
 try:
  assert f.call('vehicle',{'name':'Truck 1'})[0]==200
  assert f.call('workforce/jobs',{'jobs':['Cashier','Driver']})[0]==200
  assert f.call('admin/receipt-categories',{'categories':['Thrift Mart','YFC Office','Campus Life']})[0]==200
  original=f.call('pos/catalog-config')[1]
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));errors=[]
   def fresh_page():
    page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');page.on('pageerror',lambda e:errors.append(str(e)))
    return page
   page=fresh_page()
   def login(name='Admin'):
    with page.expect_response(lambda r:r.url.endswith('/api/session')) as session:
     page.goto(f'http://127.0.0.1:{f.port}/office')
    session.value.finished()
    page.locator('#login [name=name]').fill(name);page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   def open_setting(key):
    office_setting(page,'ops-'+key).click();expect(page.locator('#officeOpsSettings .opsSettingsContent')).to_have_attribute('aria-busy','false');expect(page.locator('#officeOpsSettingsFrame')).to_have_count(0)
   def back():page.locator('#officeBack').click();expect(page.locator('#officeOpsSettings')).to_have_count(0)
   login();open_setting('jobs');page.locator('#officeJobForm [name=job_name]').fill('Stockroom');page.locator('[data-ops-save]').click();expect(page.locator('[data-ops-status]')).to_have_text('Job saved. Existing history was preserved.');assert f.call('workforce/jobs')[1]['jobs']==['Cashier','Driver','Stockroom'];back()
   open_setting('page-colors');form=page.locator('#officeOpsColorForm');picker=form.locator('[name=print_header]');original_color=picker.input_value();picker.fill('#123456');page.locator('[data-ops-save]').click();expect(page.locator('[data-ops-status]')).to_have_text('Page colors saved for all stores.');assert f.call('page-colors')[1]['pages']['print']['header']=='#123456'
   page.locator('#officeOpsDefaults').click();expect(picker).to_have_value(original_color);page.locator('[data-ops-discard]').click();expect(picker).to_have_value('#123456');expect(form.locator('[data-color-value=print_header]')).to_have_text('#123456');back()
   open_setting('backups');form=page.locator('#officeOpsBackupForm');form.locator('[name=journal_days]').fill('45');page.locator('[data-ops-save]').click();expect(page.locator('[data-ops-status]')).to_have_text('Backup settings saved.');assert f.call('admin/backup-settings')[1]['config']['journal_days']==45
   with patch.object(server,'complete_backup',return_value='isolated-test-backup') as backup:
    page.locator('#officeOpsBackupNow').click();expect(page.locator('#officeOpsBackupResult')).to_have_text('Backup created and verified.');backup.assert_called_once()
   page.evaluate("document.body.dataset.retailTheme='classic-gray'");page.set_viewport_size({'width':1920,'height':1400});page.locator('#officeBreadcrumb').scroll_into_view_if_needed();page.screenshot(path=str(out/'office-backups.png'));page.set_viewport_size({'width':1920,'height':1080});back()
   open_setting('vehicles');page.locator('#officeOpsVehicleForm [name=name]').fill('Truck 2');page.locator('#officeOpsVehicleForm button[type=submit]').click();expect(page.locator('[data-vehicle-status]')).to_have_text('Vehicle added.');assert f.call('vehicles')[1]['vehicles']==['Truck 1','Truck 2'];back()
   open_setting('recent-changes');page.locator('#officeOpsAuditSearch').fill('no matching test entry');expect(page.locator('#officeOpsAuditRows')).to_have_text('No matching changes.');assert not page.evaluate('unfinished()');back()
   open_setting('receipts');page.locator('#officeOpsNames').fill('Campus Life\nThrift Mart\nYFC Office\nOperations');expect(page.locator('[data-ops-save]')).to_be_enabled()
   # Text and action controls follow every OFFICE palette in light and dark mode.
   audit=AUDIT.replace("document.querySelectorAll('button,", "document.querySelectorAll('#officeOpsSettings :is(button,").replace("span,time,a,th,td')", "span,time,a,th,td)')")
   for theme in ['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+x for x in ['blue','teal','violet','rose','graphite']]:
    for mode in ['light','dark']:
     page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode]);issues=page.evaluate(audit);assert not issues,(theme,mode,issues)
   page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'");page.set_viewport_size({'width':1920,'height':1400});page.locator('#officeBreadcrumb').scroll_into_view_if_needed();page.screenshot(path=str(out/'office-receipt-categories.png'))
   page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'");page.screenshot(path=str(out/'office-receipt-categories-dark.png'));page.set_viewport_size({'width':1920,'height':1080})
   page.locator('[data-ops-discard]').click();back()
   # A delayed response must not put an old screen back after navigation.
   held=[];page.route('**/api/workforce/jobs',lambda route:held.append(route));office_setting(page,'ops-jobs').click();page.wait_for_timeout(100);back();assert held;held[0].fulfill(json={'jobs':['Late result']});page.unroute('**/api/workforce/jobs');page.wait_for_timeout(100);expect(page.locator('#officeOpsSettings')).to_have_count(0)
   # The real coordinator waits for other connections; it never uses direct install.
   assert f.call('account/connection',{})[0]==200
   page.route('**/api/update-check',lambda route:route.fulfill(json={'available':True,'latest':'9.99.0','current':'0.72.0','notes':'Isolated test release'}))
   open_setting('updates');page.locator('#officeOpsSettings summary').click();page.locator('#officeOpsUnlock').click()
   approval=page.locator('.opsUnlockDialog form');approval.locator('[name=name]').fill('Admin');approval.locator('[name=password]').fill('wrong-password');approval.locator('[type=submit]').click();expect(approval.locator('[role=status]')).to_contain_text('Valid administrator credentials')
   approval.locator('[name=password]').fill('testpassword');approval.locator('[type=submit]').click();expect(page.locator('.opsUnlockDialog')).to_have_count(0)
   page.locator('#officeOpsRepoForm [name=repository]').fill('example/isolated-release');page.locator('#officeOpsRepoForm [type=submit]').click();expect(page.locator('#officeOpsUpdateStatus')).to_contain_text('Update source saved');assert f.call('updates')[1]['repository']=='example/isolated-release'
   page.locator('#officeOpsCheckUpdate').click();expect(page.locator('#officeOpsInstall')).to_be_visible();page.once('dialog',lambda d:d.accept());page.locator('#officeOpsInstall').click();expect(page.locator('#updateDialog')).to_be_visible();f.wait(lambda:server.UPDATE_FLOW and server.UPDATE_FLOW['phase']=='waiting');page.evaluate('pollFlow()');expect(page.locator('#officeOpsCancelUpdate')).to_be_visible();assert not f.done.is_set();page.locator('#officeOpsCancelUpdate').click();expect(page.locator('#updateTitle')).to_have_text('Update canceled');page.locator('#updateDone').click();assert not f.done.is_set();assert f.call('pos/catalog-config')[1]==original
   # A user with only vehicle management can enter OFFICE without dispatch access.
   # A fresh browser context keeps the previous role's background requests out of the next login.
   page.close();page=fresh_page()
   grants={key:key=='manage_vehicles' for key in server.PERMISSIONS}
   assert f.call('admin/permissions',{'name':'Employee','grants':grants,'can_create':False,'see_requests':False})[0]==200
   login('Employee');open_setting('vehicles');expect(page.locator('#officeOpsVehicleList')).to_contain_text('Truck 2')
   restricted=f.client('v');restricted[0].addheaders.append(('X-Dispatch-Application','office'))
   assert f.call('login',{'name':'Employee','password':'testpassword'},restricted)[0]==200
   assert f.call('vehicles',client=restricted)[0]==200
   for path in ['state','audit','updates','admin/backup-settings']:assert f.call(path,client=restricted)[0] in [403,404],path
   assert f.call('page-colors',{'pages':{}},restricted)[0]==403
   assert f.call('admin/backup-settings',{'journal_days':25},restricted)[0]==403
   assert page.evaluate("officeMenuCards().filter(c=>c.action.startsWith('ops-')).map(c=>c.action)")==['ops-vehicles']
   # Backup creation permission can view recovery settings but cannot change them.
   page.close();page=fresh_page();grants={key:key=='create_backups' for key in server.PERMISSIONS};assert f.call('admin/permissions',{'name':'Employee','grants':grants,'can_create':False,'see_requests':False})[0]==200
   login('Employee');open_setting('backups');expect(page.locator('#officeOpsBackupNow')).to_be_visible();expect(page.locator('#officeOpsBackupForm [name=journal_days]')).to_be_disabled();expect(page.locator('[data-ops-save]')).to_have_count(0)
   page.context.clear_cookies();page.reload();expect(page.locator('#auth')).to_be_visible();expect(page.locator('#officeOpsSettings')).to_have_count(0)
   assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS native settings persistence, theme contrast, permission boundaries, stale-load cleanup and coordinated updates; catalog unchanged')

if __name__=='__main__':run()
