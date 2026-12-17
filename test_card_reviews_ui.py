"""Isolated STORE OPS, DESK, quick clock and OFFICE response checks."""
def run():
 import os,time
 from test_card_reviews import EmployeeReviews
 from test_ui_helpers import office_setting
 from playwright.sync_api import sync_playwright,expect
 import server
 t=EmployeeReviews('test_review');t.setUp()
 f=t.f
 try:
  server.POS_UPDATE_RELEASE=server.OFFICE_UPDATE_RELEASE={'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
  f.call('admin/permissions',dict(name='Employee',admin=False,grants={'use_pos':True,'view_schedule':True}))
  f.call('admin/clock-pin',dict(name='Employee',pin='0123'))
  f.call('admin/ops-start',dict(name='Employee',section='workforce',allow_choice=False,revision=0))
  origin=f'http://127.0.0.1:{f.port}'
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['TEST_CHROMIUM'])
   def page(path,mobile=True):
    p=b.new_page(viewport={'width':390,'height':844} if mobile else {'width':1500,'height':980},has_touch=mobile,is_mobile=mobile)
    p.set_default_timeout(5000)
    p.on('pageerror',lambda e:print(str(e)[:160]))
    p.goto(origin+path)
    return p
   def pin(selector):
    for v in '0123':p.locator(selector).get_by_role('button',name=v,exact=True).click()
   def out():
    assert f.call('workforce/punch',dict(action='out'),t.staff)[0]==200
   p=page('/mobile');pin('.opsPinKeys')
   p.locator('[data-work-access-in]').click()
   p.locator('.employeeReview').wait_for()
   p.screenshot(path='output/review-clock.png')
   assert p.locator('.employeeReview button').count()==2
   p.keyboard.press('Escape')
   p.touchscreen.tap(1,1)
   assert p.locator('.employeeReview').is_visible()
   p.reload()
   p.locator('.employeeReview').wait_for()
   p.locator('[data-answer=accepted]').click()
   p.locator('.employeeReview').wait_for(state='hidden')
   c=t.view()['cards'][0]
   assert f.call('workforce/edit-time-card',dict(c,end='2026-01-05T17:03:00',reason='Correct end'))[0]==200
   p.wait_for_timeout(350);p.close();out();print('OPS passed')
   p=page('/pos');pin('.deskKeypad')
   p.locator('[data-work-access-in]').click()
   p.keyboard.press('Escape')
   p.locator('[data-answer=accepted]').click()
   p.locator('.employeeReview').wait_for(state='hidden')
   assert t.view()['changes'][0]['response']=='accepted'
   p.close();out();print('DESK passed')
   c=t.view()['cards'][0]
   assert f.call('workforce/edit-time-card',dict(c,end='2026-01-05T17:10:00',reason='Correct end'))[0]==200
   p=page('/mobile');p.locator('#loginTimeClock').click();pin('.staffPinKeys')
   p.locator('[data-work-punch=in]:visible').first.click()
   p.keyboard.press('Escape')
   p.locator('.employeeReview textarea').fill('Please check this')
   p.locator('[data-answer=rejected]').click()
   p.locator('.employeeReview').wait_for(state='hidden')
   assert t.view()['changes'][0]['response']=='rejected'
   p.close();print('Quick passed')
   p=page('/office',False)
   p.locator('#login [name=name]').fill('Admin')
   p.locator('#login [name=password]').fill('testpassword')
   p.locator('#login button').click()
   office_setting(p,'timekeeping-manage').click()
   a=p.frame_locator('iframe[title="Timekeeping management"]')
   a.locator('#workWeekDate').fill('2026-01-04')
   a.locator('#workWeekDate').dispatch_event('change')
   a.locator('#employeeResponses summary').click()
   a.get_by_text('Please check this',exact=False).first.wait_for()
   a.locator('[data-remove-card]').first.click()
   a.locator('#removeWorkCard textarea').fill('Duplicate entry')
   a.locator('#removeWorkCard button[type=submit]').click()
   a.locator('#employeeResponses summary').filter(has_text='1 pending').wait_for()
   assert not t.view()['cards']
   print('OFFICE passed')
   role=f.call('roles',dict(name='Accounting',grants={'export_payroll':True,'use_ops_without_clocking_in':True}))[1]['id']
   f.call('admin/user-role',dict(name='Second',role_id=role))
   p=page('/office',False)
   p.locator('#login [name=name]').fill('Second')
   p.locator('#login [name=password]').fill('testpassword')
   p.locator('#login button').click()
   office_setting(p,'timekeeping-manage').click()
   a=p.frame_locator('iframe[title="Timekeeping management"]')
   a.locator('#workPayrollForm [name=start]').fill('2026-01-04')
   a.locator('#workPayrollForm button[type=submit]').click()
   a.locator('#payrollResponses summary').click()
   a.locator('#payrollResponses').get_by_text('Please check this',exact=False).first.wait_for()
   print('Payroll summary passed')
   b.close()
 finally:f.close()

if __name__=='__main__':run()
