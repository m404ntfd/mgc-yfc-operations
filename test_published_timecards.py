"""Isolated schedule and punch review checks."""
import datetime as dt,unittest
from test_update_coordination import CoordinatorFixture
import server

class Review(unittest.TestCase):
 def setUp(self):
  self.f=f=CoordinatorFixture()
  self.addCleanup(f.close)
  self.week='2026-01-04'
  self.team=lambda:self.ok('team?week='+self.week)
  self.cards=lambda:self.ok('time-cards?week='+self.week)['cards']
  self.people={p['name']:p['id'] for p in self.team()['people']}
  for name in ['Employee','Second']:
   self.ok('assignment',dict(name=name,jobs=['Driver'],primary_job='Driver',sites=[],primary_site=None,require_location=False))
  self.shift=dict(account=self.people['Employee'],start='2026-01-05T09:00',end='2026-01-05T17:00',job='Driver')
  self.ok('shift',self.shift)
  self.ok('shift',dict(self.shift,account=self.people['Second'],start='2026-01-06T22:00',end='2026-01-07T06:00'))
  with server.connect() as db:
   db.execute('insert into work_periods(account,start) values(?,?)',(self.people['Second'],server.work_time('2026-01-06T21:55')))
   db.commit()
 def ok(self,path,data=None):
  status,result=self.f.call('workforce/'+path,data)
  self.assertEqual(status,200,(path,result))
  return result
 def add(self):
  self.ok('add-time-card',dict(account=self.people['Employee'],start='2026-01-05T09:01:00',end='2026-01-05T16:59:00',breaks=[],reason='Verified'))
 def test_review(self):
  self.assertEqual([r['issue'] for r in self.cards()],['Missing clock-in','Missing clock-out'])
  publish=dict(week=self.week,revision=self.team()['publication']['revision'])
  self.ok('publish-week',publish)
  s=self.team()['shifts'][0]
  self.ok('shift',dict(self.shift,id=s['id'],revision=s['revision'],start='2026-01-05T10:00'))
  self.assertTrue(self.team()['publication']['draft'])
  self.assertEqual(self.f.call('workforce/publish-week',publish)[0],409)
  self.assertEqual(self.cards()[0]['scheduled'][0],self.shift['start'])
  self.add()
  card,opened=self.cards()
  self.assertEqual(card['net'],28680)
  self.assertEqual(self.f.call('workforce/approve-time-card',dict(opened,action='approve'))[0],409)
  data=dict(card,action='approve')
  clerk=self.f.client('e')
  self.f.call('login',dict(name='Employee',password='testpassword'),clerk)
  self.f.call('workforce/punch',dict(action='in'),clerk)
  self.assertEqual(self.f.call('workforce/approve-time-card',data,clerk)[0],403)
  self.assertEqual(self.f.call('workforce/publish-week',publish,clerk)[0],403)
  self.assertEqual(self.f.call('workforce/overview?week='+self.week,client=clerk)[1]['shifts'][0]['start'],self.shift['start'])
  self.ok('approve-time-card',data)
  self.assertEqual(self.f.call('workforce/approve-time-card',data)[0],409)
  self.assertEqual(self.cards()[0]['approved_by'],'Admin')
  self.ok('approve-time-card',dict(self.cards()[0],action='reopen'))
  self.ok('approve-time-card',dict(self.cards()[0],action='approve'))
  self.ok('edit-time-card',dict(card,reason='Verified correction',end='2026-01-05T17:00:00'))
  self.assertFalse(self.cards()[0]['approved_by'])
  self.assertEqual(self.f.call('workforce/approve-time-card',data)[0],409)
  self.ok('publish-week',dict(week=self.week,revision=self.team()['publication']['revision']))
  self.assertEqual(self.cards()[0]['scheduled'][0],'2026-01-05T10:00')

 def test_shift_boundaries(self):
  with server.connect() as db:
   def issues(moment):
    return [row['issue'] for row in server.work_review_cards(db,dt.date.fromisoformat(self.week),server.work_time(moment)) if row['issue']]
   self.assertEqual(issues('2026-01-05T08:59'),[])
   self.assertEqual(issues('2026-01-06T23:00'),['Missing clock-in'])
   self.assertEqual(issues('2026-01-07T06:01'),['Missing clock-in','Missing clock-out'])
