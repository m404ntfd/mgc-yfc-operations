"""Receipt allocations in OFFICE: preview, touch form, calculations and guarded saves."""
from test_ui_helpers import password_login_page
import base64,io,os,sqlite3
from contextlib import closing
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from playwright.sync_api import sync_playwright,expect
import test_server as fixture
from test_ui_helpers import office_setting


def run():
 F=fixture.Tests;F.setUpClass();out=Path('output/preview/receipt-allocations');out.mkdir(parents=True,exist_ok=True)
 try:
  F.call('setup',dict(name='Admin',password='testpassword'))
  F.call('user',dict(name='Accounting',password='testpassword'))
  F.call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':True,'submit_receipts':True}))
  F.call('admin/receipt-categories',dict(categories=['Office','Ministry']))
  img=Image.new('RGB',(520,640),'white');draw=ImageDraw.Draw(img)
  try:font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf' if os.name=='nt' else 'DejaVuSans.ttf',22)
  except OSError:font=ImageFont.load_default(size=22)
  for i,line in enumerate(['SAMPLE RECEIPT','Office & ministry supplies','--------------------------------','Paper                       $10.00','Copies                       $0.50','Donation                     $2.00','Tax (7.000%)                 $0.74','--------------------------------','TOTAL                       $13.24','','Sample data for preview only']):draw.text((30,35+i*45),line,font=font,fill='black')
  image=io.BytesIO();img.save(image,format='PNG');body=base64.b64encode(image.getvalue()).decode();ident='a'*32
  assert F.call('receipt-submit',dict(id=ident,category='Multiple Categories',filename='Sample receipt.png',body=body,total_cents=1324))[0]==200
  assert F.call('receipt-submit',dict(id='b'*32,category='Office',filename='Single category.png',body=body,total_cents=1324))[0]==200
  # Existing uploads without totals must remain manageable without replacing their attachments.
  with closing(sqlite3.connect(Path(F.tmp.name)/'schedule.db')) as c:
   c.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)',('c'*32,100,'Admin','Office','Older receipt.png','image/png',image.getvalue(),'fixture'))
   c.commit()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(**({'executable_path':os.environ['TEST_CHROMIUM']} if os.environ.get('TEST_CHROMIUM') else {}))
   page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{F.port}/office');password_login_page(page).locator('#login [name=name]').fill('Accounting');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#auth')).to_be_hidden()
   office_setting(page,'receipt-all').click();frame=page.frame_locator('#officeReceiptsFrame')
   expect(frame.locator('[data-receipt-allocation]')).to_have_count(3)
   page.screenshot(path=str(out/'manage-links-desktop.png'))
   def open_editor(receipt=ident):
    frame.locator('[data-receipt-allocation][href="/api/receipt-file/'+receipt+'"]').click();expect(frame.locator('.receiptAllocationForm')).to_be_visible();expect(frame.locator('#receiptViewerContent img')).to_be_visible()
   open_editor('c'*32)
   legacy=frame.locator('.receiptAllocationForm');expect(legacy.locator('[name=receipt_total]')).to_have_value('');expect(legacy.locator('[name=receipt_total]')).to_be_editable()
   legacy.locator('[name=receipt_total]').fill('13.24');legacy.locator('[name=category]').select_option('Office');legacy.locator('[name=amount]').fill('10')
   page.once('dialog',lambda dialog:dialog.accept());frame.locator('[data-receipt-close]').click()
   assert F.call('receipt-allocation/'+'c'*32)[1]['receipt']['total_cents'] is None
   open_editor('c'*32);expect(legacy.locator('[name=receipt_total]')).to_have_value('')
   legacy.locator('[name=receipt_total]').fill('13.24');legacy.locator('[name=category]').select_option('Ministry');legacy.locator('[name=amount]').fill('13.24');legacy.locator('[name=taxable]').uncheck()
   legacy.locator('button[type=submit]').click();expect(legacy.locator('[role=status]')).to_contain_text('allocations match');expect(legacy.locator('[name=receipt_total]')).not_to_be_editable()
   with page.expect_download() as download:frame.locator('[data-receipt-save]').click()
   assert Path(download.value.path()).read_bytes()==image.getvalue()
   frame.locator('[data-receipt-close]').click();expect(frame.locator('[data-receipt-row="'+'c'*32+'"] .receiptAmount')).to_have_text('$13.24')
   open_editor('b'*32);expect(legacy.locator('[name=receipt_total]')).not_to_be_editable();frame.locator('[data-receipt-close]').click()
   open_editor();form=frame.locator('.receiptAllocationForm');lines=form.locator('.receiptAllocationLine')
   # Zoom, pan and fit change only the preview, not the downloaded receipt.
   preview=frame.locator('#receiptViewerContent');zoom=frame.locator('[data-receipt-zoom-value]')
   expect(frame.locator('[data-receipt-zoom-in]')).to_be_enabled();initial=int(zoom.inner_text().rstrip('%'))
   for _ in range(7):frame.locator('[data-receipt-zoom-in]').click()
   assert int(zoom.inner_text().rstrip('%'))>initial
   preview.evaluate('e=>e.scrollTop=0');box=preview.bounding_box()
   page.mouse.move(box['x']+box['width']/2,box['y']+box['height']*.75);page.mouse.down();page.mouse.move(box['x']+box['width']/2,box['y']+box['height']*.25,steps=8);page.mouse.up()
   assert preview.evaluate('e=>e.scrollTop')>0
   frame.locator('[data-receipt-fit]').click();assert preview.evaluate('e=>e.scrollTop')==0
   expect(form.locator('[name=tax_rate]')).to_have_value('7.000');expect(lines.nth(0).locator('[name=taxable]')).to_be_checked()
   lines.nth(0).locator('[name=description]').fill('Paper');lines.nth(0).locator('[name=category]').select_option('Office');lines.nth(0).locator('[name=amount]').fill('10')
   expect(lines.nth(0).locator('output')).to_have_text('$10.70');expect(form.locator('[data-remaining-total]')).to_have_text('$2.54')
   form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('Saved partial allocation')
   form.locator('[data-add-line]').click();expect(lines.nth(1).locator('[name=taxable]')).to_be_checked()
   lines.nth(1).locator('[name=description]').fill('Copies');lines.nth(1).locator('[name=category]').select_option('Office');lines.nth(1).locator('[name=amount]').fill('.5');expect(lines.nth(1).locator('output')).to_have_text('$0.54')
   form.locator('[data-add-line]').click();lines.nth(2).locator('[name=description]').fill('Donation');lines.nth(2).locator('[name=category]').select_option('Ministry');lines.nth(2).locator('[name=amount]').fill('2');expect(lines.nth(2).locator('output')).to_have_text('$2.14')
   form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('exceeds the receipt total')
   lines.nth(2).locator('[name=taxable]').uncheck();expect(lines.nth(2).locator('output')).to_have_text('$2.00');expect(form.locator('[data-remaining-total]')).to_have_text('$0.00')
   form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('allocations match')
   assert not frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   frame.locator('[data-receipt-close]').click();expect(frame.locator('#receiptViewer')).to_have_count(0);expect(page.locator('#officeReceiptsFrame')).not_to_have_css('position','fixed');open_editor();expect(lines).to_have_count(3);expect(lines.nth(2).locator('[name=taxable]')).not_to_be_checked()
   # A stale editor cannot overwrite another staff member's allocation.
   saved=F.call('receipt-allocation/'+ident)[1]
   assert F.call('receipt-allocation/'+ident,dict(revision=saved['revision'],tax_millis=6000,lines=saved['lines']))[0]==200
   form.locator('[name=tax_rate]').fill('6.125');form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('Another user changed')
   page.once('dialog',lambda dialog:dialog.dismiss());frame.locator('[data-receipt-close]').click();expect(form).to_be_visible()
   page.once('dialog',lambda dialog:dialog.accept());frame.locator('[data-receipt-close]').click();open_editor();expect(form.locator('[name=tax_rate]')).to_have_value('6.000')
   form.locator('[name=tax_rate]').fill('7.000')
   page.route('**/api/receipt-allocation/*',lambda route:route.abort() if route.request.method=='POST' else route.continue_())
   form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).not_to_have_text('Saving allocations…');expect(lines).to_have_count(3);expect(form.locator('[name=tax_rate]')).to_have_value('7.000')
   page.unroute('**/api/receipt-allocation/*');form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('allocations match')
   # Add/remove is an edit, even if no text field changes.
   form.locator('[data-add-line]').click();lines.nth(3).locator('[data-remove-line]').click();assert frame.locator('body').evaluate('()=>window.hasUnfinishedWork()')
   form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('allocations match')
   for theme,mode in [('classic-gray','light'),('midnight','dark')]:
    page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode]);page.wait_for_timeout(100)
    for width,height in [(1920,1080),(390,844)]:
     page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(100)
     assert frame.locator('body').evaluate('()=>document.documentElement.scrollWidth<=innerWidth')
     assert frame.locator('#receiptViewer').evaluate('e=>e.scrollWidth<=e.clientWidth')
     assert frame.locator('#receiptViewer').evaluate('e=>e.scrollHeight<=e.clientHeight+1')
     top=frame.locator('.receiptPreview').bounding_box();bottom=frame.locator('.receiptAllocationPanel').bounding_box()
     assert top['y']+top['height']<=bottom['y'],(top,bottom)
     expect(form.locator('button[type=submit]')).to_be_in_viewport()
     assert form.locator('[role=status]').evaluate('e=>{const a=e.getBoundingClientRect(),b=e.closest(".receiptAllocationPanel").getBoundingClientRect();return a.bottom<=b.bottom+1}')
     assert page.locator('#officeReceiptsFrame').evaluate('e=>Math.abs(e.getBoundingClientRect().height-innerHeight)<2'),page.locator('#officeReceiptsFrame').evaluate('e=>({height:e.getBoundingClientRect().height,viewport:innerHeight,style:e.style.cssText,classes:e.className})')
     frame.locator('.receiptAllocationBody').evaluate('e=>e.scrollTop=0');frame.locator('.receiptAllocationPanel').evaluate('e=>e.scrollTop=0');frame.locator('.receiptAllocationLines').evaluate('e=>e.scrollTop=0')
     if width==1920:expect(lines.nth(0)).to_be_in_viewport(ratio=1)
     page.screenshot(path=str(out/f'allocations-{theme}-{width}.png'))
     if width==390:
      lines.nth(0).locator('[name=amount]').scroll_into_view_if_needed();expect(lines.nth(0).locator('output')).to_be_in_viewport();expect(lines.nth(0).locator('[name=taxable]')).to_be_enabled()
      page.screenshot(path=str(out/f'allocations-{theme}-mobile-lines.png'))
   page.set_viewport_size({'width':1920,'height':1080})
   F.call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':False,'submit_receipts':True}))
   form.locator('[name=tax_rate]').fill('6.000');form.locator('button[type=submit]').click();expect(form.locator('[role=status]')).to_contain_text('OFFICE access permission is required.')
   assert F.call('receipt-allocation/'+ident)[1]['tax_millis']==7000
   assert not errors,errors;browser.close()
 finally:F.tearDownClass()
 print('PASS allocation preview, permission checks, cent rounding, conflict/retry handling and desktop/mobile themes')


if __name__=='__main__':run()
