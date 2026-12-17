import unittest
from unittest.mock import patch
import server
from test_update_coordination import CoordinatorFixture


class StaffPinChange(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture()
        self.addCleanup(self.f.close)
        self.client=self.f.client('p')
        self.changes=patch.object(server,'PIN_CHANGES',{})
        self.changes.start()
        self.addCleanup(self.changes.stop)
        with server.connect() as c:
            for name,pin in [('Employee','123456'),('Second','4321')]:
                c.execute('INSERT INTO work_clock_pins SELECT profile_id,? FROM receipt_profiles WHERE name=?',
                          (server.clock_pin_hash(c,pin),name))
            c.commit()

    def setup_pin(self,action,pin,challenge=''):
        return self.f.call('staff-pin-setup',dict(action=action,pin=pin,challenge=challenge),self.client)

    def test_replace(self):
        paths=['ops-pin-login','pos-pin-login','workforce/quick/login']
        for path in paths:
            self.assertEqual(self.f.call(path,dict(pin='123456'),self.client)[0],403)
        self.assertEqual(self.setup_pin('verify_old','4321')[0],400)
        self.assertEqual(self.setup_pin('verify_old','000000')[0],403)
        token=self.setup_pin('verify_old','123456')[1]['challenge']
        self.assertFalse(server.CLOCK_SESSIONS)
        self.assertFalse(any(x['name']=='Employee' for x in server.SESSIONS.values()))
        for bad in ['123456','4321','012']:
            self.assertEqual(self.setup_pin('replace_old',bad,token)[0],400)
        self.assertEqual(self.setup_pin('replace_old','0123',token)[0],200)
        self.assertEqual(self.setup_pin('replace_old','5555',token)[0],403)
        self.assertEqual(self.setup_pin('verify_old','123456')[0],403)
        for path in paths:
            self.assertEqual(self.f.call(path,dict(pin='0123'),self.client)[0],200)
        self.assertEqual(self.f.call(paths[0],dict(pin='4321'),self.client)[0],200)

    def test_expiry_and_admin_reset(self):
        token=self.setup_pin('verify_old','123456')[1]['challenge']
        next(iter(server.PIN_CHANGES.values()))['until']=0
        self.assertEqual(self.setup_pin('replace_old','1111',token)[0],403)
        token=self.setup_pin('verify_old','123456')[1]['challenge']
        self.assertEqual(self.f.call('admin/clock-pin',dict(name='Employee',pin='7654'))[0],200)
        self.assertEqual(self.setup_pin('replace_old','1111',token)[0],403)
        self.assertEqual(self.f.call('ops-pin-login',dict(pin='7654'),self.client)[0],200)
