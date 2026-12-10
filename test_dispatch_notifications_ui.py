"""Preview with fake SMS transport and isolated database; never sends a text."""
import datetime as dt
import os
import time
from pathlib import Path
from unittest.mock import Mock, patch
from playwright.sync_api import sync_playwright, expect
import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting, fill_shift_datetime
from test_theme_contrast import AUDIT


def run():
    f=CoordinatorFixture();out=Path('output/preview/dispatch-messages');out.mkdir(parents=True,exist_ok=True)
    sender=Mock();sender.send.return_value={'accepted':True,'reference':'test-preview-only'}
    server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
    try:
        f.call('vehicle',{'name':'White truck'})
        day=dt.date.today().isoformat()
        f.call('save',dict(type='Pickup',customer='Jordan (preview)',phone='2285550100',address='Sample address',items='Sample donated furniture',vehicle='White truck',start=day+'T10:00',end=day+'T11:00',staff='Employee',notes='Preview data only',status='Scheduled'))
        f.call('account/landing',{'home_section':'dispatch'})
        job=f.call('state')[1]['jobs'][0]
        with sync_playwright() as pw,patch.object(server,'dispatch_sms_service',return_value=sender):
            browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            page=browser.new_page(viewport={'width':1920,'height':1400},reduced_motion='reduce');errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            def contrast(root,themes):
                audit=AUDIT.replace("document.querySelectorAll('button,", "document.querySelectorAll('"+root+" :is(blockquote,button,").replace("span,time,a,th,td')", "span,time,a,th,td)')")
                for theme in themes:
                    for mode in ['light','dark']:
                        page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode])
                        issues=page.evaluate(audit);assert not issues,(root,theme,mode,issues)
            page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
            office_setting(page,'ops-notifications').click();form=page.locator('#officeDispatchMessages');expect(form).to_be_visible()
            form.locator('[name=scheduled_enabled]').check();form.locator('[name=on_way_enabled]').check();form.locator('[name=completed_enabled]').check()
            form.locator('[name=scheduled_message]').fill('Hi {customer}, your {type} is confirmed for {date} from {time} to {end_time}.')
            expect(form.locator('[data-preview=scheduled]')).to_contain_text('12/15/2026 from 9:00 AM to 10:00 AM')
            expect(form.locator('[data-preview=scheduled]')).to_contain_text('Address: 123 Sample Street, Gulfport, MS 39501')
            expect(form.locator('[data-preview=scheduled]')).to_contain_text(server.DISPATCH_SMS_CONTACT_NOTE)
            form.locator('[name=on_way_message]').fill('Hi {customer}, our Thrift Mart team is on the way for your {type}. Thank you!')
            expect(form.locator('[data-preview=on_way]')).to_contain_text('Hi Jordan,')
            expect(form.locator('[data-preview=on_way]')).to_contain_text(server.DISPATCH_SMS_CONTACT_NOTE)
            expect(form.locator('[data-preview=completed]')).to_contain_text(server.DISPATCH_SMS_CONTACT_NOTE)
            form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_have_text('Dispatch text settings saved.')
            saved=f.call('dispatch-notifications/settings')[1]['settings'];assert saved['scheduled_enabled'] and saved['on_way_enabled'] and saved['completed_enabled']
            presets=page.locator('#officeDispatchPresets');preset_form=presets.locator('form');expect(preset_form).to_be_visible()
            preset_form.locator('[name=preset_name]').fill('Arrival delayed')
            preset_form.locator('[name=preset_message]').fill('Hi {customer}, our team is running a little behind for your {type}. We will keep you updated.')
            expect(presets.locator('[data-preset-preview]')).to_contain_text('Hi Jordan,')
            expect(presets.locator('[data-preset-preview]')).to_contain_text(server.DISPATCH_SMS_CONTACT_NOTE)
            preset_form.locator('[data-ops-save]').click();expect(preset_form.locator('[data-ops-status]')).to_have_text('Message preset saved.')
            expect(presets.locator('[data-preset]')).to_have_count(1)
            presets.locator('[data-preset-edit]').click();preset_form.locator('[name=preset_message]').fill('Unsaved edit')
            presets.locator('[data-preset-copy]').click();expect(presets.locator('[data-preset-status]')).to_contain_text('Save or discard')
            preset_form.locator('[data-ops-discard]').click();expect(preset_form.locator('[name=preset_message]')).to_contain_text('Hi {customer}')
            presets.locator('[data-preset-copy]').click();expect(preset_form.locator('[name=preset_name]')).to_have_value('Arrival delayed (copy)')
            preset_form.locator('[data-ops-save]').click();expect(presets.locator('[data-preset]')).to_have_count(2)
            page.once('dialog',lambda dialog:dialog.accept());presets.locator('[data-preset-delete]').click();expect(presets.locator('[data-preset]')).to_have_count(1)
            expect(presets.locator('[data-preset-status]')).to_contain_text('history was kept')
            contrast('#officeDispatchPresets',['harbor-blue','midnight','coastyouth-red','glass-blue'])
            page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'")
            presets.screenshot(path=str(out/'office-message-presets.png'))
            contrast('#officeDispatchMessages',['harbor-blue','classic-gray','coastal-teal','midnight','coastyouth-red']+['glass-'+c for c in ['blue','teal','violet','rose','graphite']])
            form.locator('[name=on_way_message]').fill('Discard this change');form.locator('[data-ops-discard]').click();expect(form.locator('[data-preview=on_way]')).to_contain_text('Hi Jordan,')
            page.evaluate("document.body.dataset.retailTheme='coastyouth-red';document.documentElement.dataset.theme='light'")
            page.locator('#officeBreadcrumb').scroll_into_view_if_needed();page.screenshot(path=str(out/'office-text-settings.png'),full_page=True)
            page.evaluate("document.body.dataset.retailTheme='midnight';document.documentElement.dataset.theme='dark'");page.screenshot(path=str(out/'office-text-settings-dark.png'),full_page=True)
            # Disconnected service supports draft wording but cannot enable sends.
            page.locator('#officeBack').click()
            with patch.object(server,'dispatch_sms_service',return_value=None):
                office_setting(page,'ops-notifications').click();expect(page.locator('#officeDispatchMessages')).to_contain_text('Texting service not connected')
                page.locator('#officeBack').click()
            assert f.call('status',dict(id=job['id'],revision=job['revision'],status='In Route / In Progress'))[0]==200
            assert server.dispatch_sms_process_one();assert sender.send.call_count==1
            page.goto(f'http://127.0.0.1:{f.port}/mobile/')
            expect(page.locator('#sectionChooser')).to_be_visible();page.locator('#sectionChooserForm button').click();expect(page.locator('#sectionChooser')).not_to_be_visible()
            page.locator('#dispatchSection').click();expect(page.locator('[data-appointment]')).to_be_visible()
            page.locator('[data-toggle-appointment]').click();page.locator('.textCustomer').click()
            dialog=page.locator('#dispatchTextDialog');expect(dialog).to_contain_text('already been sent');expect(dialog.locator('[data-send]')).to_have_text('Yes, resend message')
            contrast('#dispatchTextDialog',['default']+['glass-'+c for c in ['blue','teal','violet','rose','graphite']])
            page.evaluate("document.body.dataset.retailTheme='default';document.documentElement.dataset.theme='light'")
            dialog.locator('[data-close]').click();assert sender.send.call_count==1
            page.locator('.textCustomer').click();expect(dialog).to_be_visible();page.screenshot(path=str(out/'dispatch-resend-confirmation.png'))
            page.set_viewport_size({'width':390,'height':844});expect(dialog.locator('[data-send]')).to_be_visible();page.screenshot(path=str(out/'dispatch-resend-mobile.png'))
            assert dialog.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
            dialog.locator('[data-send]').click();expect(dialog.locator('[data-result]')).to_contain_text('Message queued');expect(dialog.locator('[data-send]')).to_be_disabled()
            dialog.locator('[data-close]').click();page.locator('.textCustomer').click();expect(dialog).to_contain_text('already waiting');expect(dialog.locator('[data-send]')).to_have_count(0)
            dialog.locator('[data-close]').click();assert server.dispatch_sms_process_one();assert sender.send.call_count==2
            current=f.call('state')[1]['jobs'][0];f.call('status',dict(id=job['id'],revision=current['revision'],status='Completed'));server.dispatch_sms_process_one();assert sender.send.call_count==3
            page.evaluate('refresh()');expect(page.locator('.dispatchTextSummary').filter(has_text='Thank-you text')).to_contain_text('Accepted by texting service')
            expect(page.locator('.textCustomer')).to_have_text('Text Thank You')
            page.locator('.textCustomer').click();expect(dialog.locator('h2')).to_have_text('Text Thank You');expect(dialog.locator('blockquote')).to_contain_text('is complete')
            expect(dialog).to_contain_text('already been sent');dialog.locator('[data-close]').click();assert sender.send.call_count==3
            page.locator('.dispatchChooseText').click();expect(dialog.locator('[data-review]')).to_be_disabled()
            preset=f.call('dispatch-notifications/presets')[1]['presets'][0]
            dialog.locator('select').select_option('preset:'+preset['id']);dialog.locator('[data-review]').click();expect(dialog.locator('blockquote')).to_contain_text('Hi Jordan (preview),')
            expect(dialog.locator('blockquote')).to_contain_text(server.DISPATCH_SMS_CONTACT_NOTE)
            dialog.locator('[data-back]').click();expect(dialog.locator('option[value=custom]')).to_have_count(0);expect(dialog.locator('textarea')).to_have_count(0)
            expect(dialog.locator('select')).to_have_value('preset:'+preset['id'])
            contrast('#dispatchTextDialog',['default','glass-blue','glass-rose','glass-graphite'])
            page.evaluate("document.body.dataset.retailTheme='default';document.documentElement.dataset.theme='dark'")
            page.screenshot(path=str(out/'dispatch-preset-message-mobile.png'))
            assert dialog.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
            dialog.locator('[data-review]').click();expect(dialog.locator('blockquote')).to_contain_text('Hi Jordan (preview),');expect(dialog.locator('blockquote')).to_contain_text(server.DISPATCH_SMS_CONTACT_NOTE)
            assert sender.send.call_count==3
            page.set_viewport_size({'width':1440,'height':1000});page.screenshot(path=str(out/'dispatch-preset-message-review.png'))
            dialog.locator('[data-send]').click();expect(dialog.locator('[data-result]')).to_contain_text('Message queued');expect(dialog.locator('[data-back]')).to_be_disabled()
            dialog.locator('[data-close]').click();server.dispatch_sms_process_one();assert sender.send.call_count==4
            for status in ['Scheduled','In Route / In Progress','Completed']:
                current=f.call('state')[1]['jobs'][0];assert f.call('status',dict(id=job['id'],revision=current['revision'],status=status))[0]==200
                assert not server.dispatch_sms_process_one()
            assert sender.send.call_count==4
            assert f.call('dispatch-notifications/presets',dict(action='delete',id=preset['id'],revision=preset['revision']))[0]==200
            page.locator('.dispatchChooseText').click();expect(dialog).to_contain_text('No presets have been added');expect(dialog.locator('[data-review]')).to_be_disabled();expect(dialog.locator('option[value=custom]')).to_have_count(0);dialog.locator('[data-close]').click()
            # Ordinary phone calls remain available and do not trigger an automated call.
            expect(page.locator('[data-appointment] a[href^="tel:"]')).to_have_attribute('href','tel:2285550100')
            # Approving a pending request queues one confirmation, with a manual
            # resend available in the existing reviewed-message picker.
            f.call('admin/permissions',dict(name='Employee',can_create=False,see_requests=True))
            requester=f.client('r');f.call('login',dict(name='Employee',password='testpassword'),requester)
            assert f.call('workforce/punch',dict(action='in'),requester)[0]==200
            assert f.call('save',dict(type='Delivery',customer='Casey confirmation preview',status='Requested'),requester)[0]==200
            request=f.call('state')[1]['requests'][0]
            assert f.call('save',dict(request,phone='2285550100',address='Sample address',items='Preview only',vehicle='White truck',start=day+'T13:00',end=day+'T14:00',status='Scheduled'))[0]==200
            assert server.dispatch_sms_process_one();assert sender.send.call_count==5
            page.evaluate('refresh()')
            card=page.locator('[data-appointment="'+request['id']+'"]')
            expect(card.locator('.dispatchTextSummary')).to_contain_text('Confirmation text: Accepted by texting service')
            card.locator('[data-toggle-appointment]').click();card.locator('.dispatchResendConfirmation').click()
            expect(dialog.locator('h2')).to_have_text('Text Appointment Confirmation')
            expect(dialog.locator('blockquote')).to_contain_text('from 1:00 PM to 2:00 PM')
            expect(dialog.locator('blockquote')).to_contain_text('Address: Sample address')
            expect(dialog.locator('[data-send]')).to_have_text('Yes, resend message')
            page.screenshot(path=str(out/'appointment-confirmation-mobile.png'))
            dialog.locator('[data-close]').click();assert sender.send.call_count==5
            # A manually entered delivery queues the same confirmation automatically.
            page.locator('#addDelivery').click();job_form=page.locator('#jobForm')
            for name,value in dict(customer='Manual delivery preview',phone='2285550100',street='123 Sample Street',city='Gulfport',state='MS',zip='39501',items='Preview only',start=day+'T15:00',end=day+'T16:00').items():
                field=job_form.locator('[name='+name+']')
                if name=='state':field.select_option(value)
                elif name in ('start','end'):fill_shift_datetime(job_form,name,value)
                else:field.fill(value)
            page.locator('#save').click();expect(page.locator('#editor')).not_to_be_visible()
            manual=next(j for j in f.call('state')[1]['jobs'] if j['customer']=='Manual delivery preview')
            assert server.dispatch_sms_process_one();assert sender.send.call_count==6
            sent=sender.send.call_args[0][0]
            assert sent['event']=='scheduled' and '3:00 PM to 4:00 PM' in sent['message'] and '123 Sample Street, Gulfport, MS 39501' in sent['message']
            # An appointment creator without general texting permission gets
            # only the direct confirmation action, with a reviewed resend.
            grants={key:key in ('view_schedule','create_appointments') for key in server.PERMISSIONS}
            assert f.call('admin/permissions',dict(name='Employee',grants=grants))[0]==200
            assert f.call('admin/ops-start',dict(name='Employee',section='dispatch',allow_choice=False,revision=0))[0]==200
            staff_context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
            staff=staff_context.new_page();staff.on('pageerror',lambda e:errors.append(str(e)))
            staff.goto(f'http://127.0.0.1:{f.port}/mobile/');staff.locator('#opsLoginSwitch').click()
            staff.locator('#login [name=name]').fill('Employee');staff.locator('#login [name=password]').fill('testpassword');staff.locator('#login button.primary').click()
            staff_card=staff.locator('[data-appointment="'+manual['id']+'"]');expect(staff_card).to_be_visible()
            staff_card.locator('[data-toggle-appointment]').click()
            expect(staff_card.locator('.dispatchResendConfirmation')).to_be_visible()
            expect(staff_card.locator('.textCustomer')).to_be_hidden();expect(staff_card.locator('.dispatchChooseText')).to_have_count(0)
            staff_card.locator('.dispatchResendConfirmation').click();staff_dialog=staff.locator('#dispatchTextDialog')
            expect(staff_dialog).to_contain_text('already been sent');expect(staff_dialog.locator('blockquote')).to_contain_text('123 Sample Street, Gulfport, MS 39501')
            expect(staff_dialog.locator('[data-send]')).to_have_text('Yes, resend message')
            assert staff_dialog.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
            staff.screenshot(path=str(out/'scheduled-confirmation-mobile.png'))
            staff.set_viewport_size({'width':1440,'height':1000});staff.screenshot(path=str(out/'scheduled-confirmation-desktop.png'))
            staff_dialog.locator('[data-close]').click();assert sender.send.call_count==6
            staff_card.locator('.dispatchResendConfirmation').click();staff_dialog.locator('[data-send]').click()
            expect(staff_dialog.locator('[data-result]')).to_contain_text('Message queued')
            staff_dialog.locator('[data-close]').click();staff_card.locator('.dispatchResendConfirmation').click()
            expect(staff_dialog).to_contain_text('already waiting');expect(staff_dialog.locator('[data-send]')).to_have_count(0)
            staff_dialog.locator('[data-close]').click();assert server.dispatch_sms_process_one();assert sender.send.call_count==7
            grants.update(create_appointments=False,review_requests=True)
            f.call('admin/permissions',dict(name='Employee',grants=grants));staff.evaluate('refresh()')
            expect(staff_card.locator('.dispatchResendConfirmation')).to_be_visible()
            grants['review_requests']=False
            f.call('admin/permissions',dict(name='Employee',grants=grants));staff.evaluate('refresh()')
            expect(staff_card.locator('.dispatchResendConfirmation')).to_have_count(0)
            staff_context.close()
            assert not errors,errors
            browser.close()
    finally:f.close()
    print('PASS OFFICE save/discard, previews, automatic milestones, yes/no resend, pending guard, mobile layout and unchanged manual calls; fake transport only')


if __name__=='__main__':run()
