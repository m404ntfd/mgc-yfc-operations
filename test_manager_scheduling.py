from test_ui_helpers import clock_in_test_user
"""Manager review context must be scoped, read-only, and correct across midnight."""
import datetime as dt
from contextlib import closing
import http.cookiejar
import sqlite3
import unittest
import urllib.request
from test_server import Tests as Fixture


class ManagerSchedulingTests(unittest.TestCase):
    def test_employee_home_preference_keeps_access_and_existing_choices(self):
        Fixture.setUpClass(); self.addCleanup(Fixture.tearDownClass)
        call=Fixture.call
        call('setup',dict(name='Admin',password='testpassword'))
        call('account/landing',dict(section='receipts'))
        call('user',dict(name='Staff',password='testpassword'))
        clock_in_test_user(call,'Staff')
        staff=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        call('login',dict(name='Staff',password='testpassword'),staff)
        self.assertIn('workforce',[o['id'] for o in call('account/landing',client=staff)[1]['options']])
        self.assertEqual(call('account/landing',dict(section='workforce'),staff)[0],200)
        self.assertEqual(call('account/landing',client=staff)[1]['home_section'],'workforce')
        self.assertEqual(call('account/landing')[1]['home_section'],'receipts')
        self.assertEqual(call('workforce/overview',client=staff)[0],200)
        self.assertEqual(call('workforce/team',client=staff)[0],403)
        self.assertEqual(call('workforce/review-requests',client=staff)[0],403)

    def test_impact_permissions_overlap_and_preservation(self):
        Fixture.setUpClass(); self.addCleanup(Fixture.tearDownClass)
        call=Fixture.call
        call('setup',dict(name='Admin',password='testpassword'))
        clients={}
        for name in ('Manager','Peer','Staff'):
            call('user',dict(name=name,password='testpassword'))
            client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            call('login',dict(name=name,password='testpassword'),client)
            clients[name]=client
            if name!='Staff':clock_in_test_user(call,name)
        role=call('roles',dict(name='Scheduler',grants={'manage_staff_schedule':True}))[1]['id']
        for name in ('Manager','Peer'):call('admin/user-role',dict(name=name,role_id=role))
        staff,manager,peer=(clients[n] for n in ('Staff','Manager','Peer'))
        account=next(p['id'] for p in call('workforce/team')[1]['people'] if p['name']=='Staff')
        day=dt.date.fromisoformat(call('workforce/overview')[1]['today'])+dt.timedelta(days=2)
        previous=(day-dt.timedelta(days=1)).isoformat();date=day.isoformat()
        # Overnight carry-in, exact boundaries, and a later shift with no overlap.
        for start,end in [(previous+'T22:00',date+'T02:00'),(date+'T02:00',date+'T04:00'),(date+'T09:00',date+'T17:00')]:
            self.assertEqual(call('workforce/shift',dict(account=account,start=start,end=end,job='Retail',location='Thrift Mart'))[0],200)
        self.assertEqual(call('workforce/punch',dict(action='in'),staff)[0],200)
        call('workforce/request',dict(kind='time-off',start=date,end=date,from_time='01:00',until_time='02:00'),staff)
        request=call('workforce/requests',client=staff)[1]['requests'][0]
        self.assertEqual(call('workforce/punch',dict(action='start_break'),staff)[0],200)
        path='workforce/request-impact?id='+str(request['id'])
        self.assertEqual(call(path,client=staff)[0],403)
        self.assertEqual(call('workforce/request-impact?id=bad',client=manager)[0],400)
        self.assertEqual(call('workforce/request-impact?id=999999',client=manager)[0],404)
        with closing(sqlite3.connect(Fixture.tmp.name+'/schedule.db')) as c:
            before={t:c.execute('SELECT * FROM '+t).fetchall() for t in ('work_shifts','work_periods','work_breaks','work_time_card_audit','work_requests')}
        code,impact=call(path,client=manager)
        self.assertEqual(code,200)
        self.assertEqual(impact['conflict_count'],1)
        self.assertEqual(impact['conflicts'][0]['start'],previous+'T22:00')
        with closing(sqlite3.connect(Fixture.tmp.name+'/schedule.db')) as c:
            self.assertEqual({t:c.execute('SELECT * FROM '+t).fetchall() for t in before},before)
        # A manager cannot inspect a peer's request; administrators still can.
        call('workforce/request',dict(kind='time-off',start=date,end=date),peer)
        peer_id=call('workforce/requests',client=peer)[1]['requests'][0]['id']
        self.assertEqual(call('workforce/request-impact?id='+str(peer_id),client=manager)[0],403)
        self.assertEqual(call('workforce/request-impact?id='+str(peer_id))[0],200)
        # Recurring all-day restrictions include carry-in shifts and count each shift once.
        blocks=[dict(day=day.weekday(),start='',end=''),dict(day=day.weekday(),start='09:00',end='12:00')]
        call('workforce/request',dict(kind='availability',blocks=blocks),staff)
        available_id=call('workforce/requests',client=staff)[1]['requests'][0]['id']
        self.assertEqual(call('workforce/request-impact?id='+str(available_id),client=manager)[1]['conflict_count'],3)
        # Approval changes the request, not shift assignments, IDs, times, or records.
        self.assertEqual(call('workforce/review-request',dict(id=request['id'],decision='approved'),manager)[0],200)
        self.assertEqual(call('workforce/review-request',dict(id=request['id'],decision='declined'),manager)[0],409)
        self.assertEqual(call(path,client=manager)[1]['request']['status'],'approved')
        with closing(sqlite3.connect(Fixture.tmp.name+'/schedule.db')) as c:
            for table in ('work_shifts','work_periods','work_breaks','work_time_card_audit'):
                self.assertEqual(c.execute('SELECT * FROM '+table).fetchall(),before[table])


if __name__=='__main__':unittest.main()
