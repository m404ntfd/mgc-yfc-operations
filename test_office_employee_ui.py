"""Native employee settings use shared APIs and isolated synthetic employee data."""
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
  assert f.call('admin/office-user-details',dict(name='Employee',revision=0,city='Original city',phone='2285550100',email='sample@example.test'))[0]==200
  assert f.call('workforce/site',dict(name='Sample store',latitude=30.4,longitude=-88.8,radius=100,address='Sample address'))[0]==200
  site=f.call('workforce/sites')[1]['sites'][0]['id']
  assert f.call('workforce/assignment',dict(name='Employee',jobs=['Driver'],sites=[site],primary_job='Driver',primary_site=site,require_location=True))[0]==200
  assert f.call('workforce/jobs',dict(action='add',name='Cashier'))[0]==200
  role=f.call('roles',dict(name='Sample dispatch role',grants={'view_schedule':True,'text_contacts':True}))[1]['id']
  def rows(names):
   with server.connect() as c:return {name:[tuple(r) for r in c.execute('SELECT * FROM '+name+' ORDER BY rowid')] for name in names}
  with server.connect() as c:
   account=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
   c.execute('INSERT INTO work_periods VALUES(?,?,?,?,?,?)',(91,account,100,None,'Sample store',None));c.execute('INSERT INTO work_breaks VALUES(?,?,?,?)',(92,91,110,None))
  tables=['work_periods','work_breaks','pos_sales','jobs','photos','receipts'];history=rows(tables)
  settings_tables=['users','permissions','user_grants','user_roles','receipt_profiles','user_identity','office_user_details','work_assignments','work_clock_pins'];initial=rows(settings_tables)
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   def login(name='Admin',password='testpassword'):
    page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill(name);page.locator('#login [name=password]').fill(password);page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   def save(form):form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).not_to_contain_text('Unsaved');expect(form.locator('[data-ops-save]')).to_be_disabled()
   def tab(key,form):page.locator('[data-employee-tab="'+key+'"]').click();expect(page.locator(form)).to_be_visible()
   login();office_setting(page,'user-setup').click();identity=page.locator('#officeEmployeeIdentity');contact=page.locator('#officeEmployeeContact');expect(identity).to_be_visible();expect(page.locator('#officeSecurityFrame')).to_have_count(0)
   assert rows(settings_tables)==initial,'Viewing a profile changed saved data'
   contact.locator('[name=city]').fill('Changed city');tab('access','#officeEmployeeContact');expect(page.locator('[data-employee-status]')).to_contain_text('Save or discard')
   contact.locator('[data-ops-discard]').click();expect(contact.locator('[name=city]')).to_have_value('Original city');assert rows(settings_tables)==initial
   identity.locator('[name=first]').fill('Jordan');identity.locator('[name=last]').fill('Preview');save(identity)
   contact.locator('[name=city]').fill('Gulfport');save(contact)
   assert f.call('admin/user-identity?name=Employee')[1]['first']=='Jordan';details=f.call('admin/office-user-details?name=Employee')[1];assert details['city']=='Gulfport' and details['phone']=='2285550100' and details['email']=='sample@example.test'
   audit=AUDIT.replace("document.querySelectorAll('button,", "document.querySelectorAll('#officeOpsSettings :is(button,").replace("span,time,a,th,td')", "span,time,a,th,td)')")
   for theme in ['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+c for c in ['blue','teal','violet','rose','graphite']]:
    for mode in ['light','dark']:
     page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode]);issues=page.evaluate(audit);assert not issues,(theme,mode,issues)
   page.set_viewport_size({'width':1920,'height':1800});page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'");page.locator('#officeWorkTitle').scroll_into_view_if_needed();page.screenshot(path=str(out/'office-employee-profile.png'))
   page.set_viewport_size({'width':390,'height':844});contact.scroll_into_view_if_needed();assert contact.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1');page.screenshot(path=str(out/'office-employee-mobile.png'));page.set_viewport_size({'width':1440,'height':1000})
   tab('work','#officeEmployeeWork');work=page.locator('#officeEmployeeWork');work.locator('.workJobPicker summary').click();expect(work.locator('[data-work-job][value=Driver]')).to_be_checked();work.locator('[data-work-job][value=Cashier]').check();work.locator('[name=primary_job]').select_option('Cashier');save(work);assignment=f.call('workforce/assignment?name=Employee')[1]['assignment'];assert set(assignment['jobs'])=={'Driver','Cashier'} and assignment['primary_job']=='Cashier' and assignment['sites']==[site] and assignment['require_location']
   tab('access','#officeEmployeeRole');access=page.locator('#officeEmployeeRole');access.locator('[name=role_id]').select_option(str(role));save(access);expect(page.locator('#officeEmployeeIndividual .opsSaveBar')).to_be_hidden();assert f.call('roles')[1]['assignments']['Employee']==role
   access.locator('[name=role_id]').select_option('');save(access);individual=page.locator('#officeEmployeeIndividual');expect(individual.locator('.opsSaveBar')).to_be_visible();individual.locator('[data-individual-search]').fill('text');assert not page.evaluate('unfinished()');individual.locator('[data-employee-grant=text_contacts]').uncheck();save(individual);assert f.call('admin/permission-catalog')[1]['users'][0]['grants'].get('text_contacts') is False
   tab('security','#officeEmployeePassword');pin=page.locator('#officeEmployeePin');pin.locator('[name=pin]').fill('0042');save(pin);expect(pin.locator('[name=pin]')).to_have_value('');assert len(rows(['work_clock_pins'])['work_clock_pins'])==1
   page.once('dialog',lambda d:d.accept());page.locator('[data-clear-employee-pin]').click();expect(page.locator('[data-pin-status]')).to_have_text('PIN cleared.');assert rows(['work_clock_pins'])['work_clock_pins']==[]
   password=page.locator('#officeEmployeePassword');password.locator('[name=password]').fill('new-test-password');password.locator('[name=confirm]').fill('new-test-password');save(password);assert f.call('login',dict(name='Employee',password='new-test-password'),f.client('password-check'))[0]==200
   tab('profile','#officeEmployeeDisplay');display=page.locator('#officeEmployeeDisplay');display.locator('[name=new_name]').fill('Renamed employee');save(display);expect(page.locator('[data-employee-name]')).to_have_text('Renamed employee')
   with server.connect() as c:assert c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Renamed employee'").fetchone()[0]==account
   display.locator('[name=new_name]').fill('Employee');save(display)
   assert rows(tables)==history,'Employee settings changed operational history'
   page.locator('#officeBack').click();office_setting(page,'users').click();page.locator('#officeUserRows tr').filter(has_text='Employee').get_by_role('button',name='Edit user').click();expect(page.locator('#officeEmployeeIdentity')).to_be_visible();expect(page.locator('#officeSecurityFrame')).to_have_count(0)
   # A scheduling-only manager sees assignments, without access to personal/security data.
   page.context.clear_cookies();assert f.call('admin/permissions',dict(name='Employee',grants={'manage_staff_schedule':True}))[0]==200;login('Employee','new-test-password');office_setting(page,'user-setup').click();expect(page.locator('#officeEmployeeWork')).to_be_visible();expect(page.locator('[data-employee-tab]')).to_have_count(1);expect(page.locator('#officeEmployeeIdentity')).to_have_count(0)
   assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS native employee profile, shared role/individual access, contact preservation, assignments, password/PIN, limited manager and unchanged open timecards/breaks/history')

if __name__=='__main__':run()
