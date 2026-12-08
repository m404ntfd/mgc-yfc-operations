"""Real OFFICE dropdowns and job lifecycle against isolated sample records."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting

f=CoordinatorFixture();out=Path('output/preview/employee-jobs');out.mkdir(parents=True,exist_ok=True)
try:
    f.call('workforce/jobs',dict(jobs=['Driver','Cashier']))
    f.call('workforce/assignment',dict(name='Employee',jobs=['Driver'],primary_job='Driver',sites=[],primary_site=None,require_location=False))
    origin=f'http://127.0.0.1:{f.port}'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
        context=browser.new_context(viewport={'width':1920,'height':1200})
        context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
        context.request.post(origin+'/api/login',data=dict(name='Admin',password='testpassword'),headers={'X-Dispatch':'1'})
        page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(origin+'/office');office_setting(page,'ops-jobs').click()
        form=page.locator('#officeJobForm');expect(form).to_be_visible()
        def save():
            form.locator('[data-ops-save]').click();expect(form.locator('[data-ops-status]')).to_have_text('Job saved. Existing history was preserved.')
        form.locator('[name=job_name]').fill('Stockroom');save()
        expect(page.locator('[data-job-remove]')).to_be_enabled()
        form.locator('[name=job_name]').fill('Receiving');save()
        expect(page.locator('[data-job-list]')).to_contain_text('Receiving')
        page.once('dialog',lambda dialog:dialog.accept());page.locator('[data-job-remove]').click()
        expect(page.locator('[data-job-status]')).to_contain_text('All existing records were kept')
        expect(page.locator('[data-job-list]')).not_to_contain_text('Receiving')
        page.locator('[data-job-show-removed]').check()
        page.locator('[data-job-list] button').filter(has_text='Receiving').click()
        page.locator('[data-job-restore]').click();expect(page.locator('[data-job-status]')).to_have_text('Job restored to active choices.')
        page.evaluate("document.body.dataset.retailTheme='classic-gray';document.documentElement.dataset.theme='light'")
        page.screenshot(path=str(out/'Office-Jobs.png'),full_page=True)
        page.locator('#officeBack').click();office_setting(page,'user-setup').click()
        page.locator('[data-employee-tab=work]').click();work=page.locator('#officeEmployeeWork')
        expect(work).to_be_visible();expect(work.locator('textarea[name=jobs]')).to_have_count(0)
        expect(work.locator('select[name=primary_job]')).to_have_value('Driver')
        expect(work.locator('[name=primary_job] option[value=Cashier]')).to_be_disabled()
        work.locator('.workJobPicker summary').click()
        work.locator('[data-work-job][value=Cashier]').check()
        work.locator('[name=primary_job]').select_option('Cashier')
        work.locator('[data-work-job][value=Driver]').uncheck()
        work.locator('[data-ops-discard]').click()
        expect(work.locator('[data-work-job][value=Driver]')).to_be_checked()
        expect(work.locator('[data-work-job][value=Cashier]')).not_to_be_checked()
        expect(work.locator('[name=primary_job]')).to_have_value('Driver')
        work.locator('[data-work-job][value=Cashier]').check();work.locator('[name=primary_job]').select_option('Cashier')
        work.locator('[data-ops-save]').click();expect(work.locator('[data-ops-status]')).to_have_text('Work assignments saved.')
        data=f.call('workforce/assignment?name=Employee')[1]['assignment']
        assert set(data['jobs'])=={'Driver','Cashier'} and data['primary_job']=='Cashier'
        page.screenshot(path=str(out/'Office-Job-Assignments.png'),full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        page.evaluate("document.documentElement.dataset.theme='dark'")
        assert work.locator('.workJobPicker').evaluate('(e)=>e.scrollWidth<=e.clientWidth')
        # Removed jobs remain visible only for existing assignments.
        page.set_viewport_size({'width':1440,'height':1100})
        work.locator('[data-employee-manage-jobs]').click();expect(form).to_be_visible()
        page.locator('[data-job-list] button').filter(has_text='Driver').click()
        page.once('dialog',lambda dialog:dialog.accept());page.locator('[data-job-remove]').click()
        expect(page.locator('[data-job-status]')).to_contain_text('All existing records were kept')
        page.locator('#officeBack').click();office_setting(page,'user-setup').click();expect(page.locator('#officeEmployeeIdentity')).to_be_visible();page.locator('[data-employee-tab=work]').click();expect(work).to_be_visible()
        work.locator('.workJobPicker summary').click();expect(work.locator('.workJobOptions')).to_contain_text('Driver (removed — existing assignment)')
        expect(work.locator('[data-work-job][value=Driver]')).to_be_checked()
        assert not errors,errors
        browser.close()
    print('PASS job add/edit/remove/restore, employee dropdowns, primary restrictions, Save/Discard, mobile sizing, removed-assignment retention')
finally:f.close()
