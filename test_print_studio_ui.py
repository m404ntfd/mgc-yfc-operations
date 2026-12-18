import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting,password_login_page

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
