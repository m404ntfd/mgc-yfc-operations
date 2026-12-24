"""OFFICE email controls and appointment email entry with synthetic data only."""
import json
import os
import uuid
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright, expect
import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting


def run():
    f=CoordinatorFixture()
    out=Path('output/preview/appointment-emails');out.mkdir(parents=True,exist_ok=True)
    origin=f'http://127.0.0.1:{f.port}';errors=[]
    try:
        f.call('vehicle',dict(name='Test truck'))
        assert f.call('account/landing',dict(section='dispatch'))[0]==200
        notes='Website reference: 12345678-abcd\nEmail: sample@example.test\nTest request only'
        job=dict(type='Pickup',customer='Sample Customer',phone='2285550100',
                 street='123 Sample Street',city='Gulfport',state='MS',zip='39501',
                 address='123 Sample Street\nGulfport, MS 39501',items='Sample donation',
                 start='2099-06-01T09:00',end='2099-06-01T10:00',vehicle='Test truck',
                 status='Scheduled',staff='Employee',staffNames=['Employee'],notes=notes)
        with server.connect() as c:
            c.execute('INSERT INTO jobs VALUES(?,?,?)',('email-preview',1,json.dumps(job)))
            c.execute('INSERT INTO appointment_survey_settings VALUES(1,1,?)',(json.dumps(dict(server.SURVEY_DEFAULTS,enabled=True)),))
        with patch.dict(server.os.environ,{'COASTYOUTH_GMAIL_APP_PASSWORD':'fixture-only'}),patch.object(server,'customer_smtp') as smtp,sync_playwright() as pw:
            code,result=f.call('pos/customer-settings-save',dict(kind='email',revision=0,enabled=True,sender='sender@example.test',request=uuid.uuid4().hex))
            assert code==200,result
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            context=browser.new_context(viewport=dict(width=1440,height=1050),reduced_motion='reduce')
            context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
            context.request.post(origin+'/api/login',data=dict(name='Admin',password='testpassword'),headers={'X-Dispatch':'1','X-Dispatch-Application':'office'})
            page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
            page.add_locator_handler(page.locator('#sectionChooser'),lambda locator:page.locator('#sectionChooserForm button').click())
            page.goto(origin+'/office');office_setting(page,'reservation-messages').click()
            form=page.locator('#customerEmailForm')
            for key in ('scheduled','on_way','canceled','completed'):expect(form.locator('[name='+key+'_enabled]')).to_be_checked()
            for kind,text in [('scheduled','confirmed'),('on_way','on the way'),('canceled','as you requested'),('canceled_store','we are sorry'),('completed',server.SURVEY_LINK_BASE)]:
                page.locator('#customerPreviewKind').select_option(kind)
                expect(page.locator('#customerBodyPreview')).to_contain_text(text)
                expect(page.locator('#customerBodyPreview')).to_contain_text('123 Sample Street')
            page.locator('#customerPreviewKind').select_option('on_way')
            for mode in ('light','dark'):
                page.evaluate('(mode)=>{document.body.dataset.retailTheme="harbor-blue";document.documentElement.dataset.theme=mode}',mode)
                page.locator('#officeHub').evaluate('(e)=>e.scrollTop=0')
                page.screenshot(path=str(out/f'OFFICE-Appointment-Emails-{mode}.png'))
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            form.locator('[name=on_way_enabled]').uncheck();form.locator('button.primary').click()
            expect(page.locator('#customerSaveStatus')).to_have_text('Email settings saved.')
            assert not f.call('pos/customer-settings')[1]['email']['on_way_enabled']
            form.locator('[name=on_way_enabled]').check();form.locator('button.primary').click()
            expect(page.locator('#customerSaveStatus')).to_have_text('Email settings saved.')
            assert f.call('pos/customer-settings')[1]['email']['on_way_enabled']
            page.locator('#customerReservationsTab').click()
            page.locator('#customerContactForm [name=job]').select_option('email-preview')
            expect(page.locator('#customerContactForm [name=email]')).to_have_value('sample@example.test')
            expect(page.locator('#customerContactForm [name=confirmations]')).not_to_be_visible()
            page.locator('#customerContactDiscard').click()
            with page.expect_response('**/api/state') as loaded:
                page.goto(origin)
            assert any(job['id']=='email-preview' for job in loaded.value.json()['jobs'])
            expect(page.locator('#addPickup')).to_be_visible()
            page.locator('#date').fill('2099-06-01');page.locator('#date').dispatch_event('change')
            page.locator('[data-edit="email-preview"]').click()
            editor=page.locator('#jobForm')
            expect(editor.locator('[name=email]')).to_have_value('sample@example.test')
            editor.locator('[name=email]').fill('updated@example.test')
            page.set_viewport_size(dict(width=390,height=844))
            editor.locator('[name=email]').scroll_into_view_if_needed()
            page.screenshot(path=str(out/'OPS-Appointment-Email-Mobile.png'))
            assert page.locator('#editor').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
            page.locator('#save').click();expect(page.locator('#editor')).not_to_be_visible()
            saved=f.call('state')[1]['jobs'][0]
            assert saved['email']=='updated@example.test'
            assert saved['notes']==notes
            with server.connect() as c:
                assert not c.execute('SELECT 1 FROM customer_delivery').fetchone()
                assert not c.execute('SELECT 1 FROM appointment_surveys').fetchone()
            smtp.assert_not_called();assert not errors,errors
            browser.close()
        print('PASS: OFFICE status email settings, previews, saved switches, contact fallback, mobile email entry, no external mail')
    finally:f.close()


if __name__=='__main__':run()
