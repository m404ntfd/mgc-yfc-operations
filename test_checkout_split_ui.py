"""Exercise real cashier/customer browser flows against an isolated server."""
import json,os,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_update_coordination import CoordinatorFixture

def run():
 f=CoordinatorFixture();out=Path('output/preview/split-checkout');out.mkdir(parents=True,exist_ok=True)
 def post(action,**data):
  code,result=f.call('pos/'+action,dict(data,request=uuid.uuid4().hex));assert code==200,(action,result);return result
 try:
  post('settings',store='Thrift Mart · SAMPLE',tax_bps=0,confirmed=True)
  policy=f.call('pos/policies')[1]['policy'];post('policies-save',**dict(policy,cash_rounding='nearest5'))
  settings=f.call('pos/checkout-settings')[1]['settings'];settings.update(receipt_reset_seconds=300,presets=[dict(id='member',name='Member savings',mode='discount',scope='transaction',kind='percent',value=1000)])
  post('checkout-settings-save',**settings)
  products=[post('product-save',name=name,category='Household',price=price,taxable=False)['ids'][0] for name,price in [('Sample housewares',1237),('Sample book',1000)]]
  account=post('account-create',name='Sample Customer Credit',kind='customer',contact='Sample Customer')['account']
  post('account-adjust',account=account['id'],account_revision=account['revision'],amount=10000,direction='add',reason='Sample credit')
  device='a'*32;terminal=post('terminal-save',name='Sample register',device=device,enabled=True)['id']
  post('terminal-options-save',terminal=terminal,revision=0,printer='')
  post('store-display-save',store_id='thrift-mart',revision=0,enabled=True,welcome='Welcome to Thrift Mart',thanks='Thank you!')
  display=f.call('pos/terminal-options?device='+device)[1]['display_path']
  info=dict(app='pos',device=device,version='1.28.0',configured=True,nonce='b'*64,computer=dict(id='c'*32,hostname='SAMPLE-PC',macs=[],os='Windows fixture'))
  assert f.call('computers/self',info)[0]==200
  assert f.call('computers/register',dict(id='c'*32,revision=0,name='Sample register',role='pos',app='pos',device=device))[0]==200
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
   ctx=browser.new_context(viewport=dict(width=1920,height=1080),has_touch=True,reduced_motion='reduce')
   ctx.add_init_script('window.fixtureInfo='+json.dumps(info)+';window.pywebview={api:{kiosk_info:async()=>window.fixtureInfo,terminal_info:async()=>window.fixtureInfo}};')
   origin=f'http://127.0.0.1:{f.port}';ctx.request.post(origin+'/api/login',data=dict(name='Admin',password='testpassword'),headers={'X-Dispatch':'1'})
   p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   customer=browser.new_context(viewport=dict(width=1920,height=1080),has_touch=True,reduced_motion='reduce').new_page();customer.on('pageerror',lambda e:errors.append(str(e)))
   customer.goto(origin+display);p.goto(origin+'/pos?kiosk=1');expect(p.locator('#nativeTerminalStatus')).to_contain_text('Registered')
   expect(p.locator('#linkReservations')).to_contain_text('Store Ops')
   def settle():p.wait_for_function('()=>!posBusy&&!posPending&&!writeCount&&!flowProductStarting')
   def add(i):p.locator('[data-pos-product="'+products[i]+'"]').tap();settle()
   def enter(digits):p.locator('#checkoutTender').click();p.locator('#checkoutTender').press('Control+A');p.locator('#checkoutTender').press_sequentially(digits)
   def complete():
    p.locator('#checkoutComplete').tap();expect(p.locator('#receiptNoPrinterOkay')).to_be_visible();p.locator('#receiptNoPrinterOkay').tap()
   add(0);p.locator('#posPayNow').tap();expect(customer.locator('#customerRoundup')).to_be_visible(timeout=12000)
   customer.screenshot(path=str(out/'customer-roundup.png'))
   customer.locator('#customerRoundupNo').tap();expect(p.locator('#checkoutPaymentForm')).to_be_visible(timeout=12000)
   expect(p.locator('#checkoutTender')).to_be_focused();expect(p.locator('#checkoutDue')).to_have_text('$12.35')
   p.locator('[data-method=credit]').tap();expect(p.locator('#checkoutAccountList')).to_be_visible()
   p.locator('#checkoutAccountSearch').fill('Sample Customer');p.locator('[data-credit-account]').tap()
   p.screenshot(path=str(out/'store-credit-picker.png'));p.locator('#checkoutAccountOkay').tap()
   expect(p.locator('#checkoutAccountName')).to_contain_text('Sample Customer Credit');expect(p.locator('#checkoutDue')).to_have_text('$12.37')
   p.locator('#checkoutAccountChange').tap();expect(p.locator('#checkoutAccountList [aria-selected=true]')).to_contain_text('Sample Customer Credit');p.locator('#checkoutAccountCancel').tap();expect(p.locator('#checkoutAccountName')).to_contain_text('Sample Customer Credit')
   enter('500');p.locator('#checkoutComplete').tap();expect(p.locator('#checkoutApplied')).to_contain_text('Payment recorded: $5.00')
   expect(customer.locator('#appliedPayments')).to_contain_text('Store credit',timeout=12000);expect(customer.locator('#balanceDue')).to_have_text('$7.35')
   def lost(route):route.fetch();route.abort();p.unroute('**/api/pos/cash',lost)
   p.route('**/api/pos/cash',lost);enter('300');p.locator('#checkoutComplete').tap();expect(p.locator('.checkoutDialog .flowError')).not_to_be_empty()
   p.reload();expect(p.locator('#nativeTerminalStatus')).to_contain_text('Registered');p.wait_for_function('()=>posCurrent?.payments?.length===2&&!sessionStorage.getItem("retail-save:"+user.name+":cash")');expect(p.locator('#checkoutRecovery')).to_have_count(0)
   p.locator('#posPayNow').tap();expect(p.locator('#checkoutPaymentForm')).to_be_visible()
   expect(p.locator('#checkoutDue')).to_have_text('$4.35');expect(p.locator('#posCart')).to_contain_text('Cash applied')
   p.screenshot(path=str(out/'partial-payment.png'));customer.screenshot(path=str(out/'customer-partial-payments.png'))
   # Persisted partials can be closed and resumed, with no second round-up prompt.
   p.locator('#checkoutCancel').tap();expect(p.locator('#checkoutPaymentForm')).to_have_count(0);p.locator('#posPayNow').tap();expect(p.locator('#checkoutPaymentForm')).to_be_visible()
   enter('500');complete();expect(customer.locator('#completedChange')).to_have_text('$0.65',timeout=12000)
   assert customer.locator('#completedChange').evaluate('(e)=>parseFloat(getComputedStyle(e).fontSize)')>=64
   customer.screenshot(path=str(out/'customer-completed.png'))
   sale=p.evaluate('posLastReceipt');assert (sale['store_credit'],sale['cash_paid'],sale['cash_rounding'],sale['change'])==(500,735,-2,65),sale
   p.locator('.receiptBack').click();add(0);add(1);p.locator('#flowAdjust').click();p.locator('[data-checkout-preset=member]').click();settle()
   expect(p.locator('#posCart')).to_contain_text('Transaction discount: saved')
   p.locator('#posPayNow').click();expect(customer.locator('#customerRoundup')).to_be_visible(timeout=12000);customer.locator('#customerRoundupYes').tap();expect(p.locator('#checkoutPaymentForm')).to_be_visible(timeout=12000)
   expect(p.locator('#checkoutTender')).to_be_focused();expect(p.locator('#checkoutDue')).to_have_text('$21.00')
   expect(customer.locator('#customerRoundup')).to_be_hidden(timeout=12000)
   expect(customer.locator('#discountTotal')).to_have_text('−$2.24',timeout=12000);expect(customer.locator('#lines')).to_contain_text('Transaction discount: saved')
   assert p.evaluate('posCurrent.lines.filter(l=>l.donation).length')==1
   p.screenshot(path=str(out/'discounted-payment.png'));customer.screenshot(path=str(out/'customer-discounts.png'))
   for width,height in [(1366,768),(1024,768)]:
    p.set_viewport_size(dict(width=width,height=height));assert p.locator('.checkoutDialog').last.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
    p.screenshot(path=str(out/f'payment-{width}.png'))
   p.locator('[data-tender=exact]').click();complete()
   assert not errors,errors
   print('PASS: touch consent, focus, cash rounding, account search, partials, resume, completed change, discounts and responsive payment layouts.')
   browser.close()
 finally:f.close()

if __name__=='__main__':run()
