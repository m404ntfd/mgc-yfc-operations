from test_ui_helpers import office_setting
from test_ui_helpers import password_login_page
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_ui_helpers import open_checkout
from test_update_coordination import CoordinatorFixture

def run():
 f=CoordinatorFixture()
 try:
  code,result=f.call('pos/catalog-options-save',dict(request='f'*32,revision=0,categories=['Clothing'],printing=[],taxes=[]));assert code==200,result
  with sync_playwright() as pw:
   b=pw.chromium.launch(**({'executable_path':os.environ['TEST_CHROMIUM']} if os.environ.get('TEST_CHROMIUM') else {}))
   p=b.new_page(viewport={'width':1440,'height':1100},reduced_motion='reduce');errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   origin=f'http://127.0.0.1:{f.port}';p.goto(origin+'/office')
   password_login_page(p).locator('#login [name=name]').fill('Admin');p.locator('#login [name=password]').fill('testpassword');p.locator('#login button').click()
   expect(p.locator('#officeHub')).to_be_visible();office_setting(p,'receipt').click();form=p.locator('#storeProfileForm')
   form.locator('[name=name]').fill('MGC Test Store');form.locator('[name=tax]').fill('7.25');form.locator('[name=confirmed]').check();form.locator('button').first.click()
   expect(p.locator('#storeProfileForm [name=name]')).to_have_value('MGC Test Store');p.locator('dialog[open] .flowClose').click();office_setting(p,'catalog').click()
   product=p.locator('#flowProductForm');product.locator('[name=name]').fill('Catalog shirt');product.locator('[name=category]').select_option('Clothing');product.locator('[name=price]').fill('3.99');product.locator('button.primary').click()
   expect(p.locator('#flowProductStatus')).to_contain_text('Product saved');p.goto(origin+'/pos');expect(p.locator('#posCart')).to_contain_text('Tap a product')
   p.locator('#posCatalog button').filter(has_text='Catalog shirt').click();expect(p.locator('#posCart')).to_contain_text('$4.28')
   f.call('pos/product',dict(request='e'*32,name='Housewares item',category='Housewares',price=200,taxable=False));p.evaluate('posLoad()');p.locator('#posCatalog button').filter(has_text='Housewares item').click()
   expect(p.locator('#posCart')).to_contain_text('$6.28');cart=p.locator('#posCarts').input_value()
   p.reload();expect(p.locator('#posPanel')).to_be_visible();expect(p.locator('#posCart')).to_contain_text('$6.28')
   # Lose the response after the server commits cash. Retry must return the same receipt.
   def lose(route):
    route.fetch();route.abort();p.unroute('**/api/pos/cash',lose)
   p.route('**/api/pos/cash',lose)
   open_checkout(p);p.locator('#checkoutTender').fill('10.00');p.locator('#checkoutComplete').click()
   expect(p.locator('#checkoutComplete')).to_have_text('Retry / check this payment');p.locator('#checkoutComplete').click()
   expect(p.locator('#posReceipt dt').filter(has_text='Change').locator('xpath=following-sibling::dd[1]')).to_have_text('$3.72')
   with __import__('server').connect() as c:assert c.execute('SELECT COUNT(*) FROM pos_sales').fetchone()[0]==1
   p.locator('#posSalesShortcut').click();expect(p.locator('#checkoutReceiptList')).to_contain_text('$6.28');p.locator('#checkoutReceiptClose').click()
   # Opening Operations never replaces the POS or its saved cart.
   expect(p.locator('#posCart')).to_contain_text('Tap a product')
   p.locator('#posCatalog button').filter(has_text='Catalog shirt').click();expect(p.locator('#posCart')).to_contain_text('$4.28')
   saved=p.locator('#posCarts').input_value()
   for link,selector in [('linkClock','#workforce'),('linkReservations','#schedule'),('linkPaging','#paging')]:
    with p.expect_popup() as opened:p.locator('#'+link).click()
    operation=opened.value;expect(operation.locator(selector)).to_be_visible()
    assert operation.url.startswith(origin+'/') and '/pos' not in operation.url
    operation.close();expect(p.locator('#posCarts')).to_have_value(saved)
   p.locator('#navCheckout').click()
   p.screenshot(path=str(Path(os.environ.get('TEST_ARTIFACTS','..'))/'POS-1.0.0-Preview.png'),full_page=True)
   # POS participates in the existing safe-update acknowledgement workflow.
   f.call('update-flow/start',dict(version='99.0.0',ready=True));p.evaluate('pollFlow()')
   expect(p.locator('#updateDialog')).to_be_visible();p.locator('#updateMinimize').click()
   p.locator('#linkPaging').click();expect(p.locator('#updateDialog')).to_be_visible();expect(p.locator('#updateMinimize')).to_be_hidden()
   p.locator('#updateReady').click();expect(p.locator('#updateText')).to_contain_text('Waiting')

   assert not errors,errors;b.close()
 finally:f.close()
 print('PASS separate POS, cash checkout/retry, saved cart, Operations links and update acknowledgement')

if __name__=='__main__':run()
