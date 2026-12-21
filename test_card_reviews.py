"""Manager changes, employee acknowledgment and payroll visibility on an isolated server."""
import unittest
import server
from test_update_coordination import CoordinatorFixture

class EmployeeReviews(unittest.TestCase):
 def setUp(self):
  self.f=f=CoordinatorFixture()
  self.addCleanup(f.close)
  self.staff=f.client('e')
  self.other=f.client('s')
  for client,name in [(self.staff,'Employee'),(self.other,'Second')]:
   self.assertEqual(f.call('login',dict(name=name,password='testpassword'),client)[0],200)
  self.account=next(p['id'] for p in f.call('workforce/team')[1]['people'] if p['name']=='Employee')
  self.add=dict(account=self.account,start='2026-01-05T09:00:00',end='2026-01-05T17:00:00',reason='Missing punch',breaks=[dict(start='2026-01-05T12:00:00',end='2026-01-05T12:30:00')])
  self.assertEqual(f.call('workforce/add-time-card',self.add)[0],200)
 def view(self):
  return self.f.call('workforce/time-cards?week=2026-01-04')[1]
 def test_own_approval(self):
  call=self.f.call
  own='workforce/my-time-cards?week=2026-01-04'
  decide='workforce/approve-time-card'
  role=call('roles',dict(name='Self review',grants={'approve_own_time_cards':True,'use_ops_without_clocking_in':True}))[1]['id']
  for name in ('Employee','Second'):
   self.assertEqual(call('admin/user-role',dict(name=name,role_id=role))[0],200)
  mine=call(own,client=self.staff)[1]
  self.assertTrue(mine['can_approve_own'])
  self.assertEqual(call(own,client=self.other)[1]['cards'],[])
  self.assertEqual(call('workforce/time-cards?week=2026-01-04',client=self.staff)[0],403)
  data=dict(mine['cards'][0],action='approve')
  self.assertEqual(call(decide,data,self.other)[0],403)
  self.assertEqual(call(decide,data,self.staff)[0],200)
  self.assertEqual(call(decide,data,self.staff)[0],409)
  approved=call(own,client=self.staff)[1]['cards'][0]
  self.assertEqual(approved['approved_by'],'Employee')
  self.assertEqual(call(decide,dict(approved,action='reopen'),self.staff)[0],403)
  self.assertEqual(call(decide,dict(approved,action='reopen'))[0],200)
  self.assertTrue(call(own)[1]['can_approve_own'])
  self.assertEqual(call('roles',dict(id=role,name='Self review',grants={'use_ops_without_clocking_in':True}))[0],200)
  current=call(own,client=self.staff)[1]
  self.assertFalse(current['can_approve_own'])
  self.assertEqual(call(decide,dict(current['cards'][0],action='approve'),self.staff)[0],403)
 def test_review(self):
  call=self.f.call
  original=self.view()['cards'][0]
  self.assertEqual(call('workforce/edit-time-card',dict(original,end='2026-01-05T17:05:00',reason='Checked log'))[0],200)
  current=self.view()['cards'][0]
  self.assertEqual(call('workforce/approve-time-card',dict(current,action='approve'))[0],200)
  self.assertFalse(call('workforce/punch',dict(action='in'),self.other)[1].get('changes'))
  result=call('workforce/punch',dict(action='in'),self.staff)[1]
  pending=result['changes']
  self.assertEqual(len(pending),2)
  self.assertIsNone(pending[0]['before'])
  self.assertEqual(pending[1]['before']['end'],self.add['end'])
  self.assertEqual(pending[1]['after']['end'],current['end'])
  self.assertEqual(call('workforce/overview',client=self.staff)[1]['clock']['state'],'working')
  data=dict(audit=pending[0]['id'],response='accepted')
  endpoint='workforce/answer-card-change'
  self.assertEqual(call(endpoint,data,self.other)[0],409)
  self.assertEqual(call(endpoint,data,self.staff)[0],200)
  self.assertEqual(call(endpoint,data,self.staff)[0],409)
  self.assertEqual(call('workforce/punch',dict(action='out'),self.staff)[0],200)
  self.assertEqual(call('workforce/punch',dict(action='in'),self.staff)[1]['changes'],pending[1:])
  self.assertEqual(call(endpoint,dict(audit=pending[1]['id'],response='rejected',note='Check the end time'),self.staff)[0],200)
  self.assertEqual(self.view()['cards'][0]['approved_by'],'Admin')
  self.assertEqual(self.view()['changes'][0]['note'],'Check the end time')
  self.assertEqual(call('workforce/my-card-changes',client=self.staff)[1]['changes'],[])
  remove=dict(current,reason='Duplicate')
  self.assertEqual(call('workforce/remove-time-card',remove,self.staff)[0],403)
  self.assertEqual(call('workforce/remove-time-card',dict(remove,reason=''))[0],400)
  self.assertEqual(call('workforce/remove-time-card',remove)[0],200)
  self.assertFalse(self.view()['cards'])
  self.assertIsNone(self.view()['changes'][0]['after'])
  self.assertEqual(call('workforce/remove-time-card',remove)[0],409)
  with server.connect() as c:
   self.assertTrue(c.execute('select 1 from work_periods where id=?',(current['id'],)).fetchone())
   self.assertTrue(c.execute('select 1 from work_breaks where period=?',(current['id'],)).fetchone())
   self.assertEqual(server.work_hours(c,self.account,(server.work_time('2026-01-04T00:00'),server.work_time('2026-01-11T00:00')),int(server.time.time())),(0,0))
  self.assertEqual(call('workforce/add-time-card',self.add)[0],200)
 def test_payroll_summary(self):
  call=self.f.call
  role=call('roles',dict(name='Accounting',grants={'export_payroll':True,'use_ops_without_clocking_in':True}))[1]['id']
  self.assertEqual(call('admin/user-role',dict(name='Second',role_id=role))[0],200)
  self.assertEqual(call('workforce/time-cards',client=self.other)[0],403)
  self.assertEqual(call('workforce/time-card-audit',client=self.other)[0],403)
  def status():
   row=call('workforce/payroll?start=2026-01-04',client=self.other)[1]['responses'][0]
   self.assertFalse({'before','after','reason'}&row.keys())
   return row['response']
  self.assertEqual(status(),'pending')
  audit=call('workforce/punch',dict(action='in'),self.staff)[1]['changes'][0]['id']
  self.assertEqual(call('workforce/answer-card-change',dict(audit=audit,response='rejected'),self.staff)[0],200)
  self.assertEqual(status(),'rejected')
 def test_quick(self):
  call=self.f.call
  call('admin/clock-pin',dict(name='Employee',pin='0123'))
  quick=self.f.client('q')
  self.assertEqual(call('workforce/quick/login',dict(pin='0123'),quick)[0],200)
  result=call('workforce/quick/punch',dict(action='in'),quick)[1]
  self.assertNotEqual(call('workforce/quick/punch',dict(action='out'),quick)[0],200)
  answer=dict(audit=result['changes'][0]['id'],response='accepted')
  route='workforce/quick/answer-card-change'
  self.assertEqual(call(route,answer,self.other)[0],403)
  self.assertEqual(call(route,answer,quick)[0],200)
  self.assertEqual(call(route,answer,quick)[0],403)
  self.assertEqual(self.view()['changes'][0]['response'],'accepted')
