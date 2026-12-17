import hmac,json,os,time,unittest,urllib.request
from unittest.mock import patch
import server
import test_retail_workflows
from test_ui_helpers import clock_in_test_user

class StaffAlerts(unittest.TestCase):
    def setUp(self):
        self.shop=test_retail_workflows.WorkflowTests()
        self.shop.setUp()
        self.addCleanup(self.shop.tearDown)
        self.f=self.shop.f
        mock=patch.object(server,'mobiz_service')
        self.sms=mock.start().return_value
        self.addCleanup(mock.stop)
        self.sms.send.return_value={'accepted':True}
        with server.connect() as c:
            c.execute("""INSERT OR REPLACE INTO office_user_details SELECT profile_id,1,?
                         FROM receipt_profiles WHERE name='Admin'""",(json.dumps({'phone':'2285550100'}),))
        self.assertEqual(self.f.call('profile/text-alerts')[1]['topics'],[])

    def choose(self,*topics):
        code,result=self.f.call('profile/text-alerts',dict(phone='+12285550100',topics=topics))
        self.assertEqual(code,200,result)
        self.assertEqual(result['topics'],list(topics))

    def test_pickup(self):
        self.choose('pickup')
        self.f.call('admin/permissions',dict(name='Employee',can_create=False,see_requests=True))
        person=clock_in_test_user(self.f.call,'Employee')
        self.assertEqual(self.f.call('profile/text-alerts',dict(topics=['counter']),person)[0],403)
        for kind in ['Delivery','Pickup']:
            code,result=self.f.call('save',dict(customer='Sample',type=kind,status='Requested'),person)
            self.assertEqual(code,200,result)
        self.assertTrue(server.staff_alert_process_one())
        self.assertFalse(server.staff_alert_process_one())
        self.sms.send.assert_called_once_with(dict(phone='+12285550100',message=server.STAFF_ALERTS['pickup']))

    def test_shirts(self):
        self.choose('counter')
        shop=self.shop
        item=shop.product('Blue tee',taxable=False,rules=dict(store_id='print-shop',shirt=dict(color='Blue',sizes=['M'],category='Custom',image='',listed=False)))
        cart=shop.add(shop.cart(),item,choices={'size':'M','print':'front'})
        self.assertFalse(server.staff_alert_process_one())
        shop.ok('cash',cart=cart['id'],revision=cart['revision'],tender=5000)
        self.assertTrue(server.staff_alert_process_one())
        self.sms.send.assert_called_once_with(dict(phone='+12285550100',message=server.STAFF_ALERTS['counter']))
        self.assertFalse(server.staff_alert_process_one())

    @patch.dict(os.environ,PRINT_ORDER_ALERT_SECRET='x'*32)
    def test_web(self):
        self.choose('website')
        stamp=int(time.time())
        def notify(signature):
            req=urllib.request.Request(f'http://127.0.0.1:{self.f.port}/api/print-shop/paid-shirt',
                 data=json.dumps(dict(timestamp=stamp,order_id='abc')).encode(),
                 headers={'X-Dispatch':'1','Content-Type':'application/json','X-Order-Signature':signature})
            try:
                with urllib.request.urlopen(req) as r:return r.status
            except urllib.error.HTTPError as e:return e.code
        self.assertEqual(notify('wrong'),403)
        self.assertFalse(server.staff_alert_process_one())
        for i in range(2):
            self.assertEqual(notify(hmac.digest(b'x'*32,f'paid-shirt:{stamp}:abc'.encode(),'sha256').hex()),200)
        self.assertTrue(server.staff_alert_process_one())
        self.assertFalse(server.staff_alert_process_one())
        self.sms.send.assert_called_once_with(dict(phone='+12285550100',message=server.STAFF_ALERTS['website']))

    def test_opt_out_and_change_number(self):
        self.choose('counter')
        with server.connect() as c:
            server.staff_alert_enqueue(c,'counter',1)
            server.staff_alert_enqueue(c,'pickup',1)
        self.choose()
        self.assertFalse(server.staff_alert_process_one())
        self.choose('counter')
        with server.connect() as c:
            server.staff_alert_enqueue(c,'counter',2)
            c.execute("UPDATE office_user_details SET body='{}'")
        self.assertTrue(server.staff_alert_process_one())
        self.sms.send.assert_not_called()

    def test_no_retries_or_training(self):
        self.choose('counter')
        with server.connect() as c:
            server.print_ticket_save(c,{'training':True},99)
        self.assertFalse(server.staff_alert_process_one())
        with server.connect() as c:
            server.staff_alert_enqueue(c,'counter',101)
            server.staff_alert_enqueue(c,'counter',101)
        self.sms.send.side_effect=TimeoutError()
        self.assertTrue(server.staff_alert_process_one())
        self.assertFalse(server.staff_alert_process_one())
        self.sms.send.assert_called_once()
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM staff_text_outbox').fetchone()[0],'unknown')

    def test_profile_and_access(self):
        self.assertEqual(self.f.call('profile/text-alerts',dict(phone='+12285550101',topics=['pickup']))[0],409)
        self.choose('counter')
        with server.connect() as c:
            server.staff_alert_enqueue(c,'counter',102)
            c.execute("UPDATE users SET admin=0 WHERE name='Admin'")
        self.assertTrue(server.staff_alert_process_one())
        self.sms.send.assert_not_called()
