from test_ui_helpers import clock_in_test_user
"""Permission visibility and themed minimize-lock dialog against sample data."""
import json, os, uuid
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from test_update_coordination import CoordinatorFixture
from test_theme_contrast import AUDIT


def run():
 f=CoordinatorFixture();out=Path('output/preview');out.mkdir(parents=True,exist_ok=True)
 info=dict(app='pos',device='a'*32,version='1.26.0',configured=True,nonce='b'*64,minimize_locked=False,computer=dict(id='c'*32,hostname='SAMPLE-DESK',macs=[],os='Windows fixture'))
 try:
  assert f.call('pos/terminal-save',dict(request=uuid.uuid4().hex,name='Sample register',device=info['device'],enabled=True))[0]==200
  assert f.call('computers/self',info)[0]==200
  assert f.call('computers/register',dict(id='c'*32,revision=0,name='Sample register',role='pos',app='pos',device=info['device']))[0]==200
  origin=f'http://127.0.0.1:{f.port}'
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or (r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' if os.name=='nt' else None))
   for name,permitted in [('Admin',True),('Employee',False),('Second',True)]:
    if name!='Admin':assert f.call('admin/permissions',dict(name=name,grants={'use_pos':True,'manage_pos_window':permitted},can_create=False,see_requests=False))[0]==200
    if name!='Admin':clock_in_test_user(f.call,name)
    context=browser.new_context(viewport={'width':1920,'height':1000})
    context.expose_binding('applyWindowLock',lambda source,token:f.call('pos/window-lock-redeem',dict(token=token,device=info['device'],nonce=info['nonce']),f.client('d'))[1])
    context.add_init_script('window.fixtureInfo='+json.dumps(info)+''';window.pywebview={api:{kiosk_info:async()=>window.fixtureInfo,terminal_info:async()=>window.fixtureInfo,set_minimize_lock:async token=>{const result=await window.applyWindowLock(token);if(result.error)return result;window.fixtureInfo.minimize_locked=result.enabled;return {ok:true,minimize_locked:result.enabled}}}};''')
    context.request.post(origin+'/api/login',data=dict(name=name,password='testpassword'),headers={'X-Dispatch':'1'})
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)));page.goto(origin+'/pos?kiosk=1')
    expect(page.locator('#nativeTerminalStatus')).to_contain_text('Registered')
    page.wait_for_function('()=>user && !posBusy && !writeCount')
    page.locator('#deskSettings summary').click()
    if not permitted:
     expect(page.locator('#deskMinimizeLock')).to_be_hidden();page.evaluate('deskMinimizeLock()');expect(page.locator('#deskMinimizeLockForm')).to_have_count(0)
    else:
     page.locator('#deskMinimizeLock').click();expect(page.locator('#deskMinimizeLockForm')).to_be_visible()
     expect(page.locator('#deskMinimizeLockForm [name=enabled]')).not_to_be_checked()
     if name=='Admin':
      for theme in ('classic-gray','midnight'):
       page.evaluate('theme=>applyRetailTheme({theme})',theme)
       assert not [issue for issue in page.evaluate(AUDIT) if issue.get('id')=='deskMinimizeLockForm' or issue.get('text') in ('Enable minimize lock','Save setting')],page.evaluate(AUDIT)
       page.screenshot(path=str(out/('DESK-Minimize-Lock-'+theme+'.png')))
     page.locator('#deskMinimizeLockForm [name=enabled]').check();page.locator('#deskMinimizeLockForm .primary').click()
     expect(page.locator('#deskMinimizeLockForm')).to_have_count(0);expect(page.locator('#deskMinimizeLock')).to_contain_text('On')
     page.wait_for_function('()=>!kioskBusy');page.locator('#deskSettings summary').click();page.locator('#deskMinimizeLock').click()
     expect(page.locator('#deskMinimizeLockForm [name=enabled]')).to_be_checked();page.locator('#deskMinimizeLockForm [name=enabled]').uncheck();page.locator('#deskMinimizeLockCancel').click()
     expect(page.locator('#deskMinimizeLockForm')).to_have_count(0);assert page.evaluate('fixtureInfo.minimize_locked')
    assert not errors,errors;context.close()
   browser.close()
  print('PASS minimize-lock UI permissions, save/cancel, Classic Gray and dark theme previews')
 finally:f.close()


if __name__=='__main__':run()
