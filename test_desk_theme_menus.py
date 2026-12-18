"""Exercise DESK menu hit targets against an isolated sample register."""
import os
from playwright.sync_api import sync_playwright
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import password_login_page
from test_theme_contrast import AUDIT

HITS = """root => [...root.querySelectorAll('button:not(:disabled),summary')]
.filter(b=>b.getClientRects().length && b.checkVisibility()).flatMap(b=>{
 const r=b.getBoundingClientRect(), top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
 if (b.contains(top) && r.top>=-1 && r.bottom<=innerHeight+1 && r.left>=-1 && r.right<=innerWidth+1 &&
     [r.left+7,r.right-7].every(x=>[r.top+7,r.bottom-7].every(y=>b.contains(document.elementFromPoint(x,y))))) return [];
 return [[b.id||b.textContent.trim().slice(0,24),top?.id||top?.className||top?.tagName,Math.round(r.x),Math.round(r.y)]];
})"""

def run():
    f=CoordinatorFixture()
    try:
        assert f.call('pos/catalog-options-save',dict(request='d'*32,revision=0,categories=['Books'],printing=[],taxes=[]))[0]==200
        assert f.call('pos/product',dict(request='e'*32,name='Sample book',price=599,category='Books',taxable=True))[0]==200
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            page=browser.new_page(viewport={'width':1366,'height':768},reduced_motion='reduce')
            page.goto(f'http://127.0.0.1:{f.port}/pos')
            password_login_page(page).locator('#login [name=name]').fill('Admin')
            page.locator('#login [name=password]').fill('testpassword')
            page.locator('#login button').click()
            page.locator('#posPanel').wait_for()
            page.locator('#deskSettings summary').wait_for()
            page.locator('#posCatalog button').first.wait_for()
            page.evaluate("""()=>{
                const products=posOverview.products.map(p=>p.id);
                retailLayout={columns:3,groups:['#ecffff','#183451','#888888'].map((color,i)=>({name:'Group '+i,color,products}))};
                retailScreen=0;retailRenderDesk();
            }""")
            failures=[]
            for width,height in [(1366,768),(1024,768),(1920,1080)]:
                page.set_viewport_size(dict(width=width,height=height))
                for theme in page.evaluate('Object.keys(retailThemeNames)'):
                    for mode in ['light','dark']:
                        page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode])
                        page.wait_for_timeout(80)
                        page.evaluate('(i)=>{retailScreen=i;retailRenderDesk()}',{1366:0,1024:1,1920:2}[width])
                        for target in ['#posCategories','#posCatalog']:
                            assert page.locator(target+' button').count()
                            assert page.locator(target).evaluate("""e=>[...e.querySelectorAll('button,button *')].every(b=>getComputedStyle(b).textShadow==='none')""")
                            contrast=page.evaluate(AUDIT,target)
                            if contrast:
                                failures.append((width,theme,mode,target,contrast[:1]))
                        for trigger,menu in [('#deskSettings summary','.deskSettingsMenu'),('#deskCreditToggle','#deskCreditChoices'),('#thriftTools','#deskThriftChoices')]:
                            page.locator(trigger).click(timeout=2500)
                            page.locator(menu).wait_for(timeout=2500)
                            hits=page.locator(menu).evaluate(HITS)
                            if trigger.startswith('#deskSettings'):
                                hits+=page.locator('.headerRight').evaluate(HITS)
                            issues=page.evaluate(AUDIT,menu)
                            if hits or issues:
                                failures.append((width,theme,mode,trigger,hits[:3],issues[:1]))
                            if menu=='.deskSettingsMenu':
                                page.locator('#retailAppearance').click(timeout=3000)
                                page.locator('#retailThemeForm').wait_for(timeout=3500)
                                page.locator('dialog:has(#retailThemeForm) .flowClose').click(timeout=3000)
                            else:
                                page.keyboard.press('Escape')
                            page.locator(menu).wait_for(state='hidden',timeout=2500)
            browser.close()
            assert not failures,(len(failures),failures[:3])
            print('PASS DESK menu targets and contrast across 10 themes, two modes and three sizes')
    finally:
        f.close()

if __name__=='__main__':
    run()
