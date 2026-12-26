"""OFFICE suite guides on desktop and phone. No outbound email."""
import os
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting,password_login_page

def run():
 f=CoordinatorFixture()
 try:
  version=Path('VERSION').read_text().strip()
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
   p=b.new_page(viewport={'width':1280,'height':900})
   errors=[]
   p.on('pageerror',lambda e:errors.append(str(e)))
   p.goto(f'http://127.0.0.1:{f.port}/office')
   password_login_page(p).locator('#login [name=name]').fill('Admin')
   p.locator('#login [name=password]').fill('testpassword')
   p.locator('#login button').click()
   office_setting(p,'suite-manuals').click()
   d=p.locator('#suiteManuals')
   expect(d).to_be_visible()
   reviewed,*guides=Path('APPLICATION-MANUALS.txt').read_text('ascii').strip().split('\n\n')
   assert reviewed==version,'Review APPLICATION-MANUALS.txt for this release'
   assert len(guides)>=8
   expect(d.locator('summary')).to_contain_text(version)
   expect(d.locator('option')).to_have_count(len(guides))
   for i,g in enumerate(guides):
    name,*steps=g.splitlines()
    d.locator('select').select_option(str(i))
    expect(d.locator('h3')).to_have_text(name)
    url=d.locator('a').get_attribute('href')
    mail=parse_qs(urlsplit(url).query)
    assert url.startswith('mailto:?') and version in mail['subject'][0] and len(url)<1900
    assert all(s in mail['body'][0] for s in steps)
    with p.expect_download() as download:d.locator('.primary').click()
    path=download.value.path()
    data=path.read_bytes()
    assert data.startswith(b'%PDF-') and version in download.value.suggested_filename
    assert data[int(data.split(b'startxref\n')[1].splitlines()[0]):].startswith(b'xref')
    if os.environ.get('CHECK_GUIDE_PDF'):
     import pypdf
     pages=pypdf.PdfReader(path,strict=True).pages
     assert len(pages)==1
     text=' '.join(pages[0].extract_text().split())
     assert all(s in text for s in [version,name,*steps]),(name,text)
    p.set_viewport_size({'width':360,'height':740})
    assert d.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
   d.get_by_role('button',name='Close').click()
   p.set_viewport_size({'width':1280,'height':900})
   p.locator('#officeSearchInput').fill('Application manuals')
   p.locator('#officeSearchResults [data-office-action=suite-manuals]').click()
   expect(d).to_be_visible()
   d.get_by_role('button',name='Close').click()
   expect(d).to_have_count(0)
   assert not errors,errors
   b.close()
   print('PASS manual navigation, mobile layout, PDF downloads and email drafts')
 finally:f.close()

if __name__=='__main__':run()
