"""Order-only workstation, using a temporary Operations database."""
import unittest
from unittest.mock import patch
import server
from test_update_coordination import CoordinatorFixture


def setup_display(f):
    status,role=f.call('roles',dict(name='Print station',grants={'manage_print_orders':True,
        'use_ops_without_clocking_in':True},ops_pages=['printorders']))
    assert status==200,role
    assert f.call('admin/user-role',dict(name='Employee',role_id=role['id']))[0]==200


def sample_order():
    import json
    with server.connect() as c:
        c.execute("""INSERT INTO web_print_requests(request_key,digest,created,items,contact)
                     VALUES('test','sample',?,?,?)""",(server.dt.datetime.now().isoformat(),
                     json.dumps([dict(name='Volunteer T-shirt / Navy / L',quantity=2,cents=3000)]),
                     json.dumps(dict(name='Test customer',phone='555-0100',notes='Two shirts'))))


class PrintManagerTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture()
        self.addCleanup(self.f.close)
        self.client=self.f.client('m')
        self.client[0].addheaders=[('X-Print-Manager','1')]

    def call(self,path,data=None,status=200):
        code,body=self.f.call(path,data,self.client)
        self.assertEqual(code,status,(path,body))
        return body

    def login(self,status=200):
        self.call('login',dict(name='Employee',password='testpassword',print_manager=True),status)

    def test_scope_and_exit(self):
        self.login(403)
        setup_display(self.f)
        self.login()
        self.assertEqual(self.call('print-orders')['orders'],[])
        self.call('print-orders?history=1')
        self.call('roles',status=401)
        self.call('print-orders',dict(id=123,stage=1,revision=0,returns=0),409)
        self.call('print-orders/exit',{})
        self.call('print-orders',status=401)

    def test_renewal_revocation_and_upgrade(self):
        setup_display(self.f)
        self.login()
        with server.connect() as c:c.execute('UPDATE print_manager_sessions SET expires=?',(server.time.time()+30,))
        self.call('print-orders')
        with server.connect() as c:
            self.assertGreater(c.execute('SELECT expires FROM print_manager_sessions').fetchone()[0],server.time.time()+80000)
            c.execute("DELETE FROM user_roles WHERE name='Employee'")
        self.call('print-orders',status=403)
        self.call('print-orders',status=401)

    def test_order_changes_are_shared(self):
        setup_display(self.f)
        sample_order()
        self.login()
        self.assertEqual(self.call('print-orders/detail',dict(request=1))['name'],'Test customer')
        for stage in (1,2,3):
            self.call('print-orders',dict(request=1,revision=stage-1,stage=stage))
        self.assertEqual(self.f.call('print-orders?history=1')[1]['orders'][0]['stage'],3)

    def test_view_only_and_hidden_page(self):
        sample_order()
        grants=dict(view_print_orders=True,use_ops_without_clocking_in=True)
        role=dict(name='Viewer',grants=grants,ops_pages=['printorders'])
        role['id']=self.f.call('roles',role)[1]['id']
        self.f.call('admin/user-role',dict(name='Employee',role_id=role['id']))
        self.login()
        ops=self.f.client('b')
        self.f.call('login',dict(name='Employee',password='testpassword'),ops)
        self.assertEqual([o['id'] for o in self.f.call('account/landing',client=ops)[1]['options']],['printorders'])
        for client in (ops,self.client):
            status,board=self.f.call('print-orders',client=client)
            self.assertEqual(status,200)
            self.assertFalse(board['can_manage'])
            self.assertEqual(len(board['orders']),1)
            self.assertEqual(self.f.call('print-orders/detail',dict(request=1),client)[0],403)
            self.assertEqual(self.f.call('print-orders',dict(request=1,revision=0,stage=1),client)[0],403)
        grants['manage_print_orders']=True
        role['ops_pages']=[]
        self.assertEqual(self.f.call('roles',role)[0],200)
        for client in (ops,self.client):
            self.assertEqual(self.f.call('print-orders',client=client)[0],403)
        self.login(403)

    def test_version_change(self):
        self.call('login',dict(name='Admin',password='testpassword',print_manager=True))
        self.call('print-orders')
        self.call('roles',status=401)
        with patch.object(server.updater,'current',return_value='future'):
            self.call('print-orders',status=401)
