"""Scheduling estimates, eligible reassignment and explicit approved-request overrides."""
import datetime as dt
import json
import sqlite3
import unittest
from contextlib import closing
from uuid import uuid4

import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import clock_in_test_user


class SchedulePlanningTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture();self.addCleanup(self.f.close)
        clock_in_test_user(self.f.call,'Employee')
        self.staff=self.f.client('schedule-employee')
        self.f.call('login',dict(name='Employee',password='testpassword'),self.staff)
        self.people={p['name']:p['id'] for p in self.f.call('workforce/team')[1]['people']}
        self.week=self.f.call('workforce/overview')[1]['week']
        self.day=(dt.date.fromisoformat(self.week)+dt.timedelta(days=8)).isoformat()
        self.target_week=(dt.date.fromisoformat(self.week)+dt.timedelta(days=7)).isoformat()
        for name,jobs in [('Employee',['Cashier']),('Second',['Cashier','Stock']),('Admin',['Manager'])]:
            self.f.call('workforce/assignment',dict(name=name,jobs=jobs,primary_job=jobs[0],sites=[],primary_site=None,require_location=False))

    def shift(self,**changes):
        return dict(account=self.people['Employee'],start=self.day+'T09:00',end=self.day+'T17:00',job='Cashier',**changes)

    def rows(self):return self.f.call('workforce/team?week='+self.target_week)[1]['shifts']

    def request(self,kind='time-off',**fields):
        body=dict(kind=kind,notes='TEST REQUEST ONLY',**fields)
        self.assertEqual(self.f.call('workforce/request',body,self.staff)[0],200)
        ident=self.f.call('workforce/requests',client=self.staff)[1]['requests'][0]['id']
        self.assertEqual(self.f.call('workforce/review-request',dict(id=ident,decision='approved'))[0],200)
        return ident

    def test_break_defaults_snapshots_proration_and_unchanged_timecards(self):
        f=self.f
        self.assertEqual(f.call('workforce/schedule-settings')[1],dict(default_break_minutes=30,revision=1))
        self.assertEqual(f.call('workforce/schedule-settings',client=self.staff)[0],403)
        f.call('workforce/shift',self.shift())
        first=self.rows()[0];self.assertEqual((first['week_seconds'],first['week_net_seconds'],first['break_minutes']),(28800,27000,30))
        self.assertEqual(f.call('workforce/schedule-settings',dict(revision=1,default_break_minutes=45),self.staff)[0],403)
        self.assertEqual(f.call('workforce/schedule-settings',dict(revision=1,default_break_minutes=45))[0],200)
        self.assertEqual(f.call('workforce/schedule-settings',dict(revision=1,default_break_minutes=60))[0],409)
        for value in (-1,241,True,1.5,'oops'):
            self.assertEqual(f.call('workforce/schedule-settings',dict(revision=2,default_break_minutes=value))[0],400)
        self.assertEqual(self.rows()[0]['break_minutes'],30)
        next_day=(dt.date.fromisoformat(self.day)+dt.timedelta(days=1)).isoformat()
        data=self.shift();data.update(start=next_day+'T09:00',end=next_day+'T17:00')
        f.call('workforce/shift',data);self.assertEqual(self.rows()[1]['week_net_seconds'],26100)
        # Weekly totals deduct one whole break across a Saturday/Sunday overnight shift.
        saturday=(dt.date.fromisoformat(self.target_week)+dt.timedelta(days=6)).isoformat()
        sunday=(dt.date.fromisoformat(saturday)+dt.timedelta(days=1)).isoformat()
        data=self.shift();data.update(start=saturday+'T22:00',end=sunday+'T06:00',break_minutes=30)
        f.call('workforce/shift',data)
        left=self.rows()[-1];right=f.call('workforce/team?week='+sunday)[1]['shifts'][0]
        self.assertEqual(left['week_net_seconds']+right['week_net_seconds'],7.5*3600)
        self.assertEqual(f.call('workforce/punch',dict(action='out'),self.staff)[0],200)
        with server.connect() as c:
            period=c.execute('INSERT INTO work_periods(account,start) VALUES(?,?)',(self.people['Employee'],1000)).lastrowid
            c.execute('INSERT INTO work_breaks(period,start) VALUES(?,?)',(period,1100));c.commit()
            snapshot=[list(c.execute('SELECT * FROM '+table)) for table in ('work_periods','work_breaks')]
            server.init_workforce(c)
            self.assertEqual([list(c.execute('SELECT * FROM '+table)) for table in ('work_periods','work_breaks')],snapshot)
            with closing(sqlite3.connect(':memory:')) as backup:
                c.commit();c.backup(backup)
                self.assertEqual(backup.execute('SELECT default_break_minutes FROM work_schedule_settings').fetchone()[0],45)
                self.assertEqual(backup.execute('SELECT COUNT(*) FROM work_shift_plans').fetchone()[0],3)

    def test_reassignment_checks_job_revision_and_preserves_shift(self):
        f=self.f;f.call('workforce/shift',self.shift());original=self.rows()[0]
        data={key:original[key] for key in ('id','revision','start','end','job','location','notes','break_minutes')}
        data.update(account=self.people['Second'],move=True,save_request=uuid4().hex)
        self.assertEqual(f.call('workforce/shift',data,self.staff)[0],403)
        self.assertEqual(f.call('workforce/shift',{**data,'account':self.people['Admin']})[0],409)
        self.assertEqual(f.call('workforce/shift',{**data,'start':self.day+'T08:00'})[0],409)
        self.assertEqual(f.call('workforce/shift',data)[0],200)
        self.assertEqual(f.call('workforce/shift',data)[0],200)  # response-loss retry
        moved=self.rows()[0]
        self.assertEqual(moved['account'],self.people['Second'])
        self.assertEqual(moved['revision'],original['revision']+1)
        for key in ('id','start','end','job','location','notes','break_minutes'):self.assertEqual(moved[key],original[key])
        self.assertEqual(f.call('workforce/shift',{**data,'save_request':uuid4().hex})[0],409)

    def test_approved_request_conflict_requires_exact_confirmation_and_can_delete(self):
        f=self.f;request=self.request(start=self.day,end=self.day,from_time='10:00',until_time='12:00')
        data=self.shift(save_request=uuid4().hex)
        code,warning=f.call('workforce/shift',data)
        self.assertEqual(code,409);self.assertEqual(warning['code'],'approved_request_conflict')
        self.assertEqual(warning['conflicts'][0]['id'],request);self.assertEqual(self.rows(),[])
        # Going back has no write. Reusing confirmation for edited times requires another warning.
        approved={**data,'conflict_confirmation':warning['confirmation']}
        self.assertEqual(f.call('workforce/shift',{**approved,'end':self.day+'T18:00'})[0],409)
        self.assertEqual(f.call('workforce/shift',approved)[0],200)
        self.assertEqual(f.call('workforce/shift',approved)[0],200)
        saved=self.rows()[0];self.assertEqual(len(self.rows()),1)
        self.assertEqual(f.call('workforce/shift',dict(id=saved['id'],revision=saved['revision'],remove=True))[0],200)
        self.assertEqual(self.rows(),[])
        self.assertEqual(f.call('workforce/requests',client=self.staff)[1]['requests'][0]['status'],'approved')
        with server.connect() as c:
            actions=[r[0] for r in c.execute('SELECT action FROM audit')]
            self.assertIn('Scheduled shift saved with approved-request override',actions)
            self.assertIn('Scheduled shift deleted',actions)
        boundary=self.shift();boundary.update(start=self.day+'T12:00',end=self.day+'T14:00')
        self.assertEqual(f.call('workforce/shift',boundary)[0],200)

    def test_availability_overnight_and_copy_conflicts_are_atomic(self):
        f=self.f
        weekday=dt.date.fromisoformat(self.day).weekday()
        self.request('availability',blocks=[dict(day=weekday,start='00:00',end='03:00')])
        previous=(dt.date.fromisoformat(self.day)-dt.timedelta(days=1)).isoformat()
        overnight=self.shift();overnight.update(start=previous+'T22:00',end=self.day+'T02:00')
        self.assertEqual(f.call('workforce/shift',overnight)[0],409)
        # A time-off request in the destination week blocks the whole copy, not just one shift.
        data=self.shift();data.update(start=self.day+'T09:00',end=self.day+'T12:00')
        self.assertEqual(f.call('workforce/shift',data)[0],200)
        destination=(dt.date.fromisoformat(self.target_week)+dt.timedelta(days=7)).isoformat()
        off_day=(dt.date.fromisoformat(self.day)+dt.timedelta(days=7)).isoformat()
        self.request(start=off_day,end=off_day)
        copy=dict(source=self.target_week,target=destination)
        code,warning=f.call('workforce/copy-week',copy);self.assertEqual(code,409)
        self.assertEqual(f.call('workforce/team?week='+destination)[1]['shifts'],[])
        self.assertEqual(f.call('workforce/copy-week',{**copy,'conflict_confirmation':warning['confirmation']})[0],200)
        self.assertEqual(len(f.call('workforce/team?week='+destination)[1]['shifts']),1)


if __name__=='__main__':unittest.main()
