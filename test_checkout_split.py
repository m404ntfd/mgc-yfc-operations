"""Isolated split-tender accounting and customer consent regressions."""
import json,unittest,uuid,time
from unittest.mock import patch
import server
from test_retail_workflows import WorkflowTests


class SplitPaymentTests(unittest.TestCase):
    setUp=WorkflowTests.setUp
    tearDown=WorkflowTests.tearDown
    post=WorkflowTests.post
    ok=WorkflowTests.ok
    product=WorkflowTests.product
    cart=WorkflowTests.cart
    add=WorkflowTests.add

    def account(self,name='Sample account',amount=3000):
        a=self.ok('account-create',kind='customer',name=name,contact='')['account']
        return self.ok('account-adjust',account=a['id'],account_revision=a['revision'],amount=amount,direction='add',reason='Test funds')['account']

    def pay(self,cart,amount,account=None,**extra):
        return self.ok('credit' if account else 'cash',cart=cart['id'],revision=cart['revision'],partial=True,
            tender=0 if account else amount,**(dict(account=account['id'],account_revision=account['revision'],amount=amount) if account else {}),**extra)

    def rounding(self):
        policy=self.f.call('pos/policies')[1]['policy'];self.ok('policies-save',**dict(policy,cash_rounding='nearest5'))

    def test_cash_then_credit_and_cash_rounding_final_only(self):
        self.rounding();a=self.account();cart=self.add(self.cart(),self.product(price=1002,taxable=False))
        first=self.pay(cart,333);cart=first['cart'];self.assertEqual(first['remaining'],669)
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM pos_sales').fetchone()[0],0)
            self.assertEqual(server.checkout_amounts(cart)['cash_due'],670)
        sale=self.pay(cart,669,a)['sale']
        self.assertEqual((sale['total'],sale['cash_paid'],sale['store_credit'],sale['cash_rounding'],sale['change']),(1002,333,669,0,0))
        cart=self.add(self.cart(),self.product(price=1002,taxable=False));cart=self.pay(cart,333)['cart'];sale=self.pay(cart,1000)['sale']
        self.assertEqual((sale['cash_paid'],sale['cash_rounding'],sale['change']),(1003,1,330))
        self.assertEqual(sum(p['amount'] for p in sale['payments']),sale['total']+sale['cash_rounding'])

    def test_credit_is_debited_immediately_retry_is_exactly_once_and_sale_links_history(self):
        a=self.account();cart=self.add(self.cart(),self.product())
        args=dict(cart=cart['id'],revision=cart['revision'],partial=True,tender=0,account=a['id'],account_revision=a['revision'],amount=400,request=uuid.uuid4().hex)
        first=self.f.call('pos/credit',args);self.assertEqual(first[0],200,first);self.assertEqual(self.f.call('pos/credit',args),first)
        current=self.f.call('pos/account?id='+str(a['id']))[1];self.assertEqual(current['account']['balance'],2600)
        self.assertEqual(len(current['history']),2)
        self.assertEqual(self.f.call('pos/checkout-payment-status?request='+args['request'])[1]['result'],first[1])
        sale=self.pay(first[1]['cart'],1000)['sale']
        history=self.f.call('pos/account?id='+str(a['id']))[1]['history'];self.assertEqual(history[0]['sale'],sale['id'])
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM retail_checkout_payments').fetchone()[0],2)
            with self.assertRaises(Exception):c.execute('DELETE FROM retail_checkout_payments')
            with self.assertRaises(Exception):c.execute('UPDATE pos_credit_ledger SET amount=0')

    def test_partial_sale_edits_void_and_stale_payments_are_blocked_hold_survives(self):
        product=self.product();cart=self.add(self.cart(),product);old=cart
        cart=self.pay(cart,100)['cart']
        for path,data in [('discard',dict(reason='Test')),('add',dict(product=product['id'],quantity=1)),('quantity',dict(index=0,quantity=3)),('thrift-donation',dict(amount=100)),('adjustment-request',dict(mode='discount',amount=50,reason='Test',index=None))]:
            self.assertEqual(self.post(path,cart=cart['id'],revision=cart['revision'],**data)[0],409,path)
        self.assertEqual(self.post('cash',cart=old['id'],revision=old['revision'],partial=True,tender=100)[0],409)
        cart=self.ok('hold',cart=cart['id'],revision=cart['revision'])['cart']
        cart=self.ok('resume',cart=cart['id'],revision=cart['revision'])['cart']
        self.assertEqual(server.checkout_paid(cart),100)
        self.assertEqual(len(self.pay(cart,1000)['sale']['payments']),2)

    def test_multiple_credit_accounts_full_and_partial_refunds_restore_correct_balances(self):
        a=self.account('One');b=self.account('Two');cart=self.add(self.cart(),self.product(price=1000,taxable=False))
        cart=self.pay(cart,300,a)['cart'];cart=self.pay(cart,500,b)['cart'];sale=self.pay(cart,200)['sale']
        policy=self.f.call('pos/policies')[1]['policy']
        refund=self.ok('refund',sale=sale['id'],policy_revision=policy['revision'],refund_revision=0,lines=[dict(index=0,quantity=1)],reason='Test return',confirmed=True)['refund']
        self.assertEqual((refund['cash'],refund['store_credit']),(200,800))
        for account in [a,b]:self.assertEqual(self.f.call('pos/account?id='+str(account['id']))[1]['account']['balance'],3000)
        self.assertEqual(len(refund['credit_refunds']),2)

    def test_rollback_after_credit_debit_leaves_no_partial_payment(self):
        a=self.account();cart=self.add(self.cart(),self.product())
        with patch.object(server,'retail_save_cart',side_effect=server.Problem('Simulated storage failure',503)):
            self.assertEqual(self.post('credit',cart=cart['id'],revision=cart['revision'],partial=True,account=a['id'],account_revision=a['revision'],amount=300,tender=0)[0],503)
        self.assertEqual(self.f.call('pos/account?id='+str(a['id']))[1]['account']['balance'],3000)
        with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM retail_checkout_payments').fetchone()[0],0)

    def test_shift_carries_partly_paid_cart_and_counts_payments_once(self):
        device='a'*32;terminal=self.ok('terminal-save',name='Sample register',device=device,enabled=True)['id']
        cart=self.add(self.cart(device=device),self.product())
        cart=self.pay(cart,400,device=device)['cart']
        with server.connect() as c:
            shift=dict(c.execute('SELECT * FROM retail_register_shifts WHERE terminal=?',(terminal,)).fetchone())
            self.assertEqual(server.shifts_report(c,shift['id'])['cash'],400)
            server.shifts_close(c,shift,'System',True,shift['deadline']+1);c.commit()
            self.assertEqual(c.execute('SELECT status FROM pos_carts WHERE id=?',(cart['id'],)).fetchone()[0],'open')
            self.assertEqual(server.shifts_report(c,shift['id'])['voided'],0)
        sale=self.pay(cart,700,device=device)['sale']
        with server.connect() as c:
            reports=[server.shifts_report(c,r[0]) for r in c.execute('SELECT id FROM retail_register_shifts')]
            self.assertEqual(sum(r['cash'] for r in reports),1100)
            self.assertEqual(sum(r['sales_total'] for r in reports),1100)

    def test_drawer_counts_partial_cash_before_and_after_completion_once(self):
        device='d'*32;terminal=self.ok('terminal-save',name='Drawer register',device=device,enabled=True)['id']
        programs=self.f.call('pos/programs')[1]['programs'];self.ok('programs-save',**dict(programs,drawers=True))
        drawer=self.ok('drawer-open',terminal=terminal,opening=5000)['drawer']
        cart=self.add(self.cart(device=device),self.product(price=1000,taxable=False))
        cart=self.pay(cart,400,device=device)['cart']
        with server.connect() as c:self.assertEqual(server.stores_drawer(c,drawer['id'])['expected'],5400)
        self.pay(cart,1000,device=device)
        with server.connect() as c:self.assertEqual(server.stores_drawer(c,drawer['id'])['expected'],6000)

    def test_deposit_reserves_one_off_stock_and_failed_finalization_keeps_deposit(self):
        settings=self.f.call('pos/thrift-config')[1]['settings'];self.ok('thrift-settings',**dict(settings,tags=[dict(name='Blue',color='#2255aa',bps=0,**{'from':'','to':''},days=list(range(7)),categories=[])]))
        item=self.ok('thrift-intake-create',name='Sample table',category='Furniture',price=2000,taxable=False,tag='Blue')['item']
        first=self.ok('add',cart=self.cart()['id'],revision=1,product=item['product'],quantity=1)['cart']
        second=self.ok('add',cart=self.cart()['id'],revision=1,product=item['product'],quantity=1)['cart']
        first=self.pay(first,500)['cart']
        self.assertEqual(self.post('cash',cart=second['id'],revision=second['revision'],tender=2000)[0],409)
        with patch.object(server,'thrift_sale_saved',side_effect=server.Problem('Simulated finalization failure',503)):
            self.assertEqual(self.post('cash',cart=first['id'],revision=first['revision'],partial=True,tender=1500)[0],503)
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM retail_checkout_payments').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM pos_sales').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT status FROM thrift_intake WHERE id=?',(item['id'],)).fetchone()[0],'available')
        self.assertEqual(self.pay(first,1500)['sale']['total'],2000)

    def test_small_cash_rounddown_and_overdraw_credit_validation(self):
        self.rounding();cart=self.add(self.cart(),self.product(price=1002,taxable=False))
        cart=self.pay(cart,1000)['sale'];self.assertEqual(cart['cash_rounding'],-2)
        a=self.account(amount=100);cart=self.add(self.cart(),self.product())
        for amount in [0,101,True,-1]:
            self.assertEqual(self.post('credit',cart=cart['id'],revision=cart['revision'],partial=True,tender=0,account=a['id'],account_revision=a['revision'],amount=amount)[0],400)
        self.assertEqual(self.f.call('pos/account?id='+str(a['id']))[1]['account']['balance'],100)

    def test_training_partials_do_not_move_real_credit_inventory_or_sales(self):
        a=self.account();product=self.product();self.ok('training-mode',enabled=True,revision=0)
        cart=self.add(self.cart(),product);cart=self.pay(cart,400,a)['cart'];sale=self.pay(cart,700)['sale']
        self.assertTrue(sale['training']);self.assertTrue(sale['id'].startswith('T'))
        self.assertEqual(self.f.call('pos/account?id='+str(a['id']))[1]['account']['balance'],3000)
        with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM pos_sales').fetchone()[0],0)

    def test_discount_breakdown_includes_tag_and_transaction_allocation(self):
        p=self.product(price=1000,taxable=False);cart=self.add(self.cart(),p);cart=self.add(cart,p)
        cart=self.ok('adjustment-request',cart=cart['id'],revision=cart['revision'],mode='discount',amount=300,index=None,reason='Sale discount')['cart']
        amounts=server.checkout_amounts(cart)
        self.assertEqual((amounts['subtotal'],amounts['discount'],amounts['total']),(2000,300,1700))
        self.assertEqual([l['discount'] for l in amounts['lines']],[150,150])
        self.assertEqual(amounts['lines'][0]['discounts'][0]['label'],'Transaction discount')

    def test_customer_choice_is_scoped_expiring_and_first_answer_wins(self):
        self.ok('customer-settings-save',kind='display',revision=0,enabled=True,welcome='Welcome',thanks='Thanks')
        cart=self.add(self.cart(),self.product(price=1237,taxable=False));token=self.ok('display-pair')['token']
        code,_=self.f.call('pos/display-state',dict(token=token,cart=cart['id'],roundup=dict(revision=cart['revision'])))
        self.assertEqual(code,200)
        with server.connect() as c:
            choice=dict(cart=cart['id'],revision=cart['revision'],yes=True)
            self.assertTrue(server.checkout_customer_choice(c,token,choice)['yes'])
            self.assertTrue(server.checkout_customer_choice(c,token,dict(choice,yes=False))['yes'])
            with self.assertRaises(server.Problem):server.checkout_customer_choice(c,'wrong-token',choice)
        result=self.ok('checkout-roundup-answer',cart=cart['id'],revision=cart['revision'],yes=False)
        self.assertTrue(result['roundup_yes']);self.assertEqual(result['cart']['total'],1300)
        self.assertEqual(len([l for l in result['cart']['lines'] if l.get('donation')]),1)
        with server.connect() as c:
            with self.assertRaises(server.Problem):server.checkout_customer_choice(c,token,choice)


if __name__=='__main__':unittest.main()
