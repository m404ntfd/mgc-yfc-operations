import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting,password_login_page

def check_large_zip(studio):
    import json,tempfile,zipfile,server
    limit=256*1024*1024
    rows=[dict(kind='product',id=f'bulk-{i}',name=f'Bulk {i}',artwork=f'artwork/{i}.pdf') for i in range(32)]
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'bulk.zip'
        manifest=json.dumps(dict(schema_version=1,records=rows)).encode()
        def write(size):
            with zipfile.ZipFile(path,'w') as z:
                for row in rows:z.writestr(row['artwork'],b'x'*size)
                z.writestr('catalog.json',manifest)
        write(0)
        size,extra=divmod(limit-path.stat().st_size,32)
        manifest+=b' '*extra
        write(size)
        assert path.stat().st_size==limit
        studio.locator('[data-act=zip]').click()
        status=studio.locator('[role=status]')
        def preview():
            studio.locator('input[type=file]').set_input_files(str(path))
            studio.locator('[data-act=inspect]').click()
        with path.open('ab') as file:file.write(b'x')
        preview()
        expect(status).to_contain_text('up to 256 MB')
        with path.open('rb+') as file:file.truncate(limit)
        preview()
        expect(studio.locator('section')).not_to_have_attribute('inert','',timeout=240000)
        expect(status).to_contain_text('Validated')
        expect(studio.locator('#zipReview')).to_contain_text('32 new')
        studio.locator('[data-act=import]').click()
        expect(studio.locator('section')).not_to_have_attribute('inert','',timeout=120000)
        expect(status).to_contain_text('Imported hidden drafts')
        assert not server.studio_uploads
        with server.connect() as c:
            state=server.studio_read(c)
            assert len([x for x in state['records'] if x['id'].startswith('bulk-') and not x['visible']])==32
            assert not state['live']
            assert c.execute('SELECT sum(length(body)) FROM studio_assets').fetchone()[0]==size*32
        print('PASS exact 256 MB OFFICE ZIP, oversized rejection, preview, private artwork and hidden drafts')

def run():
    out=Path('output/studio');out.mkdir(parents=True,exist_ok=True)
    f=CoordinatorFixture()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            p=browser.new_page(viewport={'width':1440,'height':900})
            p.set_default_timeout(5500)
            errors=[]
            p.on('pageerror',lambda err:errors.append(str(err)))
            url=f'http://127.0.0.1:{f.port}'
            try:
                if (out/'logo.png').exists():
                    p.route('https://yfcprintshop.coastyfc.com/logo.png',lambda r:r.fulfill(path=out/'logo.png'))
                else:
                    p.route('https://yfcprintshop.coastyfc.com/logo.png',lambda r:r.abort())
                p.goto(url+'/office')
                password_login_page(p).locator('#login [name=name]').fill('Admin')
                p.locator('#login [name=password]').fill('testpassword')
                p.locator('#login button').click()
                office_setting(p,'print-studio').click()
                studio=p.locator('#printStudio')
                if os.environ.get('TEST_STUDIO_LIMIT'):
                    check_large_zip(studio)
                    return
                studio.locator('[data-act=new-product]').click()
                studio.locator('[name=name]').fill('Practice product')
                studio.locator('[name=price]').fill('18.50')
                studio.locator('button[type=submit]').click()
                expect(studio.locator('[role=status]')).to_contain_text('Saved draft')
                studio.locator('[data-act=quick][data-key=custom-1]').click()
                studio.locator('[data-grid=tiers] [data-act=row]').click()
                studio.locator('[data-grid=tiers] [data-cell=qty]').last.fill('12')
                studio.locator('[data-grid=tiers] [data-cell=price]').last.fill('11.00')
                studio.locator('button[type=submit]').click()
                expect(studio.locator('[role=status]')).to_contain_text('Saved draft')
                studio.locator('[data-act=quick][data-key=custom-1]').click()
                studio.locator('[data-act=item-preview]').click()
                item=p.frame_locator('#printStudio iframe')
                item.locator('.size select').first.select_option('M')
                item.locator('.size input').first.fill('12')
                expect(item.locator('#price')).to_contain_text('$11.00')
                # Adult M includes the configured $2.50 size surcharge.
                expect(item.locator('#total')).to_have_text('$162.00')
                item.locator('.size select').first.select_option('Youth M')
                expect(item.locator('#total')).to_have_text('$132.00')
                assert not p.request.get(url+'/api/print-shop/store').json()['records']
                studio.locator('section [data-act=quick]').click()
                expect(studio.locator('[name=name]')).to_have_value('Custom T-Shirt')
                studio.locator('[data-act=quick][data-key=starter]').click()
                studio.locator('[data-grid=components] [data-act=row]').click()
                studio.locator('[data-cell=qty]').fill('48')
                studio.locator('[data-cell=label]').fill('Sample tee')
                studio.locator('button[type=submit]').click()
                expect(studio.locator('[role=status]')).to_contain_text('Saved draft')
                studio.screenshot(path=out/'catalog.png')
                studio.locator('[data-act=preview]').click()
                frame=p.frame_locator('#printStudio iframe')
                expect(frame.locator('.hero')).to_be_visible()
                p.goto(url+'/print-shop?preview=1')
                p.locator('.hero').wait_for()
                p.screenshot(path=out/'store.png')
                p.locator('nav [href="#custom"]').click()
                p.locator('#colors label').filter(has_text='Navy').first.click()
                p.locator('#placement label').last.click()
                p.locator('.size select').first.select_option('M')
                p.locator('#add').click()
                p.locator('.size select').last.select_option('Youth L')
                expect(p.locator('#total')).to_have_text('$39.50')
                p.locator('.teeBuilder').screenshot(path=out/'picker.png')
                import base64
                png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
                p.locator('#files').set_input_files(dict(name='sample.png',mimeType='image/png',buffer=png))
                p.locator('#photo svg image').wait_for()
                p.locator('#builder .cta').click()
                expect(p.locator('.cartline')).to_contain_text('$39.50')
                p.locator('[data-remove]').click()
                p.locator('[aria-label=Close]').click()
                p.locator('nav [href="#shop"]').click()
                p.locator('[href="#yfc-1"]').first.click()
                p.locator('.size select').select_option('M')
                p.locator('#builder .cta').click()
                expect(p.locator('#request button')).to_be_disabled()
                p.set_viewport_size(dict(width=390,height=844))
                p.locator('[aria-label=Close]').click()
                p.screenshot(path=out/'mobile.png')
                assert not errors,errors
                print('PASS OFFICE package editing and preview, storefront and mobile cart')
            finally:
                print(errors[:3])
                if p.locator('#printStudio').count():print(p.locator('#printStudio [role=status]').inner_text())
                p.screenshot(path=out/'last.png')
                browser.close()
    finally:f.close()

if __name__=='__main__':run()
