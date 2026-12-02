"""Receipt category controls stay visible and properly clear or retain unsaved work."""
import base64,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting


def run():
 f=CoordinatorFixture();out=Path('output/preview/receipt-category-editor');out.mkdir(parents=True,exist_ok=True)
 try:
  categories=[f'{7000+i}.10 - Sample category {i+1}' for i in range(80)]
  f.call('admin/receipt-categories',dict(categories=categories))
  f.call('receipt-submit',dict(id='a'*32,category=categories[0],filename='original.pdf',body=base64.b64encode(b'%PDF-original').decode(),total_cents=1070))
  original=f.call('receipts?scope=all')[1]['receipts']
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click()
   office_setting(page,'ops-receipts').click();frame=page.frame_locator('#officeOpsSettingsFrame');field=frame.locator('#receiptCodes');status=frame.locator('#receiptSettingsResult');save=frame.locator('#saveReceiptCategories');discard=frame.locator('#discardReceiptCategories')
   expect(field).to_have_value('\n'.join(categories));expect(status).to_have_text('No unsaved changes.')
   for width,height in [(1920,1080),(1366,768),(390,844)]:
    page.set_viewport_size({'width':width,'height':height});save.scroll_into_view_if_needed();expect(save).to_be_in_viewport();expect(discard).to_be_in_viewport()
    assert frame.locator('body').evaluate('()=>document.documentElement.scrollWidth<=innerWidth')
    assert field.evaluate('e=>e.getBoundingClientRect().height<=320')
    field.scroll_into_view_if_needed();field.click();expect(save).to_be_in_viewport();expect(discard).to_be_in_viewport()
    page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'")
    page.screenshot(path=str(out/f'category-editor-{width}.png'))
   page.set_viewport_size({'width':1920,'height':1080})
   field.fill('\n'.join(categories+['New category']));expect(status).to_contain_text('Unsaved changes');assert frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   page.locator('#officeBack').click();expect(page.locator('#posStatus')).to_contain_text('Save or discard');expect(field).to_be_visible()
   save.click();expect(status).to_have_text('Receipt categories saved.');expect(page.locator('#posStatus')).to_have_text('Receipt categories saved.')
   assert not frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   assert f.call('receipt-categories')[1]['configured_categories']==sorted(categories+['New category'])
   page.locator('#officeBack').click();expect(page.locator('#officeOpsSettingsFrame')).to_be_hidden()
   office_setting(page,'ops-receipts').click();expect(field).to_have_value('\n'.join(sorted(categories+['New category'])))
   baseline=field.input_value();field.fill('Unsaved replacement');discard.click();expect(field).to_have_value(baseline);expect(status).to_contain_text('Changes discarded');assert not frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   field.fill(baseline+'\nRetry category')
   page.route('**/api/admin/receipt-categories',lambda route:route.abort())
   save.click();expect(status).to_contain_text('Not saved.');expect(field).to_have_value(baseline+'\nRetry category');expect(save).to_be_enabled();expect(discard).to_be_enabled()
   assert frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   page.unroute('**/api/admin/receipt-categories');save.click();expect(status).to_have_text('Receipt categories saved.');assert not frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   field.fill(field.input_value()+'\nTemporary');field.fill(field.evaluate('e=>e.defaultValue'));field.dispatch_event('change');expect(status).to_have_text('No unsaved changes.');assert not frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   page.locator('#officeBack').click();expect(page.locator('#officeOpsSettingsFrame')).to_be_hidden()
   assert f.call('receipts?scope=all')[1]['receipts']==original
   assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS visible category actions, save/discard navigation, failed-save retry, unchanged receipts and desktop/mobile layouts')


if __name__=='__main__':run()
