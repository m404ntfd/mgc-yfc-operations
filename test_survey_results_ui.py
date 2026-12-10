"""OFFICE survey navigation and review on isolated fictional records."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import server
from test_survey_results import SurveyResultTests
from test_ui_helpers import office_setting


out=Path('output/preview/survey-results');out.mkdir(parents=True,exist_ok=True)
test=SurveyResultTests();test.setUp()
try:
    test.seed('first');test.seed('second',customer='Avery Sample',service='Delivery')
    test.seed('pending',answered=False)
    origin=f'http://127.0.0.1:{test.f.port}'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
        context=browser.new_context(viewport={'width':1920,'height':1080})
        context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
        context.request.post(origin+'/api/login',data={'name':'Admin','password':'testpassword'},headers={'X-Dispatch':'1','X-Dispatch-Application':'office'})
        page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(origin+'/office');office_setting(page,'customer-surveys').click()
        expect(page.locator('#officeBreadcrumb')).to_contain_text('Reports')
        expect(page.locator('#officeBreadcrumb')).to_contain_text('Customer feedback')
        page.locator('#surveyResultStart').fill('2026-12-10');page.locator('#surveyResultEnd').fill('2026-12-10')
        page.locator('#surveyResultRun').click()
        expect(page.locator('#surveyResultCount')).to_have_text('1–2 of 2 responses')
        expect(page.locator('[data-survey-view]')).to_have_count(2)
        expect(page.locator('#surveyResultTable')).to_contain_text('Jordan Sample')
        assert not page.evaluate('unfinished()'),'Read-only filters must not trigger Save/Discard'
        for theme,mode in [('classic-gray','light'),('midnight','dark')]:
            page.evaluate('([theme,mode])=>{document.body.dataset.retailTheme=theme;document.documentElement.dataset.theme=mode}',[theme,mode])
            panel=page.locator('#officeSurveyResults');panel.scroll_into_view_if_needed()
            assert panel.evaluate('(el)=>el.scrollWidth<=el.clientWidth')
            panel.screenshot(path=str(out/f'Survey-Results-{mode}.png'))
            page.locator('[data-survey-view=first]').click()
            dialog=page.locator('.surveyResponseDialog');expect(dialog).to_be_visible()
            expect(dialog).to_contain_text('123 Example Street')
            expect(dialog).to_contain_text('Casey Driver, Taylor Driver')
            expect(dialog).to_contain_text('Friendly team. Thank you!')
            expect(dialog).to_contain_text('followup@example.test')
            expect(dialog).to_contain_text('Accepted by Gmail')
            assert 'private-token' not in dialog.inner_text()
            dialog.screenshot(path=str(out/f'Survey-Detail-{mode}.png'))
            dialog.locator('.surveyResponseBody').evaluate('(el)=>el.scrollTop=el.scrollHeight')
            dialog.screenshot(path=str(out/f'Survey-Answers-{mode}.png'))
            dialog.get_by_role('button',name='Close survey').click();expect(dialog).to_have_count(0)
        page.locator('#surveyResultType').select_option('Delivery');page.locator('#surveyResultRun').click()
        expect(page.locator('[data-survey-view]')).to_have_count(1)
        expect(page.locator('#surveyResultTable')).to_contain_text('Avery Sample')
        page.locator('#surveyResultSearch').fill('Jordan');page.locator('#surveyResultSearch').press('Enter')
        expect(page.locator('#surveyResultCount')).to_have_text('0 responses')
        expect(page.locator('.surveyResultEmpty')).to_be_visible()
        page.locator('#surveyResultType').select_option('');page.locator('#surveyResultRun').click()
        expect(page.locator('#surveyResultCount')).to_have_text('1–1 of 1 responses')
        # A late response must not reopen private details after leaving the page.
        held=[]
        page.route('**/api/customer-surveys/responses/first',lambda route:held.append(route))
        page.locator('[data-survey-view=first]').click()
        page.wait_for_timeout(100);assert held
        page.locator('#officeNav [data-office-section=home]').click()
        held[0].fulfill(json=test.detail('first')[1]);page.wait_for_timeout(100)
        expect(page.locator('.surveyResponseDialog')).to_have_count(0)
        page.unroute('**/api/customer-surveys/responses/first')
        # The existing settings search also finds the new response viewer.
        page.locator('#officeSearchInput').fill('customer surveys')
        page.locator('#officeSearchResults [data-office-action=customer-surveys]').click()
        expect(page.locator('#surveyResultCount')).to_have_text('1–1 of 1 responses')
        page.set_viewport_size({'width':390,'height':844})
        panel=page.locator('#officeSurveyResults');panel.scroll_into_view_if_needed()
        assert panel.evaluate('(el)=>el.scrollWidth<=el.clientWidth')
        panel.screenshot(path=str(out/'Survey-Results-Mobile.png'))
        page.locator('[data-survey-view=first]').click();dialog=page.locator('.surveyResponseDialog')
        expect(dialog).to_be_visible();assert dialog.evaluate('(el)=>el.scrollWidth<=el.clientWidth')
        dialog.screenshot(path=str(out/'Survey-Detail-Mobile.png'))
        page.keyboard.press('Escape');expect(dialog).to_have_count(0)
        # Customer-supplied strings remain text, including in detailed answers.
        with server.connect() as c:
            row=c.execute("SELECT response FROM appointment_surveys WHERE id='first'").fetchone()
            answers=json.loads(row['response']);answers['comments']='<img src=x onerror="window.surveyInjected=true">'
            c.execute("UPDATE appointment_surveys SET response=? WHERE id='first'",(json.dumps(answers),))
        page.locator('[data-survey-view=first]').click()
        expect(page.locator('.surveyResponseDialog')).to_contain_text('<img src=x')
        expect(page.locator('.surveyResponseDialog img')).to_have_count(0)
        assert not page.evaluate('!!window.surveyInjected')
        # Sign-out clears all private results, including an open response.
        page.evaluate("()=>api('logout',{}).then(()=>boot())")
        expect(page.locator('.surveyResponseDialog')).to_have_count(0)
        expect(page.locator('#surveyResultTable')).to_be_empty()
        # A sales report viewer has aggregate access, not detailed survey access.
        test.f.call('admin/permissions',dict(name='Employee',admin=False,grants={'view_pos_sales':True},can_create=False,see_requests=False))
        limited=browser.new_context(viewport={'width':1440,'height':1000})
        limited.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
        limited.request.post(origin+'/api/login',data={'name':'Employee','password':'testpassword'},headers={'X-Dispatch':'1','X-Dispatch-Application':'office'})
        restricted=limited.new_page();restricted.goto(origin+'/office');restricted.locator('#officeSettingsSearch').wait_for(state='visible')
        restricted.locator('#officeSearchInput').fill('customer surveys')
        expect(restricted.locator('#officeSearchResults [data-office-action=customer-surveys]')).to_have_count(0)
        assert limited.request.get(origin+'/api/customer-surveys/responses/first',headers={'X-Dispatch':'1','X-Dispatch-Application':'office'}).status==403
        # Survey-only staff can enter OFFICE while clocked out and read results.
        test.f.call('admin/permissions',dict(name='Employee',admin=False,grants={'view_customer_surveys':True},can_create=False,see_requests=False))
        restricted.reload();office_setting(restricted,'customer-surveys').click()
        restricted.locator('#surveyResultStart').fill('2026-12-10');restricted.locator('#surveyResultEnd').fill('2026-12-10')
        restricted.locator('#surveyResultRun').click();expect(restricted.locator('[data-survey-view]')).to_have_count(2)
        restricted.locator('[data-survey-view=second]').click();expect(restricted.locator('.surveyResponseDialog')).to_contain_text('Avery Sample')
        assert not errors,errors
        browser.close()
    print('PASS OFFICE survey results, date/service/search filters, response details, themes, mobile, permission isolation, late responses and sign-out cleanup')
finally:test.doCleanups()
