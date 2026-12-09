"""Scheduling quarter-hour choices, exact typing and retention through real autosaves."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import fill_shift_datetime


def run():
 f=CoordinatorFixture();out=Path('output/preview/shift-time-picker');out.mkdir(parents=True,exist_ok=True)
 origin=f'http://127.0.0.1:{f.port}';week='2027-01-10';day='2027-01-12'
 try:
  person=next(p['id'] for p in f.call('workforce/team')[1]['people'] if p['name']=='Employee')
  code,result=f.call('workforce/shift',dict(account=person,start=day+'T09:07',end=day+'T17:53',notes='Existing exact-minute shift'))
  assert code==200,result;ident=result['shift']['id']
  def rows():return f.call('workforce/team?week='+week)[1]['shifts']
  before=rows()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   context=browser.new_context(viewport={'width':1440,'height':1080},reduced_motion='reduce')
   context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
   context.request.post(origin+'/api/login',data=dict(name='Admin',password='testpassword'),headers={'X-Dispatch':'1','X-Dispatch-Application':'office'})
   page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
   # The OFFICE scheduling workspace uses the same controls as STORE OPS.
   page.goto(origin+'/office-timekeeping#office-timekeeping');expect(page.locator('#workforce')).to_be_visible()
   page.evaluate("()=>workOpen(false,'team')");expect(page.locator('#workTeamShifts')).to_be_visible()
   page.locator('#workWeekDate').fill(week);page.locator('#workWeekDate').dispatch_event('change')
   page.locator(f'[data-edit-shift="{ident}"]').first.click();form=page.locator('#workShiftForm')
   start=form.locator('[data-shift-time=start]');end=form.locator('[data-shift-time=end]')
   expect(start.locator('[data-time-minute]')).to_have_value('07');expect(end.locator('[data-time-minute]')).to_have_value('53')
   assert rows()==before,'Opening the picker must not round existing shifts'
   start.locator('summary').click()
   expect(start.locator('[data-hour-choices] [data-time-value="9"]')).to_be_in_viewport(ratio=1)
   expect(start.locator('[data-minute-choices] button')).to_have_text(['00','15','30','45'])
   expect(start.locator('[data-minute-choices] [aria-pressed=true]')).to_have_count(0)
   expect(start.locator('[data-typed-minutes]')).to_contain_text('07')
   start.locator('[data-minute-choices] [data-time-value="15"]').click()
   expect(start.locator('[data-time-minute]')).to_have_value('15');expect(form.locator('[name=start]')).to_have_value(day+'T09:15')
   start.locator('[data-minute-choices] [data-time-value="15"]').press('ArrowDown')
   expect(start.locator('[data-time-minute]')).to_have_value('30');expect(start.locator('[data-minute-choices] [data-time-value="30"]')).to_have_attribute('aria-pressed','true')
   expect(page.locator('#shiftSaveStatus')).to_have_text('All changes saved.')
   assert rows()[0]['start']==day+'T09:30' and rows()[0]['end']==day+'T17:53'
   # Exact typed minutes remain allowed; invalid values must not replace the last saved time.
   start.locator('[data-time-minute]').fill('60');assert not form.evaluate('(f)=>f.checkValidity()')
   page.evaluate('()=>saveShiftAutomatically()');assert rows()[0]['start']==day+'T09:30'
   fill_shift_datetime(form,'start',day+'T08:11');expect(page.locator('#shiftSaveStatus')).to_have_text('All changes saved.')
   assert rows()[0]['start']==day+'T08:11'
   expect(start.locator('[data-minute-choices] [aria-pressed=true]')).to_have_count(0)
   # Noon and midnight are converted correctly without changing the date.
   fill_shift_datetime(form,'start',day+'T00:15');expect(form.locator('[name=start]')).to_have_value(day+'T00:15')
   start.locator('[data-period-choices] [data-time-value=PM]').click();expect(form.locator('[name=start]')).to_have_value(day+'T12:15')
   expect(start.locator('[data-period-choices] [data-time-value=PM]')).to_have_attribute('aria-pressed','true')
   expect(start.locator('[data-period-choices] [data-time-value=AM]')).to_have_attribute('aria-pressed','false')
   fill_shift_datetime(form,'start',day+'T09:15');end.locator('summary').click()
   expect(start.locator('details')).not_to_have_attribute('open','')
   end.locator('[data-minute-choices] [data-time-value="45"]').click()
   expect(page.locator('#shiftSaveStatus')).to_have_text('All changes saved.');assert rows()[0]['end']==day+'T17:45'
   page.evaluate("document.documentElement.dataset.theme='dark'")
   page.screenshot(path=str(out/'Scheduling-15-Minute-Choices.png'))
   # A fresh shift is empty, and manual date/hour/minute edits create only one shift.
   form.locator('[type=submit]').click();expect(page.locator('#workShiftDialog')).to_be_hidden()
   page.locator('#workAddShift').click();expect(form.locator('[name=start]')).to_have_value('');expect(start.locator('[data-time-date]')).to_have_value('')
   form.locator('[name=account]').select_option(person)
   fill_shift_datetime(form,'start','2027-01-13T10:17');fill_shift_datetime(form,'end','2027-01-13T18:42')
   expect(page.locator('#shiftSaveStatus')).to_have_text('All changes saved.')
   assert len(rows())==2
   assert any(r['start']=='2027-01-13T10:17' and r['end']=='2027-01-13T18:42' for r in rows())
   page.set_viewport_size({'width':390,'height':844});start.locator('summary').click()
   assert page.locator('#workShiftDialog').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
   expect(start.locator('[data-minute-choices] button')).to_have_count(4)
   start.locator('summary').scroll_into_view_if_needed();page.screenshot(path=str(out/'Scheduling-Time-Mobile.png'))
   form.locator('[type=submit]').click();expect(page.locator('#workShiftDialog')).to_be_hidden()
   assert not errors,errors;browser.close()
 finally:f.close()
 print('PASS quarter-hour choices, exact date/hour/minute typing, invalid input, noon/midnight, autosave, old-shift retention, mobile layout')


if __name__=='__main__':run()
