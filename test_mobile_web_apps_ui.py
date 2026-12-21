"""Mobile app launch and navigation checks using disposable Operations data."""
import os,struct
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_print_order_manager import sample_order


def run():
    fixture=CoordinatorFixture()
    try:
        origin=f'http://127.0.0.1:{fixture.port}'
        sample_order()
        import uuid
        def seed(action,**values):
            status,result=fixture.call('pos/'+action,dict(request=uuid.uuid4().hex,**values))
            assert status==200,result
        seed('settings',store='Sample store',tax_bps=700,confirmed=True)
        seed('product-save',name='Clothing',category='Shirts',price=100,taxable=False,rules={'open_priced':True})
        seed('product-save',name='Book',category='Reading',price=250,taxable=False,rules={})
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
            icons=set()
            for app in ('office','pos','print-order-manager'):
                root='/'+app+'/'
                context=browser.new_context(viewport={'width':390,'height':844},has_touch=True,is_mobile=True)
                context.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                page=context.new_page()
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(origin+root[:-1])
                expect(page.locator('link[rel=manifest]')).to_have_attribute('href',root+'manifest.webmanifest')
                manifest=context.request.get(origin+root+'manifest.webmanifest').json()
                assert manifest['scope']==manifest['id']==manifest['start_url']==root
                assert manifest['display']=='standalone'
                for size in (180,192,512):
                    path=root+f'icon-{size}.png'
                    if size==180:
                        expect(page.locator('link[rel=apple-touch-icon]')).to_have_attribute('href',path)
                    else:assert any(i['src']==path for i in manifest['icons'])
                    icon=context.request.get(origin+path).body()
                    assert struct.unpack('>II',icon[16:24])==(size,size) and icon not in icons
                    icons.add(icon)
                page.goto(origin+root)
                page.wait_for_function('navigator.serviceWorker.controller !== null',timeout=10000)
                expect(page.locator('.mobileInstall')).to_be_visible()
                page.locator('.mobileInstall').tap()
                page.locator('#mobileInstallHelp button').tap()
                if app=='print-order-manager':
                    page.fill('[name=name]','Admin')
                    page.fill('[name=password]','testpassword')
                    page.locator('#pm-login button.primary').tap()
                else:
                    result=context.request.post(origin+'/api/login',data={'name':'Admin','password':'testpassword'},
                                                headers={'X-Dispatch':'1','X-Dispatch-Application':app})
                    assert result.ok
                    page.reload()
                dock=page.locator('#mobileAppDock')
                expect(dock).to_be_visible()
                def tap(name):
                    dock.get_by_role('button',name=name,exact=True).tap(timeout=4000)
                if app=='office':
                    page.wait_for_function("document.querySelector('#officeStatusBar').getBoundingClientRect().bottom<=document.querySelector('#mobileAppDock').getBoundingClientRect().top+1")
                    tap('Menu')
                    page.locator('#officeNav [data-office-section=staff]').tap(timeout=4000)
                    expect(page.locator('#officeNav')).to_be_hidden()
                    expect(page.locator('#officeBreadcrumb')).to_contain_text('Staff')
                    tap('Home')
                    expect(page.locator('#officeBreadcrumb')).to_be_hidden()
                elif app=='pos':
                    sale=page.locator('#phoneSale')
                    expect(sale).to_be_visible()
                    for n in '1000':sale.locator('.phoneDigits').get_by_role('button',name=n,exact=True).tap()
                    expect(sale.locator('output')).to_have_text('$10.00')
                    sale.locator('[data-plus]').tap()
                    expect(page.locator('#deskKeypadValue')).to_have_value('10.00')
                    expect(page.locator('#deskKeypadValue')).to_have_attribute('inputmode','none')
                    page.locator('.deskKeypadApply').tap()
                    expect(sale.locator('.phoneCart')).to_contain_text('$10.00')
                    expect(sale.locator('output')).to_have_text('$0.00')
                    sale.locator('[data-tab=groups]').tap()
                    sale.locator('.phoneTiles button').filter(has_text='Reading').tap()
                    expect(sale.locator('.phoneTiles button')).to_have_count(1)
                    sale.locator('.phoneTiles button').tap()
                    expect(sale.locator('.phoneCart')).to_contain_text('$12.50')
                    sale.locator('.phoneCart').tap()
                    expect(page.locator('#posCart')).to_contain_text('Clothing')
                    expect(page.locator('#posCart')).to_contain_text('Book')
                    expect(page.locator('#posPayNow')).to_be_visible()
                    tap('More')
                    expect(page.locator('#signOut')).to_be_visible()
                    tap('Products')
                    sale.locator('input').fill('book')
                    expect(sale.locator('.phoneTiles button')).to_have_count(1)
                    tap('Checkout')
                    expect(sale.locator('.phoneCart')).to_contain_text('$12.50')
                else:
                    expect(page.locator('.pb-grid')).to_contain_text('Volunteer')
                    for i,label in enumerate(['New','Printing','Ready']):
                        tap(label)
                        expect(page.locator(f'.pb-lane[data-stage="{i}"]')).to_be_in_viewport()
                    tap('Board')
                    page.locator('[data-history]').tap()
                    expect(page.locator('.pb-lane[data-stage="3"]')).to_be_visible()
                for width in [320,390,768,1440]:
                    page.set_viewport_size({'width':width,'height':860})
                    if width>900:
                        expect(dock).not_to_be_visible()
                        if app=='office':expect(page.locator('#officeNav')).to_be_visible()
                    else:
                        expect(dock).to_be_visible()
                        assert page.evaluate('document.documentElement.scrollWidth')<=width+1,(app,width,page.evaluate('document.documentElement.scrollWidth'))
                assert not errors,errors
                context.set_offline(True)
                page.reload()
                expect(page.get_by_role('heading',name='Unable to connect')).to_be_visible()
                context.set_offline(False)
                page.get_by_role('link',name='Try again').click()
                expect(page.locator('#printBoard' if app=='print-order-manager' else '#posRoot')).to_be_visible()
                print('PASS',app,flush=True)
                context.close()
            browser.close()
    finally:
        fixture.close()


if __name__=='__main__':run()
