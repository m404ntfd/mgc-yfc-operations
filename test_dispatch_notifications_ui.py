"""Preview with fake SMS transport and isolated database; never sends a text."""
import datetime as dt
import os
import time
from pathlib import Path
from unittest.mock import Mock, patch
from playwright.sync_api import sync_playwright, expect
import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting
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
                audit=AUDIT.replace("document.querySelectorAll('button,", "document.querySelectorAll('"+root+" :is(button,").replace("span,time,a,th,td')", "span,time,a,th,td)')")
                for theme in themes:
                    for mode in ['light','dark']:
                        page.evaluate('([t,m])=>{document.body.dataset.retailTheme=t;document.documentElement.dataset.theme=m}',[theme,mode])
                        issues=page.evaluate(audit);assert not issues,(root,theme,mode,issues)
            page.goto(f'http://127.0.0.1:{f.port}/office');page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click();expect(page.locator('#officeTiles')).to_be_visible()
            office_setting(page,'ops-notifications').click();form=page.locator('#officeDispatchMessages');expect(form).to_be_visible()
            form.locator('[name=on_way_enabled]').check();form.locator('[name=completed_enabled]').check()
            form.locator('[name=on_way_message]').fill('Hi {customer}, our Thrift Mart team is on the way for your {type}. Thank you!')
            expect(form.locator('[data-preview=on_way]')).to_contain_text('Hi Jordan,')
            form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_have_text('Dispatch text settings saved.')
            saved=f.call('dispatch-notifications/settings')[1]['settings'];assert saved['on_way_enabled'] and saved['completed_enabled']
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
            # Ordinary phone calls remain available and do not trigger an automated call.
            expect(page.locator('[data-appointment] a[href^="tel:"]')).to_have_attribute('href','tel:2285550100')
            assert not errors,errors
            browser.close()
    finally:f.close()
    print('PASS OFFICE save/discard, previews, automatic milestones, yes/no resend, pending guard, mobile layout and unchanged manual calls; fake transport only')


if __name__=='__main__':run()
