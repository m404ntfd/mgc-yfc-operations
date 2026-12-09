"""Exercise job-restricted dragging, planned breaks and every conflict decision."""
from test_ui_helpers import password_login_page,fill_shift_datetime
import datetime as dt
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting


def run():
    f=CoordinatorFixture();out=Path('output/preview');out.mkdir(parents=True,exist_ok=True)
    try:
        people={p['name']:p['id'] for p in f.call('workforce/team')[1]['people']}
        for name,jobs in [('Employee',['Cashier']),('Second',['Cashier','Stock']),('Admin',['Manager'])]:
            f.call('workforce/assignment',dict(name=name,jobs=jobs,primary_job=jobs[0],sites=[],primary_site=None,require_location=False))
        week=(dt.date.fromisoformat(f.call('workforce/overview')[1]['week'])+dt.timedelta(days=7)).isoformat()
        day=(dt.date.fromisoformat(week)+dt.timedelta(days=1)).isoformat()
        second=f.client('second');f.call('login',dict(name='Second',password='testpassword'),second);f.call('workforce/punch',dict(action='in'),second)
        f.call('workforce/request',dict(kind='time-off',start=day,end=day,from_time='10:00',until_time='12:00',notes='APPROVED TEST REQUEST'),second)
        request=f.call('workforce/requests',client=second)[1]['requests'][0]['id']
        f.call('workforce/review-request',dict(id=request,decision='approved'))
        created=f.call('workforce/shift',dict(account=people['Employee'],start=day+'T09:00',end=day+'T17:00',job='Cashier'))[1]['shift']
        def rows():return f.call('workforce/team?week='+week)[1]['shifts']
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'));p=b.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce');errors=[]
            p.on('pageerror',lambda error:errors.append(str(error)));origin=f'http://127.0.0.1:{f.port}'
            p.goto(origin);password_login_page(p).locator('#login [name=name]').fill('Admin');p.locator('#login [name=password]').fill('testpassword');p.locator('#login button').click()
            expect(p.locator('#sectionChooser')).to_be_visible();p.locator('#sectionChooserForm button').click()
            if p.locator('#profileWelcomeSkip').is_visible():p.locator('#profileWelcomeSkip').click()
            p.locator('#headerClock').click();p.locator('nav [data-work-view=more]:visible').first.click();p.locator('[data-work-panel=more] [data-work-view=team]').click()
            p.locator('#workWeekDate').fill(week);p.locator('#workWeekDate').dispatch_event('change')
            source=p.locator(f'[data-job-section=Cashier] [data-edit-shift="{created["id"]}"]')
            expect(source).to_be_visible()
            source_row=p.locator(f'[data-job-section=Cashier] [data-shift-target="{people["Employee"]}"]')
            expect(source_row.locator('.workGrossHours')).to_have_text('8');expect(source_row.locator('.workNetHours')).to_have_text('7.5')
            p.screenshot(path=str(out/'Scheduling-Break-Hours.png'))
            # Dropping onto a different job never changes the shift.
            invalid=p.locator(f'[data-job-section=Manager] [data-shift-target="{people["Admin"]}"] th')
            source.drag_to(invalid);assert rows()[0]['account']==people['Employee']
            target=p.locator(f'[data-job-section=Cashier] [data-shift-target="{people["Second"]}"] th')
            source.drag_to(target);expect(p.locator('#workConflictDialog')).to_be_visible()
            assert rows()[0]['account']==people['Employee']
            p.screenshot(path=str(out/'Scheduling-Approved-Request-Conflict.png'))
            p.locator('[data-conflict=back]').click();expect(p.locator('#workShiftDialog')).to_be_visible()
            expect(p.locator('#workShiftForm [name=account]')).to_have_value(people['Second'])
            assert rows()[0]['account']==people['Employee']
            p.locator('#workShiftForm button[type=submit]').click();expect(p.locator('#workConflictDialog')).to_be_visible()
            p.locator('[data-conflict=continue]').click();expect(p.locator('#workShiftDialog')).not_to_be_visible()
            moved=rows()[0];assert moved['id']==created['id'] and moved['account']==people['Second'] and moved['start']==day+'T09:00'
            # Editing a conflicting saved shift offers a real delete, preserving the approved request.
            p.locator(f'[data-job-section=Cashier] [data-edit-shift="{created["id"]}"]').click()
            p.locator('#workShiftForm [name=notes]').fill('Delete this test shift')
            expect(p.locator('#workConflictDialog')).to_be_visible();p.locator('[data-conflict=delete]').click()
            expect(p.locator('#workShiftDialog')).not_to_be_visible();assert rows()==[]
            assert f.call('workforce/requests',client=second)[1]['requests'][0]['status']=='approved'
            # A new conflicting shift can be discarded without ever creating a database row.
            p.locator('#workAddShift').click();form=p.locator('#workShiftForm')
            form.locator('[name=account]').select_option(people['Second']);fill_shift_datetime(form,'start',day+'T09:00');fill_shift_datetime(form,'end',day+'T17:00')
            expect(p.locator('#workConflictDialog')).to_be_visible();p.locator('[data-conflict=delete]').click()
            expect(p.locator('#workShiftDialog')).not_to_be_visible();assert rows()==[]
            # The configured default is visible in OFFICE and used by a fresh shift form.
            office=b.new_page(viewport={'width':1440,'height':1000});office.goto(origin+'/office')
            password_login_page(office).locator('#login [name=name]').fill('Admin');office.locator('#login [name=password]').fill('testpassword');office.locator('#login button').click()
            office_setting(office,'schedule-settings').click();setting=office.locator('#officeScheduleSettings')
            expect(setting.locator('input')).to_have_value('30');setting.locator('input').fill('45');setting.locator('button').click()
            expect(office.locator('#officeScheduleStatus')).to_contain_text('saved');office.screenshot(path=str(out/'OFFICE-Scheduling-Break-Setting.png'))
            p.locator('#workNext').click();p.locator('#workPrev').click();p.locator('#workAddShift').click()
            expect(form.locator('[name=break_minutes]')).to_have_value('45');p.locator('#workCancelShift').click()
            # On a phone, the summary and shift cards show both figures without horizontal overflow.
            p.set_viewport_size({'width':390,'height':844});expect(p.locator('#workTeamSummary')).to_contain_text('Hours after break')
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors;b.close()
        print('PASS: eligible drag, approved request warning, continue/back/delete, OFFICE default and mobile totals')
    finally:f.close()


if __name__=='__main__':run()
