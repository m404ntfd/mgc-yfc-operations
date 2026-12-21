"""Real appointment UI with temporary records and no external SMS traffic."""
import os
from pathlib import Path
from unittest.mock import Mock, patch
from playwright.sync_api import sync_playwright, expect
import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import fill_shift_datetime, office_setting
from test_theme_contrast import AUDIT


def run():
    f=CoordinatorFixture();out=Path('output/preview/appointment-cancellation');out.mkdir(parents=True,exist_ok=True)
    origin=f'http://127.0.0.1:{f.port}';day='2027-01-12';errors=[]
    sender=Mock();sender.send.return_value={'accepted':True,'reference':'ui-test-only'}
    try:
        f.call('vehicle',dict(name='Test truck'));f.call('vehicle',dict(name='Second truck'))
        assert f.call('account/landing',dict(section='dispatch'))[0]==200
        payload=dict(type='Pickup',customer='Preview Customer',phone='2285550100',
                     street='123 Sample Street',city='Gulfport',state='MS',zip='39501',items='Test donation',
                     start=day+'T09:07',end=day+'T10:53',vehicle='Test truck',staff='Employee',staffNames=['Employee'],
                     status='Scheduled',notes='Test data only')
        assert f.call('save',payload)[0]==200
        def job():return f.call('state')[1]['jobs'][0]
        ident=job()['id'];before=job()
        with patch.object(server,'dispatch_sms_service',return_value=sender),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            context=browser.new_context(viewport={'width':1440,'height':1080},reduced_motion='reduce')
            context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
            context.request.post(origin+'/api/login',data=dict(name='Admin',password='testpassword'),headers={'X-Dispatch':'1','X-Dispatch-Application':'office'})
            page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
            page.add_locator_handler(page.locator('#sectionChooser'),lambda locator:page.locator('#sectionChooserForm button').click())
            page.goto(origin+'/office');office_setting(page,'ops-notifications').click()
            settings=page.locator('#officeDispatchMessages');expect(settings).to_be_visible()
            settings.locator('[name=canceled_enabled]').check()
            settings.locator('[name=canceled_customer_message]').fill('Hi {customer}, your {type} was canceled at your request.')
            settings.locator('[name=canceled_store_message]').fill('Hi {customer}, the store canceled your {type}. Please call to reschedule.')
            expect(settings.locator('[data-preview=canceled_customer]')).to_contain_text('at your request')
            expect(settings.locator('[data-preview=canceled_store]')).to_contain_text('store canceled')
            settings.locator('[data-ops-save]').first.click();expect(settings.locator('[data-ops-status]')).to_contain_text('saved')
            settings.locator('[name=canceled_store_message]').scroll_into_view_if_needed()
            page.screenshot(path=str(out/'OFFICE-Cancellation-Messages.png'))
            page.goto(origin)
            expect(page.locator('#addPickup')).to_be_visible()
            page.wait_for_function("()=>document.body.dataset.section==='dispatch' && state.vehicles.includes('Test truck')")
            page.locator('#date').fill(day);page.locator('#date').dispatch_event('change')
            form=page.locator('#jobForm')
            for action in ('#addPickup','#addDelivery'):
                page.locator(action).click()
                for name in ('start','end'):
                    field=form.locator(f'[data-shift-time={name}]')
                    expect(field.locator('[data-minute-choices] button')).to_have_text(['00','15','30','45'])
                    expect(field.locator('[data-time-minute]')).to_be_hidden()
                    field.locator('[data-time-mode]').click()
                    field.locator('[data-time-minute]').fill('13')
                    field.locator('[data-time-mode]').click()
                    expect(field.locator('.workTimeBar strong')).to_contain_text(':13')
                page.locator('#close').click()
            page.locator(f'[data-edit="{ident}"]').click()
            start=form.locator('[data-shift-time=start]');end=form.locator('[data-shift-time=end]')
            expect(start.locator('[data-time-minute]')).to_have_value('07')
            expect(end.locator('[data-time-minute]')).to_have_value('53')
            assert job()==before
            for field in (start,end):
                expect(field.locator('[data-minute-choices]')).to_be_visible()
                assert field.locator('[data-minute-choices] button').all_text_contents()==['00','15','30','45']
            end.locator('[data-minute-choices] [data-time-value="45"]').click()
            for theme in ['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+color for color in ['blue','teal','violet','rose','graphite']]:
                for mode in ['light','dark']:
                    page.evaluate('([theme,mode])=>{document.body.dataset.retailTheme=theme;document.documentElement.dataset.theme=mode}',[theme,mode])
                    issues=page.evaluate(AUDIT,'#jobForm [data-shift-time=end]');assert not issues,(theme,mode,issues)
            page.evaluate("()=>{document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'}")
            form.locator('[name=notes]').click();expect(end.locator('[data-minute-choices]')).to_be_visible()
            dropdown=page.locator('#employeeDropdown')
            dropdown.locator('summary').click();page.locator('#employeeOptions input[value=Second]').check()
            expect(dropdown).not_to_have_attribute('open','')
            expect(page.locator('#employeeSummary')).to_have_text('Employee, Second')
            dropdown.locator('summary').click();form.locator('[name=notes]').click()
            expect(dropdown).not_to_have_attribute('open','')
            # Removing a choice also closes without losing the other assignment.
            dropdown.locator('summary').click();page.locator('#employeeOptions input[value=Second]').uncheck()
            expect(dropdown).not_to_have_attribute('open','');expect(page.locator('#employeeSummary')).to_have_text('Employee')
            form.locator('[name=vehicle]').select_option('Second truck')
            assert not page.evaluate("document.activeElement===document.getElementById('jobVehicle')")
            fill_shift_datetime(form,'start',day+'T11:07');fill_shift_datetime(form,'end',day+'T12:53')
            expect(start.locator('[data-typed-minutes]')).to_contain_text('07')
            page.locator('#save').click();expect(page.locator('#editor')).not_to_be_visible()
            assert (job()['start'],job()['end'],job()['staffNames'])==(day+'T11:07',day+'T12:53',['Employee'])
            page.locator(f'[data-edit="{ident}"]').click();expect(start.locator('[data-time-minute]')).to_have_value('07')
            for width,height in [(1920,1080),(390,844),(320,740)]:
                page.set_viewport_size(dict(width=width,height=height))
                start.locator('[data-minute-choices] [data-time-value="15"]').click()
                expect(start.locator('[data-time-minute]')).to_have_value('15')
                assert page.locator('#editor').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
                if width==390:page.screenshot(path=str(out/'Appointment-Time-Mobile.png'))
            page.set_viewport_size(dict(width=1440,height=1080))
            page.screenshot(path=str(out/'Appointment-Time-Desktop.png'))
            form.locator('[name=status]').select_option('Canceled');page.locator('#save').click()
            prompt=page.locator('#dispatchCancellationDialog');expect(prompt).to_be_visible()
            expect(prompt.locator('[data-reason=customer]')).to_have_text('Customer Requested Cancel')
            expect(prompt.locator('[data-reason=store]')).to_have_text('Canceled by Store')
            assert job()['status']=='Scheduled'
            prompt.locator('[data-back]').last.click();expect(prompt).not_to_be_visible()
            expect(page.locator('#editor')).to_be_visible();expect(form.locator('[name=status]')).to_have_value('Canceled')
            expect(page.locator('#save')).to_be_enabled();assert job()['status']=='Scheduled'
            page.locator('#save').click();expect(prompt).to_be_visible()
            page.keyboard.press('Escape');expect(prompt).not_to_be_visible();assert job()['status']=='Scheduled'
            page.locator('#save').click();expect(prompt).to_be_visible()
            for theme in ['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+color for color in ['blue','teal','violet','rose','graphite']]:
                for mode in ['light','dark']:
                    page.evaluate('([theme,mode])=>{document.body.dataset.retailTheme=theme;document.documentElement.dataset.theme=mode}',[theme,mode])
                    issues=page.evaluate(AUDIT,'#dispatchCancellationDialog');assert not issues,(theme,mode,issues)
                    assert prompt.evaluate("e=>getComputedStyle(e).backgroundColor!=='rgba(0, 0, 0, 0)'")
            page.evaluate("document.body.dataset.retailTheme='classic-gray'")
            for theme in ['light','dark']:
                page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
                page.screenshot(path=str(out/f'Cancellation-Choices-{theme}.png'))
            page.set_viewport_size(dict(width=390,height=844));page.screenshot(path=str(out/'Cancellation-Choices-Mobile.png'))
            assert prompt.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
            prompt.locator('[data-reason=store]').click();expect(page.locator('#editor')).not_to_be_visible()
            assert job()['status']=='Canceled'
            sender.send.assert_not_called();assert server.dispatch_sms_process_one();assert sender.send.call_count==1
            page.set_viewport_size(dict(width=1440,height=1080))
            # The same protected flow works from Status Update. Repeated saves
            # do not ask for another reason and never queue another auto text.
            page.evaluate('id=>openStatus(id)',ident)
            page.locator('[name=appointmentStatus][value=Scheduled]').check();page.locator('#statusSave').click()
            expect(page.locator('#statusDialog')).not_to_be_visible();assert job()['status']=='Scheduled'
            page.evaluate('id=>openStatus(id)',ident)
            page.locator('[name=appointmentStatus][value=Canceled]').check();page.locator('#statusSave').click()
            expect(page.locator('#statusDialog')).not_to_be_visible();expect(prompt).to_have_count(0)
            assert job()['status']=='Canceled';assert not server.dispatch_sms_process_one();assert sender.send.call_count==1
            assert not errors,errors
            browser.close()
        print('PASS: appointment dropdowns, exact typed times, quarter hours, OFFICE templates, cancel/back/Escape, save, dedupe, and desktop/mobile layouts')
    finally:f.close()


if __name__=='__main__':run()
