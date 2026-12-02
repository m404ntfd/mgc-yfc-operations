"""Accounting table: real queries, selections, export, preview and role boundaries."""
import base64, csv, io, os, sqlite3
from contextlib import closing
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import test_server as fixture
from test_ui_helpers import office_setting
from test_theme_contrast import AUDIT


def run():
 F=fixture.Tests;F.setUpClass();out=Path('output/preview');out.mkdir(parents=True,exist_ok=True)
 try:
  F.call('setup',dict(name='Admin',password='testpassword'))
  for name in ['Accounting','Other']:F.call('user',dict(name=name,password='testpassword'))
  F.call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':True,'submit_receipts':True}))
  F.call('admin/receipt-categories',dict(categories=['Office','Thrift Mart','Ministry']))
  png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWQ0AAAAASUVORK5CYII=')
  categories=['Office','Thrift Mart','Ministry']
  names=['Office supplies','Store cleaning supplies','Ministry event materials','Vehicle fuel','Printer paper','Delivery supplies']
  status,data=F.call('receipt-submit',dict(id=f'{1:032x}',category='Office',filename='=1+1.png',body=base64.b64encode(png).decode(),total_cents=2475,reimbursement_required=True));assert status==200,data
  # Populate pagination fixtures directly, without bypassing the real upload rate limit.
  # These representative employees and documents exist only in this temporary database.
  with closing(sqlite3.connect(Path(F.tmp.name)/'schedule.db')) as c:
   owner=c.execute('SELECT profile_id FROM receipt_ownership WHERE receipt_id=?',(f'{1:032x}',)).fetchone()[0]
   for i in range(31):
    ident=f'{i+1:032x}';actor=['Sample Alex','Sample Jordan','Sample Morgan'][i%3];at=1796133600+i*3100
    if i==0:c.execute('UPDATE receipts SET actor=?,at=? WHERE id=?',(actor,at,ident));continue
    c.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)',(ident,at,actor,categories[i%3],f'{names[i%6]} {i:02d}.png','image/png',png,'isolated-test'))
    c.execute('INSERT INTO receipt_ownership VALUES(?,?)',(ident,owner))
    c.execute('INSERT INTO receipt_details VALUES(?,?,?)',(ident,int(i%2==0),int(i%4==0)))
   c.commit()
   before=c.execute('SELECT * FROM receipts ORDER BY id').fetchall()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(**({'executable_path':os.environ['TEST_CHROMIUM']} if os.environ.get('TEST_CHROMIUM') else {}))
   page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.add_init_script('window.print=()=>{window.__printRequested=true;}')
   origin=f'http://127.0.0.1:{F.port}'
   def login(name):
    page.goto(origin+'/office');page.locator('#login [name=name]').fill(name);page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#auth')).to_be_hidden()
   login('Accounting');office_setting(page,'receipt-all').click();frame=page.frame_locator('#officeReceiptsFrame')
   expect(frame.locator('#allReceipts')).to_be_visible();expect(frame.locator('#allReceiptCount')).to_have_text('1–25 of 31 receipts')
   expect(frame.locator('#allReceiptRows')).to_contain_text('Not recorded')
   expect(frame.locator('#allReceiptFilters [name=category] option').nth(1)).to_have_text('Multiple Categories')
   expect(frame.locator('#allReceiptNext')).to_be_in_viewport()
   expect(frame.locator('#receiptCategoriesOpen')).to_be_hidden()
   frame.locator('#allReceiptNext').click();expect(frame.locator('#allReceiptCount')).to_have_text('26–31 of 31 receipts');expect(frame.locator('#allReceiptNext')).to_be_disabled()
   frame.locator('[data-receipt-sort=filename]').click();expect(frame.locator('#allReceiptRows tr').first).to_contain_text('=1+1.png')
   frame.locator('#allReceiptRows input').nth(0).check();frame.locator('#allReceiptRows input').nth(1).check();expect(frame.locator('#allReceiptSelection')).to_contain_text('2 selected')
   assert frame.locator('body').evaluate('()=>!window.hasUnfinishedWork()')
   with page.expect_download() as download:frame.locator('#allReceiptSave').click()
   rows=list(csv.reader(io.StringIO(Path(download.value.path()).read_text(encoding='utf-8-sig'))));assert len(rows)==3,rows;assert rows[1][0]=="'=1+1.png",rows
   assert rows[0][4]=='Receipt total (USD)' and rows[1][4]=='$24.75',rows
   frame.locator('#allReceiptPrint').click();expect(frame.locator('#receiptListPrint tbody tr')).to_have_count(2)
   frame.locator('body').evaluate("()=>window.dispatchEvent(new Event('afterprint'))")
   frame.locator('#allReceiptRows a').first.click();expect(frame.locator('#receiptViewer img')).to_be_visible();expect(frame.locator('[data-receipt-print]')).to_be_enabled();assert all(p==page or p.url.startswith('edge://downloads-hub/') for p in page.context.pages),[p.url for p in page.context.pages]
   with page.expect_download() as original:frame.locator('[data-receipt-save]').click()
   assert Path(original.value.path()).read_bytes()==png
   frame.locator('[data-receipt-print]').click();expect(frame.locator('#receiptAttachmentPrint img')).to_have_count(1)
   frame.locator('body').evaluate("()=>window.dispatchEvent(new Event('afterprint'))");frame.locator('[data-receipt-close]').click()
   frame.locator('#allReceiptFilters [name=category]').select_option('Ministry');frame.locator('#allReceiptFilters [name=reimbursement]').select_option('required');frame.locator('#allReceiptFilters button[type=submit]').click();expect(frame.locator('#allReceiptCount')).to_have_text('1–5 of 5 receipts');expect(frame.locator('#allReceiptSelection')).to_contain_text('No receipts selected')
   frame.locator('#allReceiptFilters [name=search]').fill('no such receipt');frame.locator('#allReceiptFilters button[type=submit]').click();expect(frame.locator('#allReceiptRows')).to_contain_text('No receipts match');expect(frame.locator('#allReceiptSave')).to_be_disabled()
   frame.locator('#allReceiptClear').click();expect(frame.locator('#allReceiptCount')).to_have_text('1–25 of 31 receipts')
   page.route('**/api/receipts?*',lambda route:route.abort());frame.locator('#allReceiptRefresh').click();expect(frame.locator('#allReceiptCount')).to_have_text('Receipts unavailable');expect(frame.locator('#allReceiptRows tr')).to_have_count(0);expect(frame.locator('#allReceiptPrint')).to_be_disabled();page.unroute('**/api/receipts?*')
   frame.locator('#allReceiptRefresh').click();expect(frame.locator('#allReceiptCount')).to_have_text('1–25 of 31 receipts')
   # Theme checks cover unselected and selected rows, table headers and controls.
   frame.locator('#allReceiptRows input').nth(1).check()
   themes=['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+x for x in ['blue','teal','violet','rose','graphite']]
   # Canvas normalizes modern color(srgb ...) values used by color-mix before auditing.
   audit=AUDIT.replace("const rgba=c=>(c.match(/[\\d.]+/g)||[]).map(Number);", "const cv=document.createElement('canvas'),cx=cv.getContext('2d',{willReadFrequently:true}),colors=new Map();cv.width=cv.height=1;const rgba=c=>{if(colors.has(c))return colors.get(c);cx.clearRect(0,0,1,1);cx.fillStyle=c;cx.fillRect(0,0,1,1);const v=[...cx.getImageData(0,0,1,1).data];v[3]/=255;colors.set(c,v);return v;};")
   for theme in themes:
    for mode in ['light','dark']:
     page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode]);page.wait_for_timeout(60)
     issues=frame.locator('body').evaluate(audit)
     assert not issues,(theme,mode,issues)
     assert frame.locator('#allReceiptFilters [name=from]').evaluate('e=>getComputedStyle(e).colorScheme')==('dark' if theme=='midnight' else 'light')
   frame.locator('[data-receipt-sort=date]').click();frame.locator('[data-receipt-sort=date]').click();expect(frame.locator('#allReceiptCount')).to_have_text('1–25 of 31 receipts');frame.locator('#allReceiptRows input').nth(1).check()
   page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'");page.wait_for_timeout(80)
   page.screenshot(path=str(out/'OFFICE-All-Receipts-Desktop.png'))
   frame.locator('#allReceipts').screenshot(path=str(out/'OFFICE-All-Receipts-Table.png'))
   page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'");page.wait_for_timeout(80)
   page.screenshot(path=str(out/'OFFICE-All-Receipts-Dark.png'))
   for width in [1366,1024,390]:
    page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(80)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
    assert frame.locator('body').evaluate('()=>document.documentElement.scrollWidth<=innerWidth'),width
    assert frame.locator('#allReceiptTable').is_visible()
   frame.locator('#allReceiptFilters [name=search]').fill('Sample Jordan');frame.locator('#allReceiptFilters button[type=submit]').click();expect(frame.locator('#allReceiptCount')).to_have_text('1–10 of 10 receipts')
   page.set_viewport_size({'width':1440,'height':1000});office_setting(page,'receipt-accounting').click();expect(page.frame_locator('#officeReceiptsFrame').locator('#receipts')).to_be_visible()
   office_setting(page,'receipt-all').click();frame=page.frame_locator('#officeReceiptsFrame');expect(frame.locator('#allReceiptCount')).to_have_text('1–25 of 31 receipts')
   # Revoking access cannot leave an exportable cached list.
   F.call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':False}))
   frame.locator('#allReceiptSave').click();expect(frame.locator('#allReceiptRows tr')).to_have_count(0);expect(frame.locator('#allReceiptSave')).to_be_disabled()
   page.locator('#signOut').click();expect(page.locator('#officeReceiptsFrame')).to_have_count(0)
   login('Other');expect(page.locator('#officeNav [data-office-section=accounting]')).to_be_hidden();page.goto(origin+'/office-receipts#all');expect(page.locator('#allReceipts')).to_be_hidden();expect(page.locator('#receiptHistorySummary')).to_contain_text('Permission')
   assert not errors,errors;browser.close()
  with closing(sqlite3.connect(Path(F.tmp.name)/'schedule.db')) as c:assert c.execute('SELECT * FROM receipts ORDER BY id').fetchall()==before
  print('PASS all-receipt table, paging, sorting, filters, selection, safe CSV, original download/print, themes, mobile overflow, failed reload, permission revocation and unchanged receipts')
 finally:F.tearDownClass()


if __name__=='__main__':run()
