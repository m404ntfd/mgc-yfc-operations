"""Browser smoke checks for Operations section routing and branding."""
from test_ui_helpers import password_login_page
import os
from pathlib import Path
import test_server
from playwright.sync_api import sync_playwright,expect

def run():
 Fixture=test_server.Tests
 Fixture.setUpClass()
 try:
  Fixture.call('setup',{'name':'Admin','password':'testpassword'})
  with sync_playwright() as p:
   browser=p.chromium.launch(**({'executable_path':os.environ['TEST_CHROMIUM']} if os.environ.get('TEST_CHROMIUM') else {}));errors=[]
   for width,path in [(390,'/mobile'),(1280,'/')]:
    guest=browser.new_page(viewport={'width':width,'height':844},reduced_motion='reduce')
    guest.on('pageerror',lambda e:errors.append(str(e)))
    guest.goto(f'http://127.0.0.1:{Fixture.port}{path}')
    expect(guest.locator('#opsPanelNav')).to_be_hidden()
    expect(guest.locator('.operationsTitle')).to_be_hidden()
    expect(guest.locator('#loginBrand')).to_be_visible()
    for section in ('dispatchSection','pagingSection','receiptsSection','printSection','commsSection','workforceSection','appearanceMenu','chooseStartSection'):
     guest.locator('#receiptShortcut').click()
     expect(guest.locator('#receiptUpload')).to_be_visible()
     expect(guest.locator('.opsNavigation')).to_be_hidden()
     # Hidden navigation still enforces authentication if a stale event fires.
     guest.locator('#'+section).evaluate('(button)=>button.click()')
     prompt=guest.get_by_role('button',name='Log in first',exact=True)
     expect(prompt).to_be_visible()
     expect(guest.locator('#receiptUpload')).to_be_visible()
     prompt.click()
     expect(guest.locator('#receiptUpload')).to_be_hidden()
     expect(guest.locator('#currentSection')).to_have_text('Sign in')
     expect(guest.locator('#login [name=name]')).to_be_focused()
    guest.close()
   page=browser.new_page(viewport={'width':390,'height':844});page.on('pageerror',lambda e:errors.append(str(e)))
   page.emulate_media(reduced_motion='reduce');page.goto(f'http://127.0.0.1:{Fixture.port}')
   password_login_page(page).locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click()
   page.locator('[name=section][value=receipts]').check();page.locator('#sectionChooserForm button').click()
   expect(page.locator('#receipts')).to_be_visible();expect(page.locator('.operationsTitle')).to_contain_text('CoastYouth Retail STORE OPS');expect(page.locator('#currentSection')).to_have_text('Receipts & Accounting')
   if page.locator('#profileWelcomeSkip').is_visible():page.locator('#profileWelcomeSkip').click()
   artifacts=Path(os.environ.get('TEST_ARTIFACTS',Fixture.tmp.name));artifacts.mkdir(parents=True,exist_ok=True)
   for width in (1920,1280,390,320):
    page.set_viewport_size({'width':width,'height':1080 if width>=1280 else 844})
    expect(page.locator('.operationsTitle')).to_contain_text('STORE OPS - Receipts & Accounting')
    expect(page.locator('#storeMenuButton')).to_be_hidden()
    expect(page.locator('#receiptsSection')).to_have_attribute('aria-current','page')
    assert page.locator('.operationsTitle #currentSection').count()==1
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    rects=page.locator('#opsPanelNav button:visible').evaluate_all('(buttons)=>buttons.map(b=>b.getBoundingClientRect().top)')
    assert len(set(rects))==1,rects
    if width==1920:assert page.locator('#opsPanelNav').evaluate('(nav)=>nav.scrollWidth<=nav.clientWidth')
    page.locator('body>header').screenshot(path=str(artifacts/f'ops-header-{width}.png'))
   assert page.locator('body>header').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(6, 122, 6)'
   page.reload();expect(page.locator('#receipts')).to_be_visible()
   page.locator('#pagingSection').click();expect(page.locator('#currentSection')).to_have_text('Store Associate Paging');expect(page.locator('#receipts')).to_be_hidden()
   assert page.locator('body>header').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(122, 21, 32)'
   page.locator('#dispatchSection').click();expect(page.locator('#app')).to_be_visible();expect(page.locator('#paging')).to_be_hidden()
   for width in (1920,390):
    page.set_viewport_size({'width':width,'height':1080 if width==1920 else 844})
    page.locator('body>header').screenshot(path=str(artifacts/f'ops-dispatch-header-{width}.png'))
   page.locator('#receiptsSection').click();expect(page.locator('#app')).to_be_hidden()
   page.context.clear_cookies();page.reload();expect(page.locator('#receipts')).to_be_hidden();expect(page.locator('#auth')).to_be_visible()
   assert not errors,errors;browser.close()
 finally:Fixture.tearDownClass()
 print('PASS branding, section colors, receipts navigation, saved start section and logout')
if __name__=='__main__':run()
