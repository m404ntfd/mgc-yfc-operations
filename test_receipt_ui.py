"""Mobile/desktop receipt form and authenticated return routing."""
from test_ui_helpers import password_login_page
import os
from test_server import Tests as F
from playwright.sync_api import sync_playwright,expect
from pathlib import Path

def run():
 F.setUpClass();out=Path('output/preview/receipt-totals');out.mkdir(parents=True,exist_ok=True)
 try:
  F.call('setup',{'name':'Admin','password':'testpassword'})
  F.call('admin/receipt-categories',{'categories':['Ministry','Supplies']})
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));errors=[]
   for width in (390,1280):
    context=browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(f'http://127.0.0.1:{F.port}')
    page.locator('#receiptShortcut').click();expect(page.locator('#receiptUpload')).to_be_visible();expect(page.locator('#auth')).to_be_hidden()
    expect(page.locator('#opsPanelNav')).to_be_hidden()
    expect(page.locator('#receiptCategory option').nth(1)).to_have_text('Multiple Categories')
    page.locator('#receiptCategory').select_option('Multiple Categories');page.locator('#receiptAssignee').select_option(label='Admin')
    page.locator('#receiptFile').set_input_files({'name':'receipt.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.4\nreceipt'})
    requests=[];page.on('request',lambda request:requests.append(request) if request.url.endswith('/api/receipt-submit') else None)
    page.locator('#receiptSubmitNew').click();assert page.locator('#receiptTotal').evaluate('e=>e.validity.valueMissing');assert not requests
    page.locator('#receiptTotal').fill('12.345');page.locator('#receiptSubmitNew').click();assert page.locator('#receiptTotal').evaluate('e=>e.validity.patternMismatch');assert not requests
    page.locator('#receiptTotal').fill('1234.56');page.locator('#receiptCategory').focus()
    page.evaluate("document.body.dataset.retailTheme='classic-gray';window.appAppearance.set('light')")
    page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    page.screenshot(path=str(out/f'receipt-upload-{width}.png'),full_page=True)
    page.evaluate("window.appAppearance.set('dark')")
    page.screenshot(path=str(out/f'receipt-upload-dark-{width}.png'),full_page=True)
    page.evaluate("window.appAppearance.set('light')")
    page.route('**/api/receipt-submit',lambda route:route.abort())
    page.locator('#receiptSubmitNew').click();expect(page.locator('#receiptResult')).not_to_have_text('');expect(page.locator('#receiptResult')).not_to_contain_text('Receipt saved')
    expect(page.locator('#receiptTotal')).to_have_value('1234.56');expect(page.locator('#receiptFilename')).to_have_text('receipt.pdf')
    page.unroute('**/api/receipt-submit')
    page.locator('#receiptSubmitNew').click();expect(page.locator('#receiptResult')).to_contain_text('Ready for the next receipt')
    expect(page.locator('#receiptFilename')).to_have_text('No file selected.');expect(page.locator('#receiptCategory')).to_have_value('');expect(page.locator('#receiptTotal')).to_have_value('')
    assert requests[-1].post_data_json['total_cents']==123456
    page.locator('#receiptFile').set_input_files({'name':'receipt.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.4\nreceipt'})
    page.locator('#receiptTotal').fill('.5');page.locator('#receiptCategory').focus();expect(page.locator('#receiptTotal')).to_have_value('0.50')
    page.locator('#receiptCategory').select_option('Supplies');page.get_by_role('button',name='Reset',exact=True).click();page.locator('#confirmReceiptReset').click()
    expect(page.locator('#receiptFilename')).to_have_text('No file selected.');expect(page.locator('#receiptCategory')).to_have_value('');expect(page.locator('#receiptTotal')).to_have_value('')
    page.locator('#receiptReturn').click();expect(page.locator('#auth')).to_be_visible();expect(page.locator('#app')).to_be_hidden()
    password_login_page(page).locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click()
    expect(page.locator('#sectionChooser[open],#receipts:not([hidden])')).to_be_visible()
    if page.locator('#sectionChooser').is_visible():
     page.locator('[name=section][value=receipts]').check();page.locator('#sectionChooserForm button').click()
    expect(page.locator('#receipts')).to_be_visible();page.locator('#viewMyReceipts').click();expect(page.locator('#receiptHistoryResults')).to_contain_text('Total: $1,234.56');page.locator('#receiptHistoryBack').click()
    page.locator('#openReceiptUpload').click();page.locator('#receiptReturn').click();expect(page.locator('#receipts')).to_be_visible()
    page.locator('#openReceiptUpload').click();expect(page.locator('#receiptUpload')).to_be_visible();context.clear_cookies();page.locator('#receiptReturn').click();expect(page.locator('#auth')).to_be_visible();expect(page.locator('#app')).to_be_hidden()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    context.close()
   assert not errors,errors;browser.close()
 finally:F.tearDownClass()
 print('PASS receipt upload, reset, next receipt, guest isolation and daily-page return on mobile/desktop')
if __name__=='__main__':run()
