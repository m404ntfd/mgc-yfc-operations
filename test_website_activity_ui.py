"""Native OFFICE report preview, using synthetic metadata and a local server."""
import json,os,time,copy
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
import server
from test_update_coordination import CoordinatorFixture
from test_website_activity import sample_report
from test_ui_helpers import office_setting
from test_theme_contrast import AUDIT

def run():
 f=CoordinatorFixture();out=Path('output/preview/website-activity');out.mkdir(parents=True,exist_ok=True)
 server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
 queries=[]
 def upstream(token):
  with server.connect() as c:q=server.website_activity_redeem(c,{'token':token})['query']
  queries.append(q);result=sample_report()
  if q['site']:
   for key in ('sites','pages','forms','submissions'):result[key]=[r for r in result[key] if r['site']==q['site']]
  if q['page']:
   for key in ('pages','forms','submissions'):result[key]=[r for r in result[key] if r['page']==q['page']]
  if q['form']:
   for key in ('forms','submissions'):result[key]=[r for r in result[key] if r['form']==q['form']]
  if q['start']>'2026-12-09':
   for key in ('sites','pages','forms','submissions','daily'):result[key]=[]
  result['totals']={'views':sum(r['views'] for r in result['pages']),'submissions':sum(r['submissions'] for r in result['forms']),'pages':len(result['pages'])}
  result['submission_count']=result['totals']['submissions']
  if q['offset']:result['submissions']=result['submissions'][:5]
  return result
 try:
  with patch.object(server,'website_activity_fetch',side_effect=upstream),sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));page=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   def login(name='Admin'):
    page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill(name);page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
   def open_report():
    office_setting(page,'website-activity').click();expect(page.locator('#websiteReportStatus')).to_have_text('Report updated.')
   def run_report():page.locator('#websiteRun').click();expect(page.locator('#websiteReportStatus')).to_have_text('Report updated.')
   login();open_report();expect(page.locator('#websiteViews')).to_have_text('240');expect(page.locator('#officeBreadcrumb')).to_contain_text('Website Activity')
   assert page.locator('#websiteActivity iframe').count()==0
   widths=page.locator('.websiteViewsBar').evaluate_all('(bars)=>bars.map(b=>b.getBoundingClientRect().width)');assert widths[0]<widths[-1],widths
   page.locator('#websiteStart').fill('2026-12-01');page.locator('#websiteEnd').fill('2026-12-09');run_report()
   page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'");page.set_viewport_size({'width':1920,'height':1400});page.locator('#websiteActivity').scroll_into_view_if_needed();page.screenshot(path=str(out/'office-website-activity.png'));page.set_viewport_size({'width':1920,'height':1080})
   page.locator('[data-website-tab=submissions]').click();expect(page.locator('#websiteTable')).to_contain_text('TEST-1');page.locator('#websiteNext').click();expect(page.locator('#websitePageStatus')).to_have_text('51–55 of 55');expect(page.locator('#websiteNext')).to_be_disabled();page.locator('#websitePrevious').click();expect(page.locator('#websitePageStatus')).to_have_text('1–50 of 55')
   page.locator('#websiteSite').select_option('thrift');run_report();assert queries[-1]['site']=='thrift';expect(page.locator('#websiteViews')).to_have_text('70')
   page.locator('#websitePage').select_option('/application');page.locator('#websiteForm').select_option('employment');run_report();assert queries[-1]['page']=='/application' and queries[-1]['form']=='employment';expect(page.locator('#websiteSubmissions')).to_have_text('15')
   page.locator('[data-website-tab=forms]').click();expect(page.locator('#websiteTable')).to_contain_text('Employment application')
   with page.expect_download() as download:page.locator('#websiteExport').click()
   csv=Path(download.value.path()).read_text(encoding='utf-8-sig');assert 'Employment application' in csv and 'private@example.com' not in csv
   page.locator('#websiteStart').fill('2027-01-01');page.locator('#websiteEnd').fill('2027-01-02');run_report();expect(page.locator('#websiteViews')).to_have_text('0');expect(page.locator('#websiteTable')).to_contain_text('No form submissions')
   page.locator('#websiteStart').fill('2026-12-01');page.locator('#websiteEnd').fill('2026-12-09');page.locator('#websiteSite').select_option('');page.locator('#websitePage').select_option('');page.locator('#websiteForm').select_option('');run_report()
   audit=AUDIT.replace("document.querySelectorAll('button,", "document.querySelectorAll('#websiteActivity :is(button,").replace("span,time,a,th,td')", "span,time,a,th,td)')")
   for theme in ('classic-gray','harbor-blue','midnight','coastyouth-red'):
    for mode in ('light','dark'):
     page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode]);issues=page.evaluate(audit);assert not issues,(theme,mode,issues)
   page.locator('[data-website-tab=submissions]').click();page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'");page.screenshot(path=str(out/'office-website-submissions-dark.png'),full_page=True)
   page.set_viewport_size({'width':390,'height':844});page.locator('#websiteActivity').scroll_into_view_if_needed();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');page.screenshot(path=str(out/'office-website-mobile.png'),full_page=True);page.set_viewport_size({'width':1920,'height':1080})
   page.route('**/api/website-activity/report?*',lambda r:r.fulfill(status=503,json={'error':'Website reporting temporarily unavailable.'}));page.locator('#websiteRun').click();expect(page.locator('#websiteReportStatus')).to_have_text('Website reporting temporarily unavailable.');expect(page.locator('#websiteExport')).to_be_disabled();page.unroute('**/api/website-activity/report?*');run_report()
   held=[];page.route('**/api/website-activity/report?*',lambda r:held.append(r));page.locator('#websiteRun').click();page.locator('#officeBack').click();expect(page.locator('#websiteActivity')).to_be_hidden();assert held;held[0].fulfill(json=dict(sample_report(),filters=queries[-1]));page.unroute('**/api/website-activity/report?*');expect(page.locator('#websiteActivity')).to_be_hidden()
   # Report-only staff can use OFFICE without POS, customer data, or a clock punch.
   page.context.clear_cookies();assert f.call('admin/permissions',dict(name='Employee',admin=False,grants={'view_website_activity':True}))[0]==200
   login('Employee');open_report();assert page.evaluate("officeMenuCards().filter(c=>!['office-appearance','suite-manuals'].includes(c.action)).map(c=>c.action)")==['website-activity']
   # Static help is available to signed-in OFFICE users, not a new operational grant.
   assert page.evaluate("officeMenuCards().some(c=>c.action==='suite-manuals')")
   page.evaluate("officeAction('suite-manuals')")
   expect(page.locator('#suiteManuals')).to_be_visible()
   expect(page.locator('#suiteManuals h3')).to_have_text('OFFICE')
   page.locator('#suiteManuals button').first.click()
   expect(page.locator('#suiteManuals')).to_have_count(0)
   with server.connect() as c:assert c.execute('SELECT count(*) FROM work_periods').fetchone()[0]==0
   page.get_by_role('button',name='Log out',exact=True).click();expect(page.locator('#auth')).to_be_visible();expect(page.locator('#websiteActivity')).to_be_hidden();expect(page.locator('#websiteTable')).to_have_text('');assert not errors,errors
   browser.close()
 finally:f.close()
 print('PASS Website Activity UI, filters, pagination, CSV, themes, mobile, stale/error cleanup and report-only OFFICE access')

if __name__=='__main__':run()
