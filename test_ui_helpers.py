def clock_in_test_user(call,name,password='testpassword'):
 """Explicitly prepare clocked-in staff for tests unrelated to clock policy."""
 import http.cookiejar,urllib.request
 client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
 # CoordinatorFixture pairs its opener with a connection ID; the legacy HTTP
 # fixture accepts the opener directly. Use its native client shape.
 fixture=getattr(call,'__self__',None)
 if fixture is not None and hasattr(fixture,'client') and not isinstance(fixture,type):
  client=fixture.client('clock-'+name)
 status,result=call('login',dict(name=name,password=password),client)
 assert status==200,result
 status,access=call('account/work-access',client=client)
 assert status==200,access
 if not access['clocked_in']:
  status,result=call('workforce/punch',dict(action='in'),client)
  assert status==200,result
 return client

def select_saved_sale(page,ident):
 page.locator('#posFindCart').click()
 page.locator('[data-saved-sale="'+ident+'"]').click()
 page.locator('#checkoutResume').click()

def password_login_page(page):
 page.locator('#login:visible,#opsLoginSwitch:visible,#deskPasswordToggle:visible').first.wait_for(state='visible')
 for selector in ("#opsLoginSwitch","#deskPasswordToggle"):
  toggle=page.locator(selector)
  if toggle.is_visible() and not page.locator("#login").is_visible():toggle.click()
 page.locator('#login').wait_for(state='visible')
 return page


def fill_shift_datetime(form,name,value):
 """Enter an exact scheduled time through the date/hour/minute controls."""
 date,clock=value.split('T');hour,minute=map(int,clock[:5].split(':'))
 field=form.locator('[data-shift-time="'+name+'"]')
 if field.locator('[data-time-mode]').count() and not field.locator('[data-time-hour]').is_visible():
  field.locator('[data-time-mode]').click()
 field.locator('[data-time-hour]').fill(str(hour%12 or 12))
 field.locator('[data-time-minute]').fill(str(minute))
 field.locator('[data-time-period]').select_option('PM' if hour>=12 else 'AM')
 field.locator('[data-time-date]').fill(date)

def office_setting(page, action):
 """Find a permitted setting through the visible category and group controls."""
 from playwright.sync_api import expect
 search=page.locator('#officeSettingsSearch')
 menu=page.locator('#mobileAppDock').get_by_role('button',name='Menu',exact=True)
 page.locator('#officeSettingsSearch:visible, #mobileAppDock:visible [aria-controls=officeNav]').first.wait_for(state='visible')
 if not search.is_visible():menu.click()
 search.wait_for(state='visible')
 info=page.evaluate("""action=>{action=officeNavigationAliases[action]||action;
 const group=officeNavigationGroups.find(g=>g.actions.includes(action));
 return {action,group:group?.id,section:group?.section,allowed:officeMenuCards().some(c=>c.action===action)};}""",action)
 target=page.locator('#officeTiles [data-office-action="'+info['action']+'"]')
 if not info['allowed'] or target.is_visible():return target
 page.locator('#officeNav [data-office-section="'+info['section']+'"]').click()
 page.locator('#officeGroups [data-office-group="'+info['group']+'"]').click()
 expect(target).to_be_visible()
 return target


def wait_for_pos_save(page):
 """Wait for a serial checkout action and its server refresh to finish."""
 for _ in range(100):
  if page.evaluate('!posBusy && !posPending && !flowProductStarting'):return
  page.wait_for_timeout(50)
 raise AssertionError('The checkout action did not finish saving and refreshing.')


def open_checkout(page,touch=False,acknowledge_missing_printer=True):
 """Payment-focused checks decline the default voluntary donation prompt."""
 if acknowledge_missing_printer and not getattr(page,'_receipt_notice_handler',False):
  page.add_locator_handler(page.locator('#receiptNoPrinterOkay'),lambda button:button.click())
  page._receipt_notice_handler=True
 button=page.locator('#posPayNow')
 button.tap() if touch else button.click()
 page.locator('.roundupDialog,#checkoutPaymentForm').first.wait_for(state='visible')
 if page.locator('.roundupDialog').is_visible():
  before=page.evaluate('JSON.stringify(posCurrent)')
  no=page.locator('#checkoutRoundupNo');no.tap() if touch else no.click()
  page.locator('#checkoutPaymentForm').wait_for(state='visible')
  assert page.evaluate('JSON.stringify(posCurrent)')==before,'Declining a donation must not alter the sale'


def seed_legacy_test_pin(name,pin):
    """Represent a six-digit PIN saved before four-digit-only PIN creation."""
    import server
    with server.connect() as c:
        account=c.execute('SELECT profile_id FROM receipt_profiles WHERE name=?',(name,)).fetchone()[0]
        c.execute('INSERT INTO work_clock_pins VALUES(?,?) ON CONFLICT(account) DO UPDATE SET pin_hash=excluded.pin_hash',(account,server.clock_pin_hash(c,pin)))
