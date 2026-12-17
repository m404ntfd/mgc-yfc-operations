"""Use only simulated text delivery and an isolated employee directory."""
import os,re,queue
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture
import server

def run():
 f=CoordinatorFixture()
 messages=queue.Queue()
 class Sender:
  def send(self,entry):
   messages.put(re.search(r'\b[0-9]{6}\b',entry['message'])[0])
   return {'accepted':True}
 try:
  assert f.call('admin/office-user-details',dict(name='Employee',revision=0,phone='2285550101'))[0]==200
  with patch.object(server,'mobiz_service',return_value=Sender()),sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ['TEST_CHROMIUM'])
   page=browser.new_page(viewport={'width':390,'height':840},has_touch=True)
   page.set_default_timeout(6000)
   page.on('pageerror',lambda e:print(e))
   page.goto(f'http://127.0.0.1:{f.port}/')
   page.locator('#opsStaffPin').wait_for()
   page.locator('button.staffPinLegacy:visible').filter(has_text='No PIN?').first.click()
   modal=page.locator('dialog[aria-label="Set up a staff PIN"]')
   modal.locator('[name=username]').fill('Employee')
   modal.locator('[name=phone]').fill('2285550101')
   modal.locator('[type=submit]').click()
   expect(modal.locator('[name=code]')).to_be_visible()
   code=messages.get(timeout=2)
   for n in code+'00420042':modal.locator('.staffPinKeys').get_by_role('button',name=n,exact=True).click()
   with page.expect_response('**/api/ops-pin-login') as result:modal.locator('[type=submit]').click()
   assert result.value.ok,result.value.status
   assert not server.PIN_SETUP
   assert f.call('workforce/quick/login',{'pin':'0042'},f.client('z'))[0]==200
   page.wait_for_load_state('networkidle')
   desk=browser.new_page()
   desk.goto(f'http://127.0.0.1:{f.port}/pos',wait_until='networkidle')
   desk.locator('#deskPinForm button').filter(has_text='No PIN?').click(timeout=5000)
   expect(desk.locator('dialog[aria-label="Set up a staff PIN"]')).to_be_visible()
   expect(page.locator('#quickClockForm button').filter(has_text='No PIN?')).to_have_count(1)
   browser.close()
   def request(name,phone):
    return f.call('staff-pin-setup',dict(action='request',username=name,phone=phone))[1]['challenge']
   assert request('Employee','2285550101') not in server.PIN_SETUP
   assert request('Second','2285550101') not in server.PIN_SETUP
   assert messages.empty()
   assert f.call('admin/office-user-details',dict(name='Second',revision=0,phone='2285550102'))[0]==200
   challenge=request('Second','2285550102')
   code=messages.get(timeout=2)
   def save(pin):
    return f.call('staff-pin-setup',dict(action='set',challenge=challenge,code=code,pin=pin))[0]
   assert save('0042')!=200 and save('123456')!=200
   server.PIN_SETUP[challenge]['until']=0
   assert save('1234')!=200
   print('PASS mobile PIN setup, sign-in, existing PIN, phone mismatch, duplicate PIN, expiration')
 finally:f.close()
if __name__=='__main__':run()
