"""Isolated request controls and public-calendar walkthrough, with no live submissions."""
import datetime as dt
import functools
import json
import os
import threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import server
from test_update_coordination import CoordinatorFixture
from test_theme_contrast import AUDIT


def run():
    f=CoordinatorFixture();web=None;errors=[]
    out=Path('output/preview/online-blockouts');out.mkdir(parents=True,exist_ok=True)
    today=server.online_requests_today();year=int(today[:4])+(today[5:]>'12-24')
    first=f'{year}-12-24';last=f'{year}-12-25';other=f'{year}-12-26'
    origin=f'http://127.0.0.1:{f.port}'
    try:
        f.call('account/landing',dict(home_section='dispatch'))
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
            context=browser.new_context(viewport={'width':1440,'height':1080})
            context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
            assert context.request.post(origin+'/api/login',data={'name':'Admin','password':'testpassword'},headers={'X-Dispatch':'1'}).status==200
            page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.add_locator_handler(page.locator('#sectionChooser'),lambda locator:page.locator('#sectionChooserForm button').click())
            page.goto(origin);page.locator('[data-online-blockouts]').click()
            modal=page.locator('#onlineBlockoutDialog');expect(modal).to_be_visible()
            expect(page.locator('#onlineBlockoutStatus')).to_have_text('')
            page.locator('#onlineBlockoutStart').fill(first);page.locator('#onlineBlockoutEnd').fill(last)
            page.locator('[data-blockout-add]').click();expect(page.locator('#onlineBlockoutList .onlineBlockoutRow')).to_have_count(2)
            expect(page.locator('#onlineBlockoutStatus')).to_have_text('Pickup dates blocked.')
            for theme in ('light','dark'):
                page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
                modal.screenshot(path=str(out/f'STORE-OPS-Blocked-Dates-{theme}.png'))
                issues=[x for x in page.evaluate(AUDIT) if 'December 24' in x['text'] or 'December 25' in x['text']]
                assert not issues,issues
            page.set_viewport_size({'width':390,'height':844})
            assert modal.evaluate('(el)=>el.scrollWidth<=el.clientWidth')
            modal.screenshot(path=str(out/'STORE-OPS-Blocked-Dates-Mobile.png'))
            page.locator('[data-blockout-close]').first.click();expect(modal).not_to_be_visible()
            expect(page.locator('#pendingOverview')).to_contain_text('2 upcoming pickup dates are blocked')
            # A second operator changing the availability cannot overwrite stale edits.
            page.locator('[data-online-blockouts]').click();expect(page.locator('#onlineBlockoutStatus')).to_have_text('')
            status=f.call('online-requests')[1]
            assert f.call('online-requests',dict(hours=8,revision=status['revision']))[0]==200
            page.locator(f'[data-blockout-remove="{first}"]').click()
            expect(page.locator('#onlineBlockoutError')).to_contain_text('availability changed')
            expect(page.locator('#onlineBlockoutList .onlineBlockoutRow')).to_have_count(2)
            page.locator(f'[data-blockout-remove="{first}"]').click();expect(page.locator('#onlineBlockoutList .onlineBlockoutRow')).to_have_count(1)
            status=f.call('online-requests')[1]
            f.call('online-requests',dict(resume=True,revision=status['revision']))
            status=f.call('online-requests')[1]
            f.call('online-requests/blockouts',dict(action='add',start=first,end=last,revision=status['revision']))
            context.close()
            # Users without approval access have no control, and cannot call its API.
            with server.connect() as c:
                c.execute('INSERT OR REPLACE INTO user_grants VALUES(?,?)',('Employee',json.dumps({'view_schedule':True,'view_requests':True,'use_ops_without_clocking_in':True})))
                c.execute('UPDATE permissions SET can_create=0,see_requests=1 WHERE name=?',('Employee',))
            limited=browser.new_context();limited.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
            assert limited.request.post(origin+'/api/login',data={'name':'Employee','password':'testpassword'},headers={'X-Dispatch':'1'}).status==200
            readonly=limited.new_page();readonly.add_locator_handler(readonly.locator('#sectionChooser'),lambda locator:readonly.locator('#sectionChooserForm button').click());readonly.goto(origin)
            expect(readonly.locator('#app')).to_be_visible();expect(readonly.locator('[data-online-blockouts]')).to_have_count(0)
            assert limited.request.post(origin+'/api/online-requests/blockouts',data={'action':'remove','date':first,'revision':f.call('online-requests')[1]['revision']},headers={'X-Dispatch':'1'}).status==403
            limited.close()
            root=os.environ.get('ONLINE_REQUEST_WEBSITE_ROOT')
            if root:
                folder=Path(root)/'site/.sites-checkout/web'
                class Quiet(SimpleHTTPRequestHandler):
                    def log_message(self,*args):pass
                web=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(folder)))
                threading.Thread(target=web.serve_forever,daemon=True).start();site=f'http://127.0.0.1:{web.server_port}'
                for mobile in (False,True):
                    ctx=browser.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 1050},is_mobile=mobile,has_touch=mobile)
                    mode={'offline':False,'race':False};submitted=[]
                    def route_request(route):
                        url=route.request.url
                        if url.endswith('/api/online-requests'):
                            if mode['offline']:route.fulfill(status=503,json={'message':'Unavailable'})
                            else:route.fulfill(json=f.call('online-requests')[1],headers={'Access-Control-Allow-Origin':'*'})
                        elif url.endswith('/api/pickup-request'):
                            submitted.append(route.request.post_data_json)
                            if mode['race']:
                                status=f.call('online-requests')[1]
                                status=f.call('online-requests/blockouts',dict(action='add',start=other,revision=status['revision']))[1]
                                route.fulfill(status=409,json={'code':'online_request_date_blocked','availability':status,'message':'This date is now unavailable. Choose another date.'})
                            else:route.fulfill(json={'reference':'isolated-test-only'})
                        elif url.startswith(site+'/'):route.continue_()
                        else:route.abort()
                    ctx.route('**/*',route_request)
                    tab=ctx.new_page();tab.on('pageerror',lambda e:errors.append(str(e)));tab.goto(site+'/pickup-preview.html')
                    tab.locator('[name=zip]').fill('39507');tab.locator('[data-next]:visible').click()
                    tab.locator('[name=pickupType]').select_option(label='Home donation');tab.locator('[name=access]').select_option(label='Garage or carport');tab.locator('[name=category]').first.check();tab.locator('[data-next]:visible').click()
                    expect(tab.locator('#pickup-availability-status')).to_contain_text('Unavailable pickup dates')
                    for _ in range(13):
                        if tab.locator(f'[data-date="{first}"]').count():break
                        tab.locator('#next-month').click()
                    expect(tab.locator(f'[data-date="{first}"]')).to_be_disabled();expect(tab.locator(f'[data-date="{last}"]')).to_be_disabled()
                    expect(tab.locator(f'[data-date="{other}"]')).to_be_enabled()
                    tab.locator('[data-step="2"]').screenshot(path=str(out/f'Pickup-Calendar-{"Mobile" if mobile else "Desktop"}.png'))
                    tab.locator(f'[data-date="{other}"]').click();tab.locator('[data-next]:visible').click()
                    for name,value in dict(customer='Test Donor',phone='2285550100',email='test@example.com',street='123 Example Street',city='Gulfport').items():tab.locator('[name='+name+']').fill(value)
                    tab.locator('[data-next]:visible').click();tab.locator('[name=consent]').check();mode['race']=True
                    tab.locator('[type=submit]').click();expect(tab.locator('[data-step="2"]')).to_be_visible()
                    expect(tab.locator(f'[data-date="{other}"]')).to_be_disabled();expect(tab.locator('[name=customer]')).to_have_value('Test Donor')
                    tab.locator('#flexible').check();tab.locator('[data-next]:visible').click();tab.locator('[data-next]:visible').click();mode['race']=False
                    tab.locator('[type=submit]').click();expect(tab.locator('[data-step="5"]')).to_be_visible();assert submitted[-1]['dates']==[]
                    # Reopen a blocked day for the next visit, and restore the fixture for mobile.
                    status=f.call('online-requests')[1]
                    f.call('online-requests/blockouts',dict(action='remove',date=other,revision=status['revision']))
                    ctx.close()
            assert not errors,errors
            browser.close()
    finally:
        if web:web.shutdown();web.server_close()
        f.close()
    print('PASS block-out dates, range/removal, permissions, stale edits, light/dark/mobile and optional website calendar integration')


if __name__=='__main__':run()
