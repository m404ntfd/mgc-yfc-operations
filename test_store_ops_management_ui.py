from test_ui_helpers import clock_in_test_user
"""STORE OPS navigation, report layout, OFFICE settings and safe app-only updates."""
from test_ui_helpers import password_login_page
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
from test_theme_contrast import AUDIT

def run():
 f=CoordinatorFixture();out=Path('output/preview/ops-management');out.mkdir(parents=True,exist_ok=True)
 try:
  clock_in_test_user(f.call,'Employee')
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));errors=[]
   page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce')
   page.on('pageerror',lambda e:errors.append(str(e)))
   base=f'http://127.0.0.1:{f.port}'
   def login(name='Admin',route='/'):
    page.goto(base+route);password_login_page(page).locator('#login [name=name]').fill(name);page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click()
    if route=='/':
     expect(page.locator('#sectionChooser')).to_be_visible();page.locator('#sectionChooserForm button').click()
     if page.locator('#profileWelcomeSkip').is_visible():page.locator('#profileWelcomeSkip').click()
   login();page.locator('#printSection').click();expect(page.locator('.rrStatus')).not_to_have_text('Loading…')
   rects=page.locator('.rrFilters input,.rrFilters select,.rrActions button:not([data-rr-export])').evaluate_all('(es)=>es.map(e=>e.getBoundingClientRect().top)')
   assert max(rects)-min(rects)<=3,rects
   a=page.locator('.rrActions').bounding_box();b=page.locator('[data-rr-export]').bounding_box();assert abs((a['x']+a['width']/2)-(b['x']+b['width']/2))<2
   for mode in ['light','dark']:
    page.evaluate('mode=>window.appAppearance.set(mode)',mode)
    issues=page.evaluate(AUDIT);assert not [x for x in issues if x['cls'] in ['rrStatus','rrDocumentFooter']],issues
   page.screenshot(path=str(out/'dashboard.png'))
   page.locator('#dispatchSection').click();page.locator('.headerMenu summary').click();expect(page.locator('#reportsTab')).to_have_text('Dispatch Reports')
   expect(page.locator('#serverUpdateButton')).to_have_text('Check for App Update');expect(page.get_by_role('button',name='HR · Onboarding',exact=True)).to_have_count(0)
   page.locator('#settingsTab').click();expect(page.locator('#settingsSubcategories')).not_to_contain_text('Page Colors')
   expect(page.locator('#settingsSubcategories')).not_to_contain_text('Backups');expect(page.locator('#settingsSubcategories')).not_to_contain_text('Updates')
   page.goto(base+'/office');expect(page.locator('#officeTiles')).to_be_visible()
   for key,selector in [('page-colors','#officeOpsColorForm'),('backups','#officeOpsBackupForm'),('updates','#officeOpsCheckUpdate'),('recent-changes','#officeOpsAuditRefresh'),('jobs','#officeJobForm'),('vehicles','#officeOpsVehicleForm'),('receipts','#officeOpsListForm')]:
    office_setting(page,'ops-'+key).click();frame=page.locator('#officeOpsSettings');expect(frame.locator(selector)).to_be_visible();expect(page.locator('#officeOpsSettingsFrame')).to_have_count(0)
    if key=='page-colors':
     expect(frame.locator('#officeOpsColorForm [name=print_header]')).to_have_value('#073ea6');page.screenshot(path=str(out/'office-store-ops-settings.png'))
    page.locator('#officeBack').click()
   page.context.clear_cookies();page.close()
   page=browser.new_page(viewport={'width':1280,'height':900},bypass_csp=True);page.on('pageerror',lambda e:errors.append(str(e)))
   page.add_init_script('''window.updateChecks=0;window.updateInstalls=0;window.testOffer=JSON.parse(localStorage.getItem('test-update-offer')||'{"available":false,"current":"1.10.0"}');window.pywebview={api:{ops_check_update:async()=>{window.updateChecks++;return window.testOffer;},ops_restart_update:async()=>{window.updateInstalls++;return {error:'Simulated download failure'};}}};''')
   login('Employee');page.wait_for_function('window.updateChecks===1')
   page.locator('.headerMenu summary').click();expect(page.locator('#serverUpdateButton')).to_be_visible()
   page.evaluate("window.testOffer={available:true,version:'1.11.0',server:'0.70.0',minimum_server:'0.71.0',blocked:true}")
   page.locator('#serverUpdateButton').click();expect(page.locator('#opsAppUpdateDialog')).to_contain_text('Ask an administrator');expect(page.locator('[data-ops-update]')).to_be_hidden();assert page.evaluate('updateInstalls')==0
   page.locator('[data-ops-close]').click();page.evaluate("window.testOffer={available:true,version:'1.11.0',server:'0.71.0',minimum_server:'0.71.0',blocked:false}")
   page.locator('.headerMenu summary').click() if not page.locator('#serverUpdateButton').is_visible() else None
   page.locator('#serverUpdateButton').click();page.locator('[data-ops-update]').click();expect(page.locator('#opsAppUpdateDialog')).to_contain_text('kept open');assert page.evaluate('updateInstalls')==1
   page.evaluate('localStorage.setItem("test-update-offer",JSON.stringify(window.testOffer))');page.reload()
   expect(page.locator('#opsAppUpdateDialog')).to_contain_text('will update and restart',timeout=10000)
   expect(page.locator('#opsAppUpdateDialog')).to_contain_text('kept open',timeout=12000)
   assert page.evaluate('updateChecks===1&&updateInstalls===1')
   page.goto(base+'/office-ops-settings#backups');expect(page.locator('#settingsEmpty')).to_contain_text('does not have access')
   expect(page.locator('#backupConfig')).to_be_hidden()
   assert not errors,errors;browser.close()
 finally:f.close()
if __name__=='__main__':run()
