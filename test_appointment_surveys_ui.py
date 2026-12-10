"""Exercise staged website assets against an isolated Operations database.
Set SURVEY_STAGE to override the shipped website fixture. All production URLs are intercepted;
email delivery is mocked and no real customer data is used.
"""
import json
import os
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
import server
from test_appointment_surveys import AppointmentSurveyTests
from test_ui_helpers import office_setting

stage=Path(os.environ.get('SURVEY_STAGE',Path(__file__).resolve().parent/'test_fixtures'/'appointment-survey'))
out=Path('output/preview/appointment-surveys');out.mkdir(parents=True,exist_ok=True)
store_url='https://thriftmart.coastyfc.com/'
review_url='https://search.google.com/local/writereview?placeid=ChIJOQee1d4XnIgRY9YQxuWJB80'

def check_thank_you(page):
    expect(page.locator('#success')).to_be_visible()
    expect(page.locator('#surveyForm')).to_be_hidden()
    expect(page.locator('.hero')).to_be_hidden()
    for selector,url in [('#returnToStore',store_url),('#leaveGoogleReview',review_url)]:
        link=page.locator(selector)
        expect(link).to_be_visible()
        expect(link).to_have_attribute('href',url)
        expect(link).to_have_attribute('referrerpolicy','no-referrer')
        assert link.bounding_box()['height']>=44
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
test=AppointmentSurveyTests();test.setUp()
try:
    invitation=test.invite();token=invitation['token'];origin=f'http://127.0.0.1:{test.f.port}'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
        context=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1)
        def route(request):
            url=request.request.url
            if url.startswith('https://operations.coastyfc.com/api/customer-survey/'):
                response=request.fetch(url=url.replace('https://operations.coastyfc.com',origin))
                request.fulfill(response=response);return
            if url.startswith(server.SURVEY_ORIGIN+'/s/'):
                name=url.split('/s/',1)[1].split('?',1)[0].split('#',1)[0] or 'index.html'
                if name not in ('index.html','survey.css','survey-live.js','thrift-mart-logo.png'):
                    request.abort();return
                file=stage/name
                request.fulfill(path=str(file),content_type={'.html':'text/html','.css':'text/css','.js':'text/javascript','.png':'image/png'}[file.suffix]);return
            request.abort()
        context.route('**/*',route)
        page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(server.SURVEY_LINK_BASE+token)
        expect(page.locator('#surveyForm')).to_be_visible()
        expect(page.locator('#success')).to_be_hidden()
        assert not page.locator('[data-view]').count()
        assert page.locator('body').inner_text().find('customer@example.test')==-1
        assert page.locator('body').inner_text().find('123 Example Lane')==-1
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        for name,value in [('overall','5'),('booking','4'),('arrival','yes'),('courtesy','5'),('care','5'),('recommend','10'),('followup','yes')]:
            page.locator(f'input[name="{name}"][value="{value}"]').check()
        page.locator('#comments').fill('Both drivers were helpful. Thank you!')
        # A lost response after commit must preserve entered answers and permit
        # an idempotent retry without creating another response or either email.
        dropped=[False]
        def lost(request):
            response=request.fetch(url=origin+'/api/customer-survey/submit')
            if not dropped[0]:dropped[0]=True;request.abort()
            else:request.fulfill(response=response)
        context.route('https://operations.coastyfc.com/api/customer-survey/submit',lost)
        page.locator('button[type=submit]').scroll_into_view_if_needed()
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        page.locator('button[type=submit]').click()
        expect(page.locator('#formError')).to_contain_text('Your answers are still here')
        expect(page.locator('#comments')).to_have_value('Both drivers were helpful. Thank you!')
        expect(page.locator('#success')).to_be_hidden()
        page.locator('button[type=submit]').click()
        check_thank_you(page)
        expect(page.locator('#thanksHeading')).to_be_focused()
        page.keyboard.press('Tab');expect(page.locator('#returnToStore')).to_be_focused()
        page.keyboard.press('Tab');expect(page.locator('#leaveGoogleReview')).to_be_focused()
        page.locator('#thanksHeading').focus()
        page.screenshot(path=str(out/'Survey-Thank-You-Mobile.png'),full_page=True)
        page.set_viewport_size({'width':1280,'height':900})
        check_thank_you(page)
        page.screenshot(path=str(out/'Survey-Thank-You-Desktop.png'),full_page=True)
        with server.connect() as c:
            assert c.execute('SELECT count(*) FROM appointment_survey_mail').fetchone()[0]==2
            row=dict(c.execute('SELECT * FROM appointment_surveys').fetchone())
            content=server.survey_email(row)
            (out/'Survey-Email-Actual.html').write_text(content['html'],encoding='utf-8')
        page.reload();expect(page.locator('#thanksHeading')).to_contain_text('already been received')
        check_thank_you(page)
        page.goto(server.SURVEY_LINK_BASE+'z'*22)
        expect(page.locator('#surveyStatus')).to_contain_text('unavailable or has expired')
        expect(page.locator('#surveyForm')).to_be_hidden()
        expect(page.locator('#success')).to_be_hidden()
        # Low ratings receive the exact same two choices: no review gating.
        code,result=test.f.call('save',dict(test.job_data,start='2099-06-02T09:00',end='2099-06-02T10:00'))
        assert code==200,result
        job=next(j for j in test.f.call('state')[1]['jobs'] if j['id']!=test.job_id)
        assert test.f.call('status',dict(id=job['id'],revision=job['revision'],status='Completed'))[0]==200
        with server.connect() as c:
            low_token=c.execute('SELECT token FROM appointment_surveys WHERE job_id=?',(job['id'],)).fetchone()[0]
        page.goto(server.SURVEY_LINK_BASE+low_token)
        expect(page.locator('#surveyForm')).to_be_visible()
        for name,value in [('overall','1'),('booking','1'),('arrival','no'),('courtesy','1'),('care','1'),('recommend','0')]:
            page.locator(f'input[name="{name}"][value="{value}"]').check()
        page.locator('button[type=submit]').click();check_thank_you(page)
        # Check real link navigation without contacting either external site.
        for selector,url in [('#returnToStore',store_url),('#leaveGoogleReview',review_url)]:
            context.route(url,lambda request:request.fulfill(body='Destination reached',content_type='text/plain'))
            page.locator(selector).click();page.wait_for_url(url)
            assert token not in page.url and low_token not in page.url
            page.goto(server.SURVEY_LINK_BASE+low_token);check_thank_you(page)
        assert not errors,errors
        context.close()
        office=browser.new_context(viewport={'width':1440,'height':1000})
        office.request.post(origin+'/api/login',data={'name':'Admin','password':'testpassword'},headers={'X-Dispatch':'1'})
        p=office.new_page();p.goto(origin+'/office');office_setting(p,'ops-notifications').click()
        expect(p.locator('#officeSurveySettings')).to_be_visible()
        expect(p.locator('#officeAppointmentSurvey')).to_contain_text('office@coastyfc.com')
        expect(p.locator('#officeAppointmentSurvey')).to_contain_text('director@coastyfc.com')
        email_form=p.locator('#officeSurveyEmailConnection')
        expect(email_form).to_be_visible()
        email_form.locator('[name=app_password]').fill('abcd efgh ijkl mnop')
        with patch.object(server,'customer_email_verify') as verify:
            email_form.locator('[data-ops-save]').click()
            expect(p.locator('[data-email-state]')).to_contain_text('Gmail connection verified')
            verify.assert_called_once_with('sender@example.test','abcdefghijklmnop')
        expect(email_form.locator('[name=app_password]')).to_have_value('')
        p.locator('#officeSurveySettings [name=days]').fill('120')
        expect(p.locator('#officeSurveySettings [data-ops-save]')).to_be_enabled()
        p.set_viewport_size({'width':1920,'height':1080})
        email_form.evaluate("el=>el.scrollIntoView({block:'center'})")
        p.screenshot(path=str(out/'Office-Survey-Email-Setup.png'))
        p.locator('#officeSurveySettings').evaluate("el=>el.scrollIntoView({block:'center'})")
        p.screenshot(path=str(out/'Office-Survey-Settings.png'))
        p.set_viewport_size({'width':390,'height':844})
        email_form.evaluate("el=>el.scrollIntoView({block:'center'})")
        assert email_form.evaluate('el=>el.scrollWidth<=el.clientWidth')
        assert email_form.locator('[data-ops-save]').bounding_box()['height']>=44
        p.screenshot(path=str(out/'Office-Survey-Email-Mobile.png'))
        browser.close()
    with patch.object(server,'survey_smtp') as smtp:
        for _ in range(4):assert server.survey_delivery_tick()
        assert not server.survey_delivery_tick()
        assert smtp.call_count==4
        for args in smtp.call_args_list:
            text=args.args[2]['text']
            assert text.index('Sample Customer')<text.index('COMPLETED SURVEY')
            assert text.index('Employee, Second')<text.index('COMPLETED SURVEY')
    print('PASS mobile survey, no customer details in public page, lost-response retry, one response/two recipients, prior-response/invalid-link views, thank-you links for high/low ratings, keyboard navigation, desktop/mobile layout, native OFFICE settings')
finally:test.doCleanups()
