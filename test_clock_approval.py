"""Clock-in approvals against isolated shifts and simulated manager phones."""
import datetime as dt
import json
import re
import time
import unittest
from unittest.mock import Mock,patch
import server
from test_update_coordination import CoordinatorFixture


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture()
        self.addCleanup(self.f.close)
        self.sender=Mock()
        self.sender.send.return_value={'accepted':True}
        for mock in (patch.object(server,'mobiz_service',return_value=self.sender),patch.object(server,'CLOCK_APPROVALS',{})):
            mock.start()
            self.addCleanup(mock.stop)
        self.client=self.f.client('z')
        self.f.call('login',dict(name='Employee',password='testpassword'),self.client)
        with server.connect() as c:
            self.employee=server.work_assignment_target(c,'Employee')
            self.admin=server.work_assignment_target(c,'Admin')
            c.execute('INSERT OR REPLACE INTO office_user_details VALUES(?,1,?)',(self.admin,json.dumps(dict(phone='2285550100'))))
        self.assignment=dict(name='Admin',jobs=[],sites=[],primary_site=None,primary_job='',require_location=False,approval_manager=True)
        self.assertEqual(self.f.call('workforce/assignment',self.assignment)[0],200)
        self.path='workforce/clock-approval-settings'
        self.assertEqual(self.f.call(self.path)[1],dict(enabled=0,early=5,valid=15,revision=1,managers=1,ready=True))
        self.settings=dict(enabled=True,early=5,valid=15,revision=1)
        self.assertEqual(self.f.call(self.path,self.settings)[0],200)

    def punch(self,action='in',**kw):
        return self.f.call('workforce/punch',dict(action=action,**kw),self.client)

    def send(self):
        self.assertEqual(self.punch(approval_action='request')[0],200)
        self.assertTrue(server.approval_send_one())
        msg=self.sender.send.call_args.args[0]
        self.assertEqual(msg['phone'],'+12285550100')
        return re.search(r'code ([0-9]{4})',msg['message'])[1]

    def publish(self,start,end):
        week=server.work_week('',dt.date.fromtimestamp(start)).isoformat()
        shifts=[dict(id=1,start=start,end=end,account=self.employee)]
        with server.connect() as c:
            c.execute('INSERT INTO work_publications(week,actor,at,body) VALUES(?,?,?,?)',(week,'Admin','test',json.dumps(shifts)))

    def test_request_verify_once(self):
        status,prompt=self.punch()
        self.assertEqual(status,409)
        self.assertEqual(prompt['approval']['minutes'],15)
        self.assertFalse(server.approval_send_one())
        with patch.object(server.secrets,'randbelow',return_value=7):
            code=self.send()
        self.assertEqual(code,'0007')
        self.assertEqual(self.punch(approval_action='request')[0],200)
        self.assertFalse(server.approval_send_one())
        self.assertEqual(self.punch(approval_action='verify',approval_code='9999')[0],409)
        with server.connect() as c:self.assertIsNone(server.work_open(c,self.employee)[0])
        self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],200)
        for action in ['start_break','end_break','out']:self.assertEqual(self.punch(action)[0],200)
        self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],409)

    def test_limits(self):
        self.assertEqual(self.f.call(self.path,self.settings,self.client)[0],403)
        self.assertEqual(self.f.call(self.path,dict(self.settings,revision=2,valid=0))[0],400)
        self.assertEqual(self.f.call('workforce/punch',dict(action='in',approval_action='request'))[0],400)
        code=self.send()
        for _ in range(5):self.assertEqual(self.punch(approval_action='verify',approval_code='0000' if code!='0000' else '9999')[0],409)
        self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],409)
        server.CLOCK_APPROVALS[self.employee]['expires']=int(time.time())-1
        self.assertIn('expired',self.punch(approval_action='verify',approval_code=code)[1]['error'])

    def test_published_threshold(self):
        now=int(time.time())
        self.publish(now+3600,now+7200)
        self.assertEqual(self.punch()[0],409)
        self.publish(now+300,now+7200)
        self.assertEqual(self.punch()[0],200)
        self.assertFalse(self.sender.send.called)

    def test_location_and_draft(self):
        now=int(time.time())
        with server.connect() as c:
            c.execute("INSERT INTO work_shifts(account,start,end,location,notes) VALUES(?,?,?,'','')",(self.employee,now-60,now+3600))
        self.assertEqual(self.punch()[0],409)
        with patch.object(server,'work_check_location',side_effect=server.Problem('Outside site')):
            self.assertEqual(self.punch(approval_action='request')[0],400)
        self.assertFalse(server.approval_send_one())
        code=self.send()
        with patch.object(server,'work_check_location',side_effect=server.Problem('Outside site')):
            self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],400)
        self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],200)

    def test_failure_and_revocation(self):
        self.sender.send.return_value={'accepted':False}
        code=self.send()
        self.assertEqual(self.punch(approval_action='status')[1]['approval_status'],'failed')
        self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],409)
        self.assertEqual(self.punch(approval_action='request')[0],409)
        self.assertEqual(self.f.call('workforce/assignment',dict(self.assignment,approval_manager=False))[0],200)
        self.assertEqual(self.f.call(self.path)[1]['managers'],0)

    def test_changed_policy_and_overnight(self):
        self.assertEqual(self.f.call(self.path,dict(self.settings,revision=2,valid=9,early=0))[0],200)
        self.assertEqual(self.punch()[1]['approval']['minutes'],9)
        now=int(time.time())
        self.publish(now-3600*2,now+600)
        self.assertEqual(self.punch()[0],200)
        self.assertFalse(self.sender.send.called)

    def test_changed_recipient(self):
        code=self.send()
        self.assertEqual(self.f.call('workforce/assignment',dict(self.assignment,approval_manager=False))[0],200)
        self.assertEqual(self.punch(approval_action='verify',approval_code=code)[0],409)
        with server.connect() as c:self.assertIsNone(server.work_open(c,self.employee)[0])

    def test_independent_time_options(self):
        target=dict(self.assignment,name='Employee')
        del target['approval_manager']
        def options():
            return self.f.call('workforce/assignment?name=Employee')[1]['assignment']
        self.assertTrue(options()['show_on_schedule'])
        self.assertFalse(options()['skip_approval'])
        with server.connect() as c:
            now=int(time.time())
            c.execute("INSERT INTO work_shifts(account,start,end,location,notes) VALUES(?,?,?,'','')",(self.employee,now-60,now+3600))
        self.assertEqual(self.f.call('workforce/assignment',dict(target,show_on_schedule=False))[0],200)
        team=self.f.call('workforce/team')[1]
        self.assertNotIn(self.employee,[p['id'] for p in team['people']])
        self.assertNotIn(self.employee,[s['account'] for s in team['shifts']])
        self.assertEqual(self.punch()[0],409)
        self.assertEqual(self.f.call('workforce/assignment',dict(target,skip_approval=True))[0],200)
        self.assertEqual(self.f.call('workforce/assignment',target)[0],200)
        self.assertFalse(options()['show_on_schedule'])
        self.assertTrue(options()['skip_approval'])
        with patch.object(server,'work_check_location',side_effect=server.Problem('Outside site')):
            self.assertEqual(self.punch()[0],400)
        self.assertEqual(self.punch()[0],200)
        self.assertFalse(server.approval_send_one())
        self.assertEqual(self.f.call('workforce/assignment',dict(target,show_on_schedule=True,skip_approval=False))[0],200)
        team=self.f.call('workforce/team')[1]
        self.assertIn(self.employee,[p['id'] for p in team['people']])
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM work_shifts WHERE account=?',(self.employee,)).fetchone()[0],1)
            self.assertIsNotNone(server.work_open(c,self.employee)[0])
        self.assertEqual(self.punch('out')[0],200)
        self.assertEqual(self.punch()[0],409)

    def test_schedule_manager_cannot_grant_self_exemption(self):
        role=self.f.call('roles',dict(name='Scheduler',grants=dict(manage_staff_schedule=True,use_ops_without_clocking_in=True)))[1]['id']
        self.f.call('admin/user-role',dict(name='Employee',role_id=role))
        target=dict(name='Employee',jobs=[],sites=[],primary_site=None,primary_job='',require_location=False)
        self.assertEqual(self.f.call('workforce/assignment',dict(target,show_on_schedule=False),self.client)[0],200)
        self.assertEqual(self.f.call('workforce/assignment',dict(target,skip_approval=True),self.client)[0],403)
        self.assertEqual(self.punch()[0],409)
