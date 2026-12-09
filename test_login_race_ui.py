"""A delayed startup session cannot undo a newer password or automatic PIN login."""
import os
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture


def run():
 f=CoordinatorFixture()
 try:
  assert f.call('admin/permissions',dict(name='Employee',grants={'manage_users':True,'use_pos':True,'use_pos_without_clocking_in':True,'use_ops_without_clocking_in':True}))[0]==200
  assert f.call('admin/clock-pin',dict(name='Employee',pin='0123'))[0]==200
  assert f.call('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=0))[0]==200
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   for app in ['office','pos','ops']:
    page=browser.new_page(viewport={'width':1366,'height':900});errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(f'http://127.0.0.1:{f.port}/'+('' if app=='ops' else app))
    field=page.locator('#login [name=name]' if app=='office' else '#deskPinForm [name=pin]' if app=='pos' else '#opsStaffPin')
    expect(field).to_be_visible()
    # Hold exactly one startup response; the newer login still uses the real server.
    page.evaluate('''()=>{const original=api;let hold=true;api=(path,...args)=>{
     if(path==='session'&&hold){hold=false;return new Promise(resolve=>window.releaseOldSession=resolve);}
     return original(path,...args);
    };window.oldStartup=boot();}''')
    if app=='office':
     field.fill('Employee');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click()
    else:field.fill('0123')
    target=page.locator('#officeSettingsSearch' if app=='office' else '#posCatalog' if app=='pos' else '#workforce')
    expect(target).to_be_visible();assert page.evaluate('user.name')=='Employee'
    page.evaluate('async()=>{releaseOldSession({setup:false,user:null});await oldStartup;}')
    expect(target).to_be_visible();expect(page.locator('#auth')).to_be_hidden()
    assert page.evaluate('user.name')=='Employee'
    assert not errors,errors
    page.close()
   browser.close()
 finally:f.close()
 print('PASS delayed startup cannot undo OFFICE password or DESK/STORE OPS automatic PIN sign-in')


if __name__=='__main__':run()
