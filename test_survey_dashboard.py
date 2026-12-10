"""Survey dashboard math, access and read-only behavior on fictional records."""
import datetime as dt
import json
import unittest
from urllib.parse import urlencode
import server
from test_update_coordination import CoordinatorFixture


class SurveyDashboardTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture();self.addCleanup(self.f.close)
        self.start=dt.datetime(2026,12,8).timestamp()
        self.end=dt.datetime(2026,12,9).timestamp()

    def seed(self,ident,answers,submitted=None,service='Pickup'):
        snapshot=dict(type=service,customer='Private fixture customer',address='Private fixture address',
                      phone='228-555-0100',email='private@example.test',drivers=['Fixture driver'],
                      start='2099-01-01T09:00',end='2099-01-01T10:00',job_id=ident)
        with server.connect() as c:
            c.execute('INSERT INTO appointment_surveys VALUES(?,?,?,?,?,?,?,?,?)',
                      (ident,ident,'token-'+ident,self.start-10,self.end+86400,json.dumps(snapshot),
                       submitted,json.dumps(answers) if answers is not None else None,'fixture-digest'))

    def report(self,store='thrift-mart',client=None,start='2026-12-08',end='2026-12-09',service=''):
        return self.f.call('retail-reports?'+urlencode(dict(kind='dashboard',store_id=store,
                           start=start+'T00:00:00',end=end+'T00:00:00',survey_type=service)),client=client)

    def seed_mixed(self):
        first=dict(overall='5',booking='5',courtesy='4',care='5',recommend='10',arrival='yes',followup='yes',comments='Thank you')
        self.seed('first',first,self.start)
        self.seed('second',dict(first,overall='3',booking='na',courtesy='2',care='na',recommend='0',arrival='no',followup='no',comments=''),self.start+10,'Delivery')
        self.seed('third',dict(first,overall='4',booking='3',courtesy='5',care='na',recommend='5',arrival='unsure',followup='no'),self.end-1)
        self.seed('before',first,self.start-1)
        self.seed('after',first,self.end)
        self.seed('unanswered',None,None)
        with server.connect() as c:
            for recipient in server.SURVEY_RECIPIENTS:
                c.execute('INSERT INTO appointment_survey_mail(survey_id,recipient,status,updated) VALUES(?,?,?,?)',
                          ('first',recipient,'sent',self.start+1))

    def test_averages_denominators_dates_and_private_details(self):
        self.seed_mixed()
        with server.connect() as c:
            before=[tuple(r) for r in c.execute('SELECT * FROM appointment_surveys ORDER BY id')]
        code,result=self.report();self.assertEqual(code,200,result)
        stats=result['survey_summary'];self.assertEqual(stats['total'],3)
        self.assertEqual((stats['pickups'],stats['deliveries']),(2,1))
        metrics={m['key']:m for m in stats['ratings']}
        for key,value,count,excluded in [('overall',4.0,3,0),('booking',4.0,2,1),('courtesy',3.67,3,0),('care',5.0,1,2),('recommend',5.0,3,0)]:
            self.assertEqual((metrics[key]['average'],metrics[key]['count'],metrics[key]['excluded']),(value,count,excluded))
        self.assertEqual(stats['arrival'],dict(on_time=1,late=1,excluded=1,count=2,percent=50.0))
        self.assertEqual(stats['followup'],dict(yes=1,no=2,count=3,percent=33.3))
        self.assertEqual(stats['comments'],2)
        self.assertNotIn('Private fixture',json.dumps(stats));self.assertNotIn('@',json.dumps(stats))
        self.assertEqual(self.report('')[1]['survey_summary'],stats)
        self.report()
        with server.connect() as c:
            self.assertEqual(before,[tuple(r) for r in c.execute('SELECT * FROM appointment_surveys ORDER BY id')])

    def test_empty_and_excluded_answers_are_not_zero_scores(self):
        empty=self.report()[1]['survey_summary']
        self.assertEqual(empty['total'],0)
        self.assertTrue(all(m['average'] is None and m['count']==0 for m in empty['ratings']))
        self.assertIsNone(empty['arrival']['percent']);self.assertIsNone(empty['followup']['percent'])
        answers=dict(overall='1',booking='na',courtesy='1',care='na',recommend='0',arrival='unsure',followup='no',comments='  ')
        self.seed('excluded',answers,self.start+1)
        stats=self.report()[1]['survey_summary'];metrics={m['key']:m for m in stats['ratings']}
        self.assertIsNone(metrics['booking']['average']);self.assertEqual(metrics['booking']['excluded'],1)
        self.assertIsNone(metrics['care']['average']);self.assertEqual(metrics['recommend']['average'],0)
        self.assertIsNone(stats['arrival']['percent']);self.assertEqual(stats['followup']['percent'],0)
        self.assertEqual(stats['comments'],0)

    def test_service_filter_combines_with_dates_without_changing_other_metrics(self):
        self.seed_mixed()
        with server.connect() as c:
            before=[tuple(row) for row in c.execute('SELECT * FROM appointment_surveys ORDER BY id')]
        all_result=self.report()[1]
        for service,total,pickups,deliveries,overall,booking,recommend,arrival,followup,comments in [
            ('Pickup',2,2,0,4.5,4.0,7.5,100.0,50.0,2),
            ('Delivery',1,0,1,3.0,None,0.0,0.0,0.0,0)]:
            code,result=self.report(service=service);self.assertEqual(code,200,result)
            stats=result['survey_summary'];metrics={m['key']:m for m in stats['ratings']}
            self.assertEqual(stats['service_type'],service)
            self.assertEqual((stats['total'],stats['pickups'],stats['deliveries']),(total,pickups,deliveries))
            self.assertEqual((metrics['overall']['average'],metrics['booking']['average'],metrics['recommend']['average']),(overall,booking,recommend))
            self.assertEqual((stats['arrival']['percent'],stats['followup']['percent'],stats['comments']),(arrival,followup,comments))
            for key in ('gross','net','donations','transactions','buckets','working'):
                self.assertEqual(result[key],all_result[key],key)
        # The previous test's end boundary now belongs to the next selected day.
        self.assertEqual(self.report(start='2026-12-09',end='2026-12-10',service='Pickup')[1]['survey_summary']['total'],1)
        self.assertEqual(self.report(start='2026-12-09',end='2026-12-10',service='Delivery')[1]['survey_summary']['total'],0)
        self.assertEqual(self.report('binopoly',service='Pickup')[1]['survey_summary']['total'],0)
        self.assertEqual(self.report(service='invalid')[0],400)
        with server.connect() as c:
            self.assertEqual(before,[tuple(row) for row in c.execute('SELECT * FROM appointment_surveys ORDER BY id')])

    def test_store_filter_and_existing_report_permissions(self):
        self.seed_mixed()
        other=self.report('binopoly')[1]['survey_summary']
        self.assertFalse(other['in_scope']);self.assertEqual(other['total'],0)
        self.assertEqual(self.report(start='2026-12-10',end='2026-12-11')[1]['survey_summary']['total'],0)
        self.assertEqual(self.report(client=self.f.client('n'))[0],401)
        employee=self.f.client('e');self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.f.call('admin/permissions',dict(name='Employee',admin=False,grants={'use_ops_without_clocking_in':True},can_create=False,see_requests=False))
        self.assertEqual(self.report(client=employee)[0],403)
        self.f.call('admin/permissions',dict(name='Employee',admin=False,grants={'view_pos_sales':True,'use_ops_without_clocking_in':True},can_create=False,see_requests=False))
        self.assertEqual(self.report(client=employee)[0],200)
        self.assertEqual(self.report(client=employee,service='Pickup')[1]['survey_summary']['total'],2)
        self.assertEqual(self.report(client=employee,service='Delivery')[1]['survey_summary']['total'],1)


if __name__=='__main__':unittest.main()
