"""Public mobile presentation policy and authorized, revision-checked changes."""
import unittest
import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import clock_in_test_user,seed_legacy_test_pin


class MobileExperienceTests(unittest.TestCase):
 def setUp(self):self.f=CoordinatorFixture()
 def tearDown(self):self.f.close()
 def test_defaults_permissions_revision_and_existing_data(self):
  guest=self.f.client('guest')
  self.assertEqual(self.f.call('mobile-settings',client=guest),(200,{'revision':0,'intro_enabled':False}))
  self.assertFalse(self.f.call('session',client=guest)[1]['mobile_settings']['intro_enabled'])
  self.assertEqual(self.f.call('mobile-settings',{'revision':0,'intro_enabled':True},guest)[0],401)
  employee=clock_in_test_user(self.f.call,'Employee')
  self.assertEqual(self.f.call('mobile-settings',{'revision':0,'intro_enabled':True},employee)[0],403)
  seed_legacy_test_pin('Employee','004299')
  with server.connect() as c:
   tables=['users','receipt_profiles','work_periods','work_breaks','jobs','work_clock_pins','pos_sales']
   before={t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in tables}
  self.assertEqual(self.f.call('mobile-settings',{'revision':0,'intro_enabled':True}),(200,{'revision':1,'intro_enabled':True}))
  self.assertEqual(self.f.call('mobile-settings',{'revision':0,'intro_enabled':False})[0],409)
  for invalid in ['yes',1,None]:self.assertEqual(self.f.call('mobile-settings',{'revision':1,'intro_enabled':invalid})[0],400)
  self.assertTrue(self.f.call('session',client=guest)[1]['mobile_settings']['intro_enabled'])
  self.assertEqual(self.f.call('mobile-settings',{'revision':1,'intro_enabled':False})[0],200)
  with server.connect() as c:self.assertEqual(before,{t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in tables})


if __name__=='__main__':unittest.main()
