"""Automatic PIN entry, dismissible profile card, shared mobile dock and splash policy."""
import os,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import seed_legacy_test_pin,office_setting
import server


def run():
 f=CoordinatorFixture();out=Path('output/preview/mobile-experience');out.mkdir(parents=True,exist_ok=True)
 origin=f'http://127.0.0.1:{f.port}';errors=[]
 try:
  assert f.call('admin/clock-pin',dict(name='Admin',pin='0123'))[0]==200
  seed_legacy_test_pin('Second','012399')
  assert f.call('admin/permissions',dict(name='Second',grants={'use_pos':True,'use_pos_without_clocking_in':True,'use_ops_without_clocking_in':True}))[0]==200
  for name in ['Admin','Second']:assert f.call('admin/ops-start',dict(name=name,section='workforce',allow_choice=False,revision=0))[0]==200
  role=f.call('roles',dict(name='Dispatch only',grants={'view_schedule':True,'use_ops_without_clocking_in':True},ops_pages=['dispatch']))[1]['id']
  assert f.call('admin/user-role',dict(name='Employee',role_id=role))[0]==200
  assert f.call('admin/clock-pin',dict(name='Employee',pin='5678'))[0]==200
  assert f.call('admin/ops-start',dict(name='Employee',section='dispatch',allow_choice=False,revision=0))[0]==200
  server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   def create(width=390):
    ctx=browser.new_context(viewport={'width':width,'height':844},has_touch=width<740,is_mobile=width<740,reduced_motion='reduce')
    p=ctx.new_page();p.on('pageerror',lambda error:errors.append(str(error)));return ctx,p
   def digits(page,selector,value):
    for digit in value:page.locator(selector).get_by_role('button',name=digit,exact=True).click()
   desktop,p=create(1366);attempts=[]
   p.on('request',lambda request:attempts.append(request.post_data) if request.url.endswith('/api/ops-pin-login') else None)
   p.goto(origin);pin=p.locator('#opsStaffPin');expect(pin).to_be_editable();expect(pin).to_have_attribute('maxlength','4')
   pin.press_sequentially('0999');expect(p.locator('#opsPinError')).to_contain_text('Incorrect staff PIN');assert len(attempts)==1
   pin.press_sequentially('012');assert len(attempts)==1
   pin.press_sequentially('3');expect(p.locator('#workforce')).to_be_visible();assert len(attempts)==2
   desktop.close()
   ctx,p=create();media=[];attempts=[]
   p.on('request',lambda request:media.append(request.url) if 'mobile-intro.' in request.url else None)
   p.on('request',lambda request:attempts.append(request.post_data) if request.url.endswith('/api/ops-pin-login') else None)
   p.goto(origin+'/mobile');expect(p.locator('#opsStaffPin')).to_be_visible();expect(p.locator('#mobileIntro')).to_be_hidden();expect(p.locator('#replayIntro')).to_be_hidden();assert not media
   assert p.locator('#opsStaffPin').evaluate('(e)=>e.readOnly&&e.inputMode==="none"')
   p.locator('#opsPinLogin').get_by_text('Change six-digit PIN').click()
   pad='dialog[aria-label="Change six-digit PIN"] .staffPinKeys'
   digits(p,pad,'0123');assert attempts==[]
   digits(p,pad,'99')
   expect(p.locator('[name=newPin]')).to_be_visible()
   digits(p,pad,'01870187')
   p.get_by_text('Save PIN and sign in').click();expect(p.locator('#workforce')).to_be_visible();assert len(attempts)==1
   expect(p.locator('#signedInUser')).to_contain_text('Second')
   p.locator('#opsBottomSignOut').click();expect(p.locator('#opsPinLogin')).to_be_visible()
   # The reload used by sign-out returns to the default four-digit mode.
   expect(p.locator('#opsStaffPin')).to_have_attribute('maxlength','4');digits(p,'.opsPinKeys','0123')
   expect(p.locator('#workforce')).to_be_visible();card=p.locator('#profileWelcome');expect(card).to_be_visible()
   expect(card).to_have_class('panel profileWelcomeCard');expect(card.locator('#profileWelcomeSkip')).to_be_visible()
   p.screenshot(path=str(out/'profile-reminder-mobile.png'))
   card.locator('#profileWelcomeClose').click();expect(card).to_be_hidden();p.reload();expect(p.locator('#workforce')).to_be_visible();expect(card).to_be_hidden()
   for section in ['dispatch','receipts','print','paging','settings','comms','workforce']:
    dock=p.locator('#workDock');expect(dock).to_be_visible();dock.locator('[data-work-view=more]').click()
    p.locator(f'#opsMobilePages [data-ops-section={section}]').click();expect(p.locator('body')).to_have_attribute('data-section',section)
    expect(dock).to_be_visible();assert dock.evaluate('(e)=>getComputedStyle(e).position==="fixed"')
    rect=dock.bounding_box();assert rect['x']>=0 and rect['x']+rect['width']<=390 and rect['y']+rect['height']<=844
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
   p.locator('#workDock [data-work-view=more]').click();p.screenshot(path=str(out/'mobile-page-choices.png'));p.locator('#opsMobilePages [data-close]').click()
   p.screenshot(path=str(out/'mobile-bottom-navigation.png'))
   # OFFICE setting is native, defaults off, and takes effect at the next open.
   office=ctx.new_page();office.set_viewport_size({'width':1366,'height':900});office.goto(origin+'/office');expect(office.locator('#officeTiles')).to_be_visible()
   office_setting(office,'ops-mobile').click();form=office.locator('#officeMobileSettings');toggle=form.locator('[name=intro_enabled]');expect(toggle).not_to_be_checked()
   toggle.check();form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_contain_text('Mobile settings saved')
   p.locator('#opsBottomSignOut').click();p.emulate_media(reduced_motion='no-preference')
   with p.expect_request(lambda r:'mobile-intro.' in r.url):p.reload()
   expect(p.locator('#mobileVideo')).to_have_attribute('src',__import__('re').compile('mobile-intro'))
   assert media
   version=f.call('mobile-settings')[1]['revision'];assert f.call('mobile-settings',dict(revision=version,intro_enabled=False))[0]==200
   p.reload();expect(p.locator('#opsPinLogin')).to_be_visible();expect(p.locator('#mobileIntro')).to_be_hidden();expect(p.locator('#replayIntro')).to_be_hidden()
   digits(p,'.opsPinKeys','5678');expect(p.locator('#app')).to_be_visible()
   for selector in ['[data-work-view=mine]','[data-work-view=requests]','[data-work-message]']:
    expect(p.locator('#workDock '+selector)).to_be_hidden()
   p.locator('#workDock [data-work-view=more]').click()
   expect(p.locator('#opsMobilePages [data-ops-section]')).to_have_count(1)
   expect(p.locator('#opsMobilePages [data-ops-section=dispatch]')).to_be_visible()
   expect(p.locator('#opsMobilePages [data-tools]')).to_be_hidden()
   p.locator('#opsMobilePages [data-signout]').click();expect(p.locator('#opsPinLogin')).to_be_visible()
   ctx.close();assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS automatic four-digit login, incorrect PIN, required six-digit PIN replacement, mobile keyboard suppression, dismissible profile reminder, all-page dock and OFFICE splash policy')


if __name__=='__main__':run()
