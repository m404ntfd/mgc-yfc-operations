"""Touch and keyboard tag selection with isolated receipts and theme previews."""
import json
import os
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from test_ui_helpers import office_setting, password_login_page
from test_update_coordination import CoordinatorFixture
from test_theme_contrast import AUDIT
import server

f=CoordinatorFixture()
out=Path(os.environ.get('TEST_ARTIFACTS','output/preview/product-color-tags'))
out.mkdir(parents=True,exist_ok=True)

def post(path,**data):
    status,result=f.call('pos/'+path,dict(data,request=uuid.uuid4().hex))
    assert status==200,(path,result)
    return result

def saved_carts():
    with server.connect() as c:return [tuple(r) for r in c.execute('SELECT * FROM pos_carts ORDER BY rowid')]

try:
    post('settings',store='Thrift Mart · SAMPLE',tax_bps=700,confirmed=True)
    tags=[dict(name=name,color=color,bps=rate,days=list(range(7)),categories=[],**{'from':'','to':''})
          for name,color,rate in [('Blue','#2475c7',5000),('Green','#1d854b',2500),('Yellow','#f6d84a',0),('Pink','#ed93bb',5000),('Orange','#dc752b',2500),('White','#ffffff',0)]]
    settings=f.call('pos/thrift-config')[1]['settings']
    post('thrift-settings',**dict(settings,tags=tags))
    opened=post('product-save',name='Clothing · Open price',category='Retail',price=100,taxable=True,rules={'open_priced':True})['ids'][0]
    fixed=post('product-save',name='Fixed-price tagged item',category='Retail',price=2500,taxable=True,rules={'use_color_tags':True})['ids'][0]
    weighted=post('product-save',name='Weighed tagged item',category='Retail',price=200,taxable=True,rules={'use_color_tags':True,'sold_by_weight':True})['ids'][0]
    plain=post('product-save',name='Regular open-price item',category='Retail',price=100,taxable=True,rules={'open_priced':True})['ids'][0]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
        ctx=browser.new_context(viewport={'width':1920,'height':1080},device_scale_factor=1,has_touch=True,reduced_motion='reduce')
        errors=[]
        origin=f'http://127.0.0.1:{f.port}'
        office=ctx.new_page();office.on('pageerror',lambda e:errors.append(str(e)))
        office.goto(origin+'/office')
        password_login_page(office).locator('#login [name=name]').fill('Admin')
        office.locator('#login [name=password]').fill('testpassword');office.locator('#login button').click()
        office_setting(office,'product-tools').click()
        office.locator('#flowProductChoice').select_option(opened)
        toggle=office.get_by_label('Use color-tag pricing',exact=True)
        expect(toggle).not_to_be_checked();toggle.check()
        office.locator('#flowProductForm button.primary').click()
        expect(office.locator('#flowProductStatus')).to_contain_text('Product saved')
        expect(toggle).to_be_checked()
        office.screenshot(path=str(out/'OFFICE-Item-Color-Tags.png'))
        def fresh():
            page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(origin+'/pos');expect(page.locator('#posCatalog')).to_be_visible()
            page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'")
            return page
        page=fresh()
        def product(ident):return page.locator('[data-pos-product="'+ident+'"]')
        def settled():page.wait_for_function('()=>!posBusy&&!posPending&&!writeCount')
        def line():return page.evaluate('posCurrent.lines.at(-1)')
        before=saved_carts()
        product(opened).tap()
        pad=page.locator('.deskAmountPad');expect(pad).to_be_visible()
        expect(pad.locator('[data-color-tag]')).to_have_count(7)
        expect(pad.locator('[data-color-tag=""]')).to_have_attribute('aria-pressed','true')
        assert pad.locator('.productTagPicker').bounding_box()['y'] < pad.locator('#deskKeypadValue').bounding_box()['y']
        pad.locator('[data-color-tag=Blue]').tap()
        expect(pad.locator('#deskKeypadValue')).to_be_focused()
        for key in '1000':pad.locator('[data-key="'+key+'"]').first.tap()
        expect(pad.locator('#deskKeypadValue')).to_have_value('10.00')
        expect(pad.locator('[data-color-tag=Blue]')).to_have_attribute('aria-pressed','true')
        def assert_colors():
            for tag in tags:
                rgb=tuple(int(tag['color'][i:i+2],16) for i in (1,3,5))
                button=pad.locator('[data-color-tag="'+tag['name']+'"]')
                actual=button.evaluate('(b)=>getComputedStyle(b).backgroundColor')
                assert actual=='rgb(%s, %s, %s)'%rgb,(tag['name'],actual,page.locator('body').get_attribute('data-retail-theme'))
                colors=button.evaluate('(b)=>[getComputedStyle(b).backgroundColor,getComputedStyle(b).color]')
                assert colors[0]!=colors[1],colors
        assert_colors()
        # The controls must fit at the owner's 1920x1080, 100% display settings.
        assert pad.evaluate('(d)=>d.scrollHeight<=d.clientHeight+2'),pad.evaluate('(d)=>({height:d.clientHeight,scroll:d.scrollHeight})')
        page.screenshot(path=str(out/'DESK-Color-Tag-Keypad-Light.png'))
        page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'")
        assert_colors()
        assert pad.locator('.productTagPicker').evaluate('(p)=>getComputedStyle(p).backgroundColor')==pad.evaluate('(p)=>getComputedStyle(p).backgroundColor')
        page.screenshot(path=str(out/'DESK-Color-Tag-Keypad-Dark.png'))
        for theme in ['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red','glass-blue','glass-teal','glass-violet','glass-rose','glass-graphite']:
            for mode in ['light','dark']:
                page.evaluate('([theme,mode])=>{document.body.dataset.retailTheme=theme;document.documentElement.dataset.theme=mode}',[theme,mode])
                assert_colors()
                issues=page.evaluate(AUDIT,'.deskAmountPad .productTagPicker')
                assert not issues,(theme,mode,issues)
        page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'")
        pad.locator('.deskKeypadApply').tap();expect(pad).to_have_count(0)
        expect(page.locator('#flowChoices')).to_have_count(0)
        expect(page.locator('#posCart')).to_contain_text('$5.35');settled()
        assert (line()['tag']['name'],line()['tag']['discount'],line()['tax'])==('Blue',500,35)
        assert len(saved_carts())==len(before)+1
        # Canceling after selecting a tag and entering a price cannot change the saved sale.
        saved=saved_carts();product(opened).tap()
        page.locator('.deskAmountPad [data-color-tag=Green]').tap()
        page.locator('#deskKeypadValue').fill('25.00');page.locator('.deskKeypadCancel').tap()
        expect(page.locator('[data-product-cancel-ok]')).to_be_visible()
        assert saved_carts()==saved
        page.locator('[data-product-cancel-ok]').tap()
        # Keyboard submission, no tag, and a product without the option retain normal prices.
        product(opened).click();page.locator('#deskKeypadValue').press_sequentially('1000')
        page.locator('#deskKeypadValue').press('Enter');settled()
        expect(page.locator('#flowChoices')).to_have_count(0)
        assert line()['subtotal']==1000 and 'tag' not in line()
        product(plain).tap();expect(page.locator('.deskAmountPad .productTagPicker')).to_have_count(0)
        page.locator('#deskKeypadValue').fill('2.00');page.locator('.deskKeypadApply').tap();settled()
        assert line()['subtotal']==200 and 'tag' not in line()
        # Fixed-price and weighed products choose a tag without making their price editable.
        product(fixed).tap();expect(page.locator('#flowOpenPrice')).to_have_count(0)
        page.locator('#flowChoices [data-color-tag=Blue]').tap();page.locator('#flowChoices button.primary').tap();settled()
        assert line()['subtotal']==1250 and line()['tax']==88
        product(weighted).tap();page.locator('#storeWeight [data-color-tag=Green]').tap()
        page.locator('#storeWeight [name=weight]').fill('2.5');page.locator('#storeWeight button.primary').tap();settled()
        assert line()['subtotal']==375 and line()['tax']==26
        page.screenshot(path=str(out/'DESK-Tagged-Receipt.png'))
        # A changed discount must not be applied silently after a cashier chose an old rate.
        saved=saved_carts();product(opened).tap();page.locator('.deskAmountPad [data-color-tag=Blue]').tap()
        current=f.call('pos/thrift-config')[1]['settings'];current['tags'][0]['bps']=2500;post('thrift-settings',**current)
        page.locator('#deskKeypadValue').fill('10.00');page.locator('.deskKeypadApply').tap()
        expect(page.locator('dialog[open] .flowError')).to_contain_text('changed')
        assert saved_carts()==saved
        page.locator('.flowProductCancel').tap();page.locator('[data-product-cancel-ok]').tap()
        # The selector remains usable on a narrow touch display.
        mobile=fresh();mobile.set_viewport_size({'width':390,'height':844})
        mobile.locator('#phoneSale [data-tab=products]').tap()
        mobile.locator('#phoneSale .phoneTiles button').filter(has_text='Clothing').tap()
        expect(mobile.locator('.deskAmountPad')).to_be_visible()
        assert mobile.locator('.deskAmountPad').evaluate('(d)=>d.scrollWidth<=d.clientWidth+2')
        mobile.locator('.deskAmountPad [data-color-tag=Green]').tap()
        mobile.locator('#deskKeypadValue').fill('8.00');mobile.locator('.deskKeypadApply').tap()
        expect(mobile.locator('#posCart')).to_contain_text('$6.42')
        assert not errors,errors
        browser.close()
    print('PASS OFFICE product opt-in; theme-aware touch color squares; atomic price/tag add; fixed and weighed items; keyboard entry; cancel preservation; stale prices; mobile layout')
finally:f.close()
