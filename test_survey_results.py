"""Read-only survey review, private details, filters and role access."""
import datetime as dt
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
import server
from test_update_coordination import CoordinatorFixture


class SurveyResultTests(unittest.TestCase):
    def setUp(self):
        self.f = CoordinatorFixture()
        self.addCleanup(self.f.close)
        self.start = dt.datetime(2026,12,10,tzinfo=server.SurveyZoneInfo('America/Chicago')).timestamp()

    def seed(self, ident, customer='Jordan Sample', service='Pickup', submitted=None, answered=True):
        snapshot = dict(customer=customer,address='123 Example Street, Gulfport, MS 39501',
            phone='228-555-0100',email='jordan@example.test',drivers=['Casey Driver','Taylor Driver'],
            type=service,start='2026-12-09T09:00',end='2026-12-09T10:00',job_id='appointment-'+ident)
        answers = dict(overall='5',booking='na',arrival='yes',courtesy='4',care='5',recommend='10',
            comments='Friendly team. Thank you!',followup='yes',name='Jordan Sample',phone='',email='followup@example.test')
        with server.connect() as c:
            c.execute('INSERT INTO appointment_surveys VALUES(?,?,?,?,?,?,?,?,?)',
                (ident,snapshot['job_id'],'private-token-'+ident,self.start-86400,self.start+86400*90,json.dumps(snapshot),
                 (self.start+12*3600 if submitted is None else submitted) if answered else None,
                 json.dumps(answers) if answered else None,'private-digest'))
            if answered:
                for recipient in server.SURVEY_RECIPIENTS:
                    c.execute('INSERT INTO appointment_survey_mail(survey_id,recipient,status,updated,detail) VALUES(?,?,?,?,?)',
                        (ident,recipient,'sent',self.start+12*3600+10,'Accepted by Gmail; inbox delivery is not guaranteed.'))
        return snapshot, answers

    def results(self, client=None, **overrides):
        filters = dict(start='2026-12-10',end='2026-12-10',type='',search='',offset=0)
        filters.update(overrides)
        return self.f.call('customer-surveys/responses?'+urlencode(filters),client=client)

    def detail(self,ident,client=None):
        return self.f.call('customer-surveys/responses/'+ident,client=client)

    def test_review_existing_response_without_writes_or_mail(self):
        snapshot,answers=self.seed('first')
        self.seed('unanswered',answered=False)
        with server.connect() as c:
            before={table:[tuple(r) for r in c.execute('SELECT * FROM '+table)] for table in ('appointment_surveys','appointment_survey_mail','jobs','work_periods','work_breaks')}
        with patch.object(server,'survey_smtp') as send:
            code,result=self.results();self.assertEqual(code,200,result)
            self.assertEqual(result['total'],1)
            self.assertEqual(result['rows'][0]['drivers'],snapshot['drivers'])
            code,detail=self.detail('first');self.assertEqual(code,200,detail)
            self.assertEqual(dict(detail['context'])['Address'],snapshot['address'])
            self.assertEqual(dict(detail['context'])['Assigned driver(s)'],'Casey Driver, Taylor Driver')
            self.assertIn(['How was your overall experience?','5/5 — Excellent'],detail['answers'])
            self.assertIn(['How easy was it to arrange your pickup?','Not applicable'],detail['answers'])
            self.assertIn(['Alternate contact email supplied with feedback','followup@example.test'],detail['answers'])
            self.assertEqual(len(detail['deliveries']),2)
            self.assertEqual(self.detail('unanswered')[0],404)
            self.assertEqual(self.detail('missing')[0],404)
            self.assertNotIn('private-token',json.dumps([result,detail]))
            self.assertNotIn('private-digest',json.dumps([result,detail]))
            self.assertNotIn('123 Example',json.dumps(result))
            send.assert_not_called()
        with server.connect() as c:
            for table,rows in before.items():self.assertEqual(rows,[tuple(r) for r in c.execute('SELECT * FROM '+table)],table)

    def test_filters_pagination_and_central_time_boundaries(self):
        self.seed('before',submitted=self.start-1)
        self.seed('start',submitted=self.start)
        self.seed('last',service='Delivery',submitted=self.start+86400-1)
        self.seed('nextday',submitted=self.start+86400)
        self.assertEqual(self.results()[1]['total'],2)
        self.assertEqual(self.results(type='Delivery')[1]['rows'][0]['id'],'last')
        self.assertEqual(self.results(search='appointment-start')[1]['total'],1)
        self.assertEqual(self.results(search='jOrDaN')[1]['total'],2)
        self.assertEqual(self.results(search="%' OR 1=1 --")[1]['total'],0)
        for index in range(51):self.seed('page-'+str(index),customer='Paging Sample')
        first=self.results(search='Paging')[1];second=self.results(search='Paging',offset=50)[1]
        self.assertEqual(first['total'],51);self.assertEqual(len(first['rows']),50);self.assertEqual(len(second['rows']),1)
        self.assertFalse({r['id'] for r in first['rows']} & {r['id'] for r in second['rows']})
        for overrides in (dict(start='bad'),dict(start='2026-12-11'),dict(end='2028-12-01'),dict(start='9999-12-31',end='9999-12-31'),dict(type='Other'),dict(offset=-1),dict(offset=1),dict(search='a'*121),dict(token='no')):
            self.assertEqual(self.results(**overrides)[0],400,overrides)
        self.assertEqual(self.f.call('customer-surveys/responses?start=2026-12-10&start=2026-12-10&end=2026-12-10')[0],400)
        # Central time's spring clock change makes this a 23-hour day.
        zone=server.SurveyZoneInfo('America/Chicago')
        boundary=dt.datetime(2026,3,9,tzinfo=zone).timestamp()
        self.seed('dst-last',submitted=boundary-1);self.seed('dst-next',submitted=boundary)
        self.assertEqual(self.results(start='2026-03-08',end='2026-03-08')[1]['total'],1)

    def test_separate_permission_and_revocation(self):
        self.seed('private')
        anonymous=self.f.client('none')
        self.assertEqual(self.results(anonymous)[0],401);self.assertEqual(self.detail('private',anonymous)[0],401)
        employee=self.f.client('e');self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        grants=dict(view_pos_sales=True,manage_dispatch_notifications=True,use_ops_without_clocking_in=True)
        self.f.call('admin/permissions',dict(name='Employee',admin=False,grants=grants,can_create=False,see_requests=False))
        self.assertEqual(self.results(employee)[0],403);self.assertEqual(self.detail('private',employee)[0],403)
        grants['view_customer_surveys']=True
        self.f.call('admin/permissions',dict(name='Employee',admin=False,grants=grants,can_create=False,see_requests=False))
        self.assertEqual(self.results(employee)[0],200);self.assertEqual(self.detail('private',employee)[0],200)
        with server.connect() as c:
            staff=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
            access=server.application_work_access(c,dict(name='Employee',admin=False,grants={'view_customer_surveys':True},receipt_owner=staff),'office')
            self.assertTrue(access['allowed']);self.assertFalse(access['clocked_in'])
        grants.pop('view_customer_surveys')
        self.f.call('admin/permissions',dict(name='Employee',admin=False,grants=grants,can_create=False,see_requests=False))
        self.assertEqual(self.detail('private',employee)[0],403)


if __name__=='__main__':unittest.main()
