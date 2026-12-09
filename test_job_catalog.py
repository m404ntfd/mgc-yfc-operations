"""Job administration uses fictional records and preserves operational history."""
import json
import unittest
import server
from test_update_coordination import CoordinatorFixture


class JobCatalogTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture();self.addCleanup(self.f.close)
        self.assignment=dict(name='Employee',jobs=['Driver','Cashier'],primary_job='Driver',sites=[],primary_site=None,require_location=False)
        self.assertEqual(self.f.call('workforce/assignment',self.assignment)[0],200)

    def catalog(self):return self.f.call('workforce/jobs')[1]
    def job(self,name):return next(j for j in self.catalog()['catalog'] if j['name']==name)
    def change(self,action,job,**extra):return self.f.call('workforce/jobs',dict(action=action,id=job['id'],revision=job['revision'],**extra))

    def test_create_edit_remove_restore_and_access(self):
        staff=self.f.client('staff');self.f.call('login',dict(name='Employee',password='testpassword'),staff)
        self.assertEqual(self.f.call('workforce/punch',dict(action='in'),staff)[0],200)
        self.assertEqual(self.f.call('workforce/jobs',client=staff)[0],403)
        for action in ('add','edit','remove','restore'):
            self.assertEqual(self.f.call('workforce/jobs',dict(action=action,name='Unapproved'),staff)[0],403)
        self.f.call('admin/permissions',dict(name='Employee',admin=False,grants={'manage_staff_schedule':True}))
        code,data=self.f.call('workforce/jobs',dict(action='add',name='Stockroom'),staff)
        self.assertEqual(code,200,data);job=self.job('Stockroom')
        self.assertEqual(self.change('edit',job,name='Receiving')[0],200)
        self.assertEqual(self.change('remove',job)[0],409)
        self.assertEqual(self.f.call('workforce/jobs',dict(action='add',name='stockroom'))[0],409)
        self.assertEqual(self.change('edit',self.job('Receiving'),name='Driver')[0],409)
        self.assertEqual(self.change('remove',self.job('Receiving'))[0],200)
        self.assertNotIn('Receiving',self.catalog()['jobs'])
        self.assertEqual(self.change('restore',self.job('Receiving'))[0],200)
        self.assertIn('Receiving',self.catalog()['jobs'])
        with server.connect() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action LIKE 'Employee job %'").fetchone()[0],4)

    def test_rename_and_removal_preserve_assignments_shifts_and_open_timecards(self):
        with server.connect() as c:
            account=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
            c.execute('INSERT INTO work_shifts(account,start,end,location,notes,job) VALUES(?,100,200,?,?,?)',(account,'Thrift Mart','Original shift','Driver'))
            c.execute('INSERT INTO work_periods VALUES(91,?,100,NULL,?,NULL)',(account,'Thrift Mart'))
            c.execute('INSERT INTO work_breaks VALUES(92,91,110,NULL)')
        tables=('work_assignments','work_shifts','work_periods','work_breaks','jobs','photos','pos_sales','receipts')
        def snapshot():
            with server.connect() as c:return {t:[tuple(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY rowid')] for t in tables}
        before=snapshot();job=self.job('Driver')
        self.assertEqual(self.change('edit',job,name='Delivery Driver')[0],200)
        assignment=self.f.call('workforce/assignment?name=Employee')[1]['assignment']
        self.assertEqual(assignment['jobs'],['Delivery Driver','Cashier']);self.assertEqual(assignment['primary_job'],'Delivery Driver')
        self.assertEqual(snapshot(),before)
        job=self.job('Delivery Driver');self.assertEqual((job['assigned'],job['shifts']),(1,1))
        self.assertEqual(self.change('remove',job)[0],200)
        server.init();server.init()
        self.assertEqual(snapshot(),before)
        self.assertNotIn('Driver',self.catalog()['jobs']);self.assertNotIn('Delivery Driver',self.catalog()['jobs'])
        data=self.f.call('workforce/assignment?name=Employee')[1]
        self.assertIn(dict(name='Delivery Driver',active=False),data['job_options'])
        self.assertEqual(self.f.call('workforce/assignment',dict(self.assignment,job_catalog=True))[0],200)
        other=dict(self.assignment,name='Second',job_catalog=True)
        self.assertEqual(self.f.call('workforce/assignment',other)[0],409)
        self.assertEqual(self.f.call('workforce/assignment',dict(self.assignment,jobs=['Unknown'],primary_job='Unknown',job_catalog=True))[0],400)
        self.assertEqual(self.f.call('workforce/shift',dict(account=account,start='2099-01-05T09:00',end='2099-01-05T10:00',job='Driver'))[0],409)

    def test_renamed_jobs_allow_shift_moves_and_copies_without_rewriting_source(self):
        self.f.call('workforce/assignment',dict(self.assignment,name='Second'))
        team=self.f.call('workforce/team')[1];accounts={p['name']:p['id'] for p in team['people']}
        self.assertEqual(self.f.call('workforce/shift',dict(account=accounts['Employee'],start='2026-12-07T09:00',end='2026-12-07T10:00',job='Driver'))[0],200)
        source=self.f.call('workforce/team?week=2026-12-06')[1]['shifts'][0]
        self.assertEqual(self.change('edit',self.job('Driver'),name='Delivery Driver')[0],200)
        moved=dict(id=source['id'],revision=source['revision'],account=accounts['Second'],start=source['start'],end=source['end'],job='Driver',location=source['location'],notes=source['notes'],move=True)
        self.assertEqual(self.f.call('workforce/shift',moved)[0],200)
        self.assertEqual(self.f.call('workforce/copy-week',dict(source='2026-12-06',target='2026-12-13'))[0],200)
        with server.connect() as c:
            original=c.execute('SELECT job FROM work_shifts WHERE id=?',(source['id'],)).fetchone()[0]
            copied=c.execute('SELECT job FROM work_shifts WHERE id!=?',(source['id'],)).fetchone()[0]
        self.assertEqual(original,'Driver');self.assertEqual(copied,'Delivery Driver')
        self.assertEqual(self.f.call('workforce/jobs',dict(jobs=['Cashier']))[0],409)


if __name__=='__main__':unittest.main()
