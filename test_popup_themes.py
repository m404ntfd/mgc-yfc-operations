"""Check rendered popup footers using sample data and the actual desktop exit prompt."""
import os
from playwright.sync_api import sync_playwright
from desktop_exit import OPS_EXIT_SCRIPT
from test_theme_contrast import AUDIT
from test_ui_helpers import password_login_page
from test_update_coordination import CoordinatorFixture

CHECK = """([theme,mode])=>{
 document.body.dataset.retailTheme=theme;
 document.documentElement.dataset.theme=mode;
 const issues=[], checked=[];
 const audit= """+AUDIT+""";
 for(const row of [...document.querySelectorAll('dialog .actions')]){
   const dlg=row.closest('dialog');
   const key=dlg.id||dlg.className||row.textContent.trim().slice(0,18);
   const exit=key==='opsExitDialog';
   if(exit) window.showStoreOpsExit();
   else { if(dlg.open)continue; dlg.showModal() }
   try{
     const buttons=[...row.querySelectorAll(':scope > button')].filter(b=>b.checkVisibility()&&b.getClientRects().length);
     if(!buttons.length)continue;
     checked.push(key);
     row.scrollIntoView({block:'nearest',behavior:'instant'});
     const rect=row.getBoundingClientRect(),s=getComputedStyle(row);
     if(exit||theme.startsWith('glass-')){
       if(new Set([s.paddingTop,s.paddingBottom,s.paddingLeft,s.paddingRight]).size>1||parseFloat(s.paddingLeft)<8)issues.push([key,'padding',s.padding]);
     }
     for(const b of buttons){
       const r=b.getBoundingClientRect();
       if(r.left<rect.left-1||r.right>rect.right+1||r.left<0||r.right>innerWidth+1||b.scrollWidth>b.clientWidth+1)issues.push([key,'overflow',b.id]);
       if(exit && !b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))issues.push([key,'covered',b.id]);
     }
     if(exit){
       if(buttons.length!==2 || document.activeElement.id!=='opsExitCancel')issues.push([key,'focus or missing action']);
       const a=buttons[0].getBoundingClientRect(),z=buttons[1].getBoundingClientRect();
       if(Math.abs((a.top-rect.top)-(rect.bottom-z.bottom))>1||Math.abs((a.left-rect.left)-(rect.right-z.right))>1)issues.push([key,'off center']);
     }
     const bad=audit(row);
     if(bad.length)issues.push([key,'contrast',bad[0].text,bad[0].ratio]);
   }finally{dlg.close()}
 }
 return {checked,issues};
}"""
def run():
    f=CoordinatorFixture()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            failures={}
            for app in ['pos','office','']:
                page=browser.new_page(viewport={'width':1366,'height':768},reduced_motion='reduce')
                page.goto(f'http://127.0.0.1:{f.port}/'+app)
                password_login_page(page).locator('#login [name=name]').fill('Admin')
                page.locator('#login [name=password]').fill('testpassword')
                page.locator('#login button').click()
                if app:
                    page.locator('#officeTiles' if app=='office' else '#posPanel').wait_for()
                    retail_themes=page.evaluate('Object.keys(retailThemeNames)')
                    themes=retail_themes
                else:
                    page.locator('#sectionChooser').wait_for()
                    page.evaluate("document.querySelector('#sectionChooser').close();storeSection('print')")
                    page.locator('#profileWelcomeSkip').click()
                    page.evaluate(OPS_EXIT_SCRIPT)
                    themes=['default',*retail_themes]
                seen=set()
                for width,height in [(1366,768),(390,844),(320,640)]:
                    page.set_viewport_size(dict(width=width,height=height))
                    for theme in themes:
                        for mode in ['light','dark']:
                            result=page.evaluate(CHECK,[theme,mode])
                            seen.update(result['checked'])
                            for issue in result['issues']:
                                failures.setdefault(str(issue),(app,width,theme,mode))
                            if not app:
                                assert 'opsExitDialog' in result['checked']
                assert seen,app
                print(app or 'ops',sorted(seen),flush=True)
                if not app:
                    page.evaluate('window.showStoreOpsExit()')
                    page.locator('#opsExitCancel').click(timeout=3000)
                    assert not page.locator('#opsExitDialog').is_visible()
                page.close()
            browser.close()
            assert not failures, failures
    finally:
        f.close()

if __name__=='__main__':
    run()
