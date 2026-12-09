"""Actual login, mobile keypads, clock gate and OFFICE exceptions using isolated data."""
import json,os,time,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
import server


def run():
 f=CoordinatorFixture();out=Path('output/preview/application-access');out.mkdir(parents=True,exist_ok=True)
 origin=f'http://127.0.0.1:{f.port}';errors=[]
 def call(path,data):
  code,result=f.call(path,data);assert code==200,(path,code,result);return result
 def periods():
  with server.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM work_periods')]
 def clock_out():
  with server.connect() as c:c.execute('UPDATE work_periods SET end=? WHERE end IS NULL',(int(time.time()),))
 def cart_rows():
  with server.connect() as c:return [tuple(r) for r in c.execute('SELECT * FROM pos_carts')]
 try:
  server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
  call('admin/permissions',dict(name='Employee',admin=False,grants={'use_pos':True,'view_schedule':True}))
  call('admin/clock-pin',dict(name='Employee',pin='0123'))
  call('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=0))
  call('pos/settings',dict(store='Sample store',tax_bps=0,confirmed=True,request=uuid.uuid4().hex))
  product=call('pos/product-save',dict(name='Sample product',category='Tests',price=500,taxable=False,rules={},request=uuid.uuid4().hex))['ids'][0]
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   def context(mobile=False):
    ctx=browser.new_context(viewport={'width':390,'height':844} if mobile else {'width':1920,'height':1080},has_touch=mobile,is_mobile=mobile,reduced_motion='reduce')
    ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
    return ctx
   def page(ctx,path):
    p=ctx.new_page();p.on('pageerror',lambda error:errors.append(str(error)));p.goto(origin+path);return p
   def keypad(p,selector,pin='0123'):
    for digit in pin:p.locator(selector).get_by_role('button',name=digit,exact=True).click()
   # Mobile PIN stays read-only to prevent mobile OS keyboard invocation.
   ops=context(True);p=page(ops,'/mobile');pin=p.locator('#opsStaffPin')
   expect(pin).to_be_visible();expect(pin).to_have_attribute('inputmode','none');assert pin.evaluate('(e)=>e.readOnly')
   p.locator('#opsLoginSwitch').click();expect(p.locator('#login [name=name]')).to_be_focused();expect(p.locator('#login [name=name]')).to_be_editable()
   p.locator('#opsLoginSwitch').click();keypad(p,'.opsPinKeys');p.locator('#opsPinLogin [type=submit]').click()
   gate=p.locator('#workAccessDialog');expect(gate).to_be_visible();assert periods()==[]
   p.screenshot(path=str(out/'STORE-OPS-Clock-In-Mobile.png'))
   gate.locator('[data-work-access-check]').click();expect(gate).to_be_visible();assert periods()==[]
   gate.locator('[data-work-access-in]').click();expect(gate).to_be_hidden();expect(p.locator('#workforce')).to_be_visible();assert len(periods())==1
   # A clock-out elsewhere blocks work but leaves existing unsaved form values intact.
   p.evaluate("()=>{const form=document.createElement('form');form.id='accessTestDraft';form.innerHTML='<input name=note>';document.body.append(form);}")
   p.locator('#accessTestDraft input').fill('Keep this draft');clock_out();p.evaluate('()=>WorkAccess.check()');expect(gate).to_be_visible()
   expect(p.locator('#accessTestDraft input')).to_have_value('Keep this draft')
   call('admin/permissions',dict(name='Employee',admin=False,grants={'use_pos':True,'view_schedule':True,'use_ops_without_clocking_in':True}))
   gate.locator('[data-work-access-check]').click();expect(gate).to_be_hidden();expect(p.locator('#accessTestDraft input')).to_have_value('Keep this draft');assert len(periods())==1
   p.evaluate("()=>{document.querySelector('#accessTestDraft').remove();changedForms.clear()}")
   p.locator('#opsBottomSignOut').click();expect(pin).to_be_visible()
   # Quick Time Clock remains usable off-clock and has its own keypad.
   p.locator('#loginTimeClock').click();quick=p.locator('#quickClockForm input');expect(quick).to_have_attribute('inputmode','none');assert quick.evaluate('(e)=>e.readOnly')
   keypad(p,'.staffPinKeys');quick.focus();quick.press('Enter');expect(p.locator('#workQuickBack')).to_be_visible();assert len(periods())==1
   ops.close()
   # DESK is still gated even with the independent STORE OPS exemption.
   desk=context(True);p=page(desk,'/pos');pin=p.locator('#deskPinForm [name=pin]');expect(pin).to_be_visible();assert pin.evaluate('(e)=>e.readOnly')
   p.locator('#deskPasswordToggle').click();expect(p.locator('#login [name=name]')).to_be_focused();expect(p.locator('#login [name=name]')).to_be_editable();p.locator('#deskPasswordToggle').click()
   keypad(p,'.deskKeypad');p.locator('#deskPinForm button.primary').click();gate=p.locator('#workAccessDialog');expect(gate).to_be_visible()
   gate.locator('[data-work-access-out]').click();expect(pin).to_be_visible();expect(gate).to_be_hidden()
   keypad(p,'.deskKeypad');p.locator('#deskPinForm button.primary').click();expect(gate).to_be_visible();gate.locator('[data-work-access-in]').click()
   expect(p.locator('#posCatalog')).to_be_visible();expect(gate).to_be_hidden();p.set_viewport_size({'width':1920,'height':1080})
   p.locator('[data-pos-product="'+product+'"]').click();expect(p.locator('#posCart')).to_contain_text('Sample product');before=cart_rows()
   clock_out();p.evaluate('()=>WorkAccess.check()');expect(gate).to_be_visible();assert cart_rows()==before
   p.screenshot(path=str(out/'DESK-Clock-Out-Keeps-Sale.png'))
   gate.locator('[data-work-access-in]').click();expect(gate).to_be_hidden();expect(p.locator('#posCart')).to_contain_text('Sample product');assert cart_rows()==before
   desk.close();clock_out()
   # Real keyboard entry continues to work on desktop.
   desktop=context();p=page(desktop,'/pos');pin=p.locator('#deskPinForm [name=pin]');expect(pin).to_be_editable();pin.fill('0123');pin.press('Enter');expect(p.locator('#workAccessDialog')).to_be_visible();desktop.close()
   # OFFICE access is independent of timecard status on multiple devices.
   # view_pos_sales alone previously fell through a conflicting DESK permission check.
   call('admin/permissions',dict(name='Second',admin=False,grants={'view_pos_sales':True}))
   count=len(periods())
   for _ in range(2):
    office=context();p=page(office,'/office');p.locator('#login [name=name]').fill('Second');p.locator('#login [name=password]').fill('testpassword');p.locator('#login button').click()
    expect(p.locator('#officeTiles')).to_be_visible();expect(p.locator('#workAccessDialog')).to_have_count(0);office.close()
   assert len(periods())==count
   # Both exceptions are configurable in the existing OFFICE permission editor.
   admin=context();p=page(admin,'/office');p.locator('#login [name=name]').fill('Admin');p.locator('#login [name=password]').fill('testpassword');p.locator('#login button').click()
   office_setting(p,'roles').click()
   role=call('roles',dict(name='Clock exceptions',grants={}))['id']
   p.reload();office_setting(p,'roles').click();p.locator(f'[data-office-role="{role}"]').click()
   for permission in ('use_pos_without_clocking_in','use_ops_without_clocking_in'):
    expect(p.locator(f'[data-office-grant="{permission}"]')).to_be_visible()
   assert not errors,errors
   browser.close()
 finally:f.close()
 print('PASS mobile PIN/password/quick-clock entry, explicit punches, independent exceptions, retained work, desktop typing, OFFICE on multiple devices, role controls')

if __name__=='__main__':run()
