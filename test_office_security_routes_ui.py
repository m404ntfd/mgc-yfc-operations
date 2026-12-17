"""The actual update payload routes every OFFICE security entry to themed editors."""
import ast,base64,gzip,lzma,json,os,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from release_payload import release_bytes
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
import server


def run():
 root=Path(__file__).resolve().parent
 module=ast.parse(release_bytes(root,'server.py'))
 assignment=next(n for n in module.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='POS_ASSETS' for t in n.targets))
 assets=eval(compile(ast.Expression(assignment.value),'<packaged OFFICE assets>','eval'),{'json':json,'base64':base64,'_web_asset_lzma':lzma})
 assert '/office-security#retail-' not in assets['pos.js'],'The update must not recreate the embedded security page'
 original=server.POS_ASSETS;server.POS_ASSETS=assets
 f=CoordinatorFixture();out=root/'output/preview/native-office-security';out.mkdir(parents=True,exist_ok=True)
 server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');requests=[];errors=[]
   page.on('request',lambda request:requests.append(request.url));page.on('pageerror',lambda error:errors.append(str(error)))
   page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   def native(action):
    expect(page.locator('#officeRoleForm' if action=='roles' else '#officeEmployeeIdentity')).to_be_visible()
    expect(page.locator('#officeSecurityFrame')).to_have_count(0)
    expect(page.locator('#officeWorkTitle')).to_have_text('Roles & permissions' if action=='roles' else 'Employee profiles & access')
    assert not page.evaluate('unfinished()')
   for action,query in [('user-setup','Employee profiles'),('roles','Roles permissions')]:
    office_setting(page,action).click();native(action)
    for theme,mode in [('classic-gray','light'),('midnight','dark')]:
     page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode])
     page.locator('#officeWorkTitle').scroll_into_view_if_needed();page.screenshot(path=str(out/f'packaged-{action}-{theme}.png'))
    page.locator('#officeBack').click()
    page.locator('#officeSearchInput').fill(query);page.locator('#officeSearchResults [data-office-action="'+action+'"]').click();native(action);page.locator('#officeBack').click()
   office_setting(page,'users').click();page.locator('#officeFullUserSetup').click();native('user-setup');page.locator('#officeBack').click()
   office_setting(page,'users').click();page.locator('#officeUserRows tr').filter(has_text='Employee').get_by_role('button',name='Edit user').click();native('user-setup');expect(page.locator('[data-employee-name]')).to_have_text('Employee')
   assert not any('/office-security' in url for url in requests),requests
   assert not errors,errors;browser.close()
 finally:f.close();server.POS_ASSETS=original
 print('PASS packaged OFFICE employee/role cards, search and user shortcuts open native themed editors without embedded Operations')


if __name__=='__main__':run()
