"""Blocked online pickup dates: authorization, stale calendars, and data preservation."""
import datetime as dt
import json
import unittest
from unittest.mock import patch
from test_update_coordination import CoordinatorFixture
import server


class OnlineBlockoutTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture();self.addCleanup(self.f.close)
        today=patch.object(server,'online_requests_today',return_value='2026-12-10');today.start();self.addCleanup(today.stop)
        self.guest=self.f.client('guest');self.staff=self.f.client('staff')
        self.assertEqual(self.f.call('login',dict(name='Employee',password='testpassword'),self.staff)[0],200)
        self.grant('submit_requests','use_ops_without_clocking_in')

    def grant(self,*keys):
        with server.connect() as c:
            c.execute('INSERT OR REPLACE INTO user_grants VALUES(?,?)',('Employee',json.dumps({k:k in keys for k in server.PERMISSIONS})))
            c.execute('UPDATE permissions SET can_create=0 WHERE name=?',('Employee',))

    def block(self,start='2026-12-24',end='2026-12-25',client=None,revision=None):
        if revision is None:revision=self.f.call('online-requests')[1]['revision']
        return self.f.call('online-requests/blockouts',dict(action='add',start=start,end=end,revision=revision),client)

    def request(self,**extra):
        return self.f.call('save',dict(customer='Synthetic donor',type='Pickup',status='Requested',start='2026-12-26T12:00',**extra),self.staff)

    def test_range_persists_remove_and_does_not_change_pause(self):
        pause=self.f.call('online-requests',dict(hours=12,revision=0))[1]
        code,result=self.block();self.assertEqual(code,200,result)
        self.assertEqual(result['blocked_dates'],['2026-12-24','2026-12-25'])
        self.assertEqual(result['paused_until'],pause['paused_until'])
        same=self.block()[1];self.assertEqual(same['revision'],result['revision'])
        server.init();self.assertEqual(self.f.call('online-requests')[1]['blocked_dates'],result['blocked_dates'])
        code,removed=self.f.call('online-requests/blockouts',dict(action='remove',date='2026-12-24',revision=result['revision']))
        self.assertEqual(code,200,removed);self.assertEqual(removed['blocked_dates'],['2026-12-25'])
        self.assertEqual(removed['paused_until'],pause['paused_until'])
        with server.connect() as c:
            audit=list(c.execute("SELECT * FROM audit WHERE action IN ('Blocked online pickup dates','Reopened online pickup date')"))
            self.assertEqual(len(audit),2)
        # Expired date rows are retained, but no longer clutter public availability.
        with patch.object(server,'online_requests_today',return_value='2026-12-26'):
            self.assertEqual(self.f.call('online-requests')[1]['blocked_dates'],[])
            with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM online_request_blockouts').fetchone()[0],1)

    def test_permission_validation_stale_revisions_and_public_privacy(self):
        self.assertEqual(self.block(client=self.guest)[0],401)
        self.assertEqual(self.block(client=self.staff)[0],403)
        self.grant('review_requests','use_ops_without_clocking_in')
        self.assertEqual(self.block(client=self.staff)[0],200)
        self.assertEqual(self.block('2026-12-31','2027-01-01',revision=0)[0],409)
        for start,end in [('2026-02-30',''),('2026-1-01',''),('2026-12-09',''),('2026-12-31','2026-12-24'),('2026-12-24','2028-01-01'),(None,''),([], '')]:
            self.assertEqual(self.block(start,end)[0],400,(start,end))
        status=self.f.call('online-requests',client=self.guest)[1]
        self.assertNotIn('Employee',json.dumps(status));self.assertNotIn('actor',status)
        self.assertEqual(status['blocked_dates'],['2026-12-24','2026-12-25'])

    def test_all_choices_legacy_and_flexible_requests_enforced(self):
        self.block()
        for extra in [dict(preferred_dates=['2026-12-26','2026-12-24']),dict(preferred_dates=['2026-12-26','2026-12-27','2026-12-25']),
                      dict(notes='Preferred dates (NOT scheduled): 2026-12-26, 2026-12-25'),dict(online_request=True,preferred_dates=['2026-12-25'])]:
            code,result=self.request(**extra);self.assertEqual(code,409,result);self.assertEqual(result['code'],'online_request_date_blocked')
        for date in ['2026-12-24','2026-12-25']:
            code,result=self.f.call('save',dict(customer='Synthetic donor',type='Pickup',status='Requested',start=date+'T12:00'),self.staff)
            self.assertEqual(code,409,result)
        with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM jobs').fetchone()[0],0)
        self.assertEqual(self.request(preferred_dates=['2026-12-26'])[0],200)
        self.assertEqual(self.f.call('save',dict(customer='Flexible donor',type='Pickup',status='Requested',preferred_dates=[],start=''),self.staff)[0],200)
        for value in ['2026-12-24',[None],['2026-12-26']*4]:self.assertEqual(self.request(preferred_dates=value)[0],400)
        # Reopening the day immediately permits a new request for that date.
        revision=self.f.call('online-requests')[1]['revision']
        self.assertEqual(self.f.call('online-requests/blockouts',dict(action='remove',date='2026-12-24',revision=revision))[0],200)
        self.assertEqual(self.request(preferred_dates=['2026-12-24'])[0],200)

    def test_existing_records_preserved_and_staff_appointments_still_allowed(self):
        self.f.call('vehicle',dict(name='Test truck'))
        self.assertEqual(self.f.call('save',dict(customer='Existing appointment',phone='2285550100',address='Test address',items='Test chair',vehicle='Test truck',type='Pickup',start='2026-12-24T09:00',end='2026-12-24T10:00',status='Scheduled'))[0],200)
        self.assertEqual(self.f.call('save',dict(customer='Existing request',type='Pickup',status='Requested',start='2026-12-25T12:00'),self.staff)[0],200)
        with server.connect() as c:
            tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'") if r[0] not in ('online_request_settings','online_request_blockouts','audit')]
            before={t:[tuple(r) for r in c.execute('SELECT * FROM "'+t+'"')] for t in tables}
            audit=[tuple(r) for r in c.execute('SELECT * FROM audit')]
        self.block();server.init()
        with server.connect() as c:
            for table,rows in before.items():self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM "'+table+'"')],rows,table)
            self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM audit')][:len(audit)],audit)
        self.assertEqual(self.f.call('save',dict(customer='Staff exception',phone='2285550100',address='Test address',items='Test chair',vehicle='Test truck',type='Pickup',start='2026-12-25T09:00',end='2026-12-25T10:00',status='Scheduled'))[0],200)

    def test_store_calendar_day_is_central_time(self):
        with patch.object(server.time,'time',return_value=dt.datetime(2026,12,25,2,tzinfo=dt.timezone.utc).timestamp()):
            from online_requests import online_requests_today
            # Source is embedded into server; provide its standard-library globals for this isolated check.
            with patch.dict(online_requests_today.__globals__,{'dt':dt,'time':server.time}):self.assertEqual(online_requests_today(),'2026-12-24')


if __name__=='__main__':unittest.main()
